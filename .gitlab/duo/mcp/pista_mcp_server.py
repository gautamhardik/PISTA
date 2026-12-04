"""
GitLab Duo MCP (Model Context Protocol) Server for PISTA DevSecOps Autopilot.
Exposes tool endpoints allowing the Duo Agent to interact with:
1. Pytest test suites and failure tracebacks.
2. Latency percentiles computed from recorded risk assessments.
3. Razorpay HMAC signature verification.
4. Champion model metadata.
"""

import sys
import os
import json
import subprocess
import time

def tool_run_tests(target_test: str = None) -> dict:
    """Executes pytest suites and returns parsed results."""
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../backend"))
    cmd = [sys.executable, "-m", "pytest", "tests/", "-v"]
    if target_test:
        cmd.extend(["-k", target_test])

    start_time = time.time()
    res = subprocess.run(cmd, cwd=backend_dir, capture_output=True, text=True)
    duration = time.time() - start_time

    return {
        "success": res.returncode == 0,
        "exit_code": res.returncode,
        "duration_seconds": round(duration, 2),
        "stdout": res.stdout[-2000:] if len(res.stdout) > 2000 else res.stdout,
        "stderr": res.stderr[-1000:] if len(res.stderr) > 1000 else res.stderr
    }

def tool_query_telemetry(staging_url: str = "http://localhost:8000") -> dict:
    """
    Latency percentiles computed from the risk assessments recorded in the database.
    Returns nulls and status "no_data" or "unavailable" when there is nothing to measure:
    no default numbers are substituted.
    """
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../backend"))
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)

    try:
        from app.core.database import SessionLocal
        from app.db.repositories import RiskAssessmentRepository
        session = SessionLocal()
        try:
            records = RiskAssessmentRepository(session).list_recent(limit=500)
        finally:
            session.close()
    except Exception as e:
        return {"status": "unavailable", "source": "database", "error": str(e).splitlines()[0][:200],
                "sample_count": 0, "p50_latency_ms": None, "p99_latency_ms": None}

    latencies = sorted(r.total_latency_ms for r in records if r.total_latency_ms and r.total_latency_ms > 0)
    if not latencies:
        return {"status": "no_data", "source": "database", "sample_count": len(records),
                "p50_latency_ms": None, "p99_latency_ms": None}

    return {
        "status": "ok",
        "source": "database (most recent 500 risk assessments)",
        "sample_count": len(records),
        "p50_latency_ms": round(float(latencies[len(latencies) // 2]), 2),
        "p99_latency_ms": round(float(latencies[min(len(latencies) - 1, int(len(latencies) * 0.99))]), 2),
    }

def tool_verify_hmac_crypto(order_id: str, payment_id: str, signature: str = None, secret: str = None) -> dict:
    """
    Checks a Razorpay checkout signature for order_id|payment_id against the secret
    (argument, else RAZORPAY_KEY_SECRET from the environment). Reports valid only when
    the supplied signature matches; never returns the derived signature.
    """
    import hmac
    import hashlib
    secret = secret or os.environ.get("RAZORPAY_KEY_SECRET", "")
    if not secret:
        return {"valid": False, "error": "No secret supplied and RAZORPAY_KEY_SECRET is not set."}
    if not signature:
        return {"valid": False, "error": "No signature supplied to verify."}
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return {
        "valid": hmac.compare_digest(expected, signature),
        "algorithm": "HMAC-SHA256",
        "order_id": order_id,
        "payment_id": payment_id,
    }

def tool_inspect_model_lineage() -> dict:
    """Reads champion model metadata from backend/artifacts/champion/metadata.json."""
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../backend"))
    metadata_path = os.path.join(backend_dir, "artifacts", "champion", "metadata.json")
    if not os.path.exists(metadata_path):
        return {"artifacts_present": False, "error": f"metadata.json not found at {metadata_path}"}
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    return {
        "artifacts_present": True,
        "source": "backend/artifacts/champion/metadata.json",
        "metadata": metadata,
        "caveat": "Validation metrics come from the set also used for early stopping, thresholds and calibration.",
    }

def handle_json_rpc(line: str) -> None:
    """Processes JSON-RPC 2.0 messages from MCP clients."""
    try:
        req = json.loads(line)
        req_id = req.get("id")
        method = req.get("method")
        params = req.get("params", {})

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "pista-duo-mcp-server", "version": "1.0.0"},
                    "capabilities": {"tools": {}}
                }
            }
        elif method == "tools/list":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tools": [
                        {"name": "run_tests", "description": "Execute pytest suite on PISTA backend"},
                        {"name": "query_telemetry", "description": "Latency percentiles from recorded risk assessments"},
                        {"name": "verify_hmac_crypto", "description": "Verify a Razorpay checkout signature"},
                        {"name": "inspect_model_lineage", "description": "Read champion model metadata"}
                    ]
                }
            }
        elif method == "tools/call":
            tool_name = params.get("name")
            args = params.get("arguments", {})
            if tool_name == "run_tests":
                result = tool_run_tests(args.get("target_test"))
            elif tool_name == "query_telemetry":
                result = tool_query_telemetry(args.get("staging_url", "http://localhost:8000"))
            elif tool_name == "verify_hmac_crypto":
                result = tool_verify_hmac_crypto(args.get("order_id", ""), args.get("payment_id", ""), args.get("signature"), args.get("secret"))
            elif tool_name == "inspect_model_lineage":
                result = tool_inspect_model_lineage()
            else:
                result = {"error": f"Unknown tool: {tool_name}"}

            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]}
            }
        else:
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "Method not found"}}

        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
    except Exception as e:
        sys.stderr.write(f"JSON-RPC error: {e}\n")

def main():
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "test":
            print(json.dumps(tool_run_tests()))
        elif command == "telemetry":
            print(json.dumps(tool_query_telemetry()))
        elif command == "lineage":
            print(json.dumps(tool_inspect_model_lineage()))
        elif command == "--stdio":
            for line in sys.stdin:
                if line.strip():
                    handle_json_rpc(line.strip())
        else:
            print(json.dumps({"error": f"Unknown command: {command}"}))
    else:
        # If piped via stdin, run JSON-RPC loop
        if not sys.stdin.isatty():
            for line in sys.stdin:
                if line.strip():
                    handle_json_rpc(line.strip())
        else:
            print(json.dumps({
                "server": "PISTA Duo MCP Server",
                "version": "1.0.0",
                "status": "online",
                "protocol": "Model Context Protocol (JSON-RPC 2.0 / stdio)",
                "available_tools": [
                    "run_tests",
                    "query_telemetry",
                    "verify_hmac_crypto",
                    "inspect_model_lineage"
                ]
            }))

if __name__ == "__main__":
    main()
