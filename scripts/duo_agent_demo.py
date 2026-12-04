"""
PISTA pipeline walkthrough: a SCRIPTED demonstration, not an autonomous agent.

What this script really does:
1. Backs up backend/app/integrations/razorpay/signature.py.
2. Injects one known bug (swapped operands in the payment signature message).
3. Runs the real signature test and shows that it fails.
4. Restores the original file from the backup (the "fix" is a restore, not a diagnosis).
5. Runs the real backend test suite and the real linter and prints their actual results.

What it does not do: build containers, scan for secrets, deploy, or measure latency.
Those stages belong to the CI pipeline (.gitlab-ci.yml) and are listed as "not run here".
The original file is always restored, even if the script is interrupted.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
SIG_FILE = os.path.join(BACKEND_DIR, "app", "integrations", "razorpay", "signature.py")

CORRECT_LINE = 'msg = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")'
BUGGY_LINE = 'msg = f"{razorpay_payment_id}|{razorpay_order_id}".encode("utf-8")'


def section(title: str) -> None:
    print("\n" + "=" * 76)
    print(f"[*] {title}")
    print("=" * 76)


def run(cmd: list, cwd: str) -> tuple:
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return res.returncode, (res.stdout + res.stderr)


def tail(text: str, lines: int = 8) -> None:
    for line in text.strip().splitlines()[-lines:]:
        print(f"  | {line}")


def main() -> int:
    print("PISTA pipeline walkthrough (scripted demonstration; see the module docstring)")

    with open(SIG_FILE, "r", encoding="utf-8") as f:
        original = f.read()
    if CORRECT_LINE not in original:
        print("signature.py does not contain the expected line; refusing to modify it.")
        return 1

    backup_dir = tempfile.mkdtemp(prefix="pista_demo_")
    backup_path = os.path.join(backup_dir, "signature.py.bak")
    shutil.copyfile(SIG_FILE, backup_path)

    signature_test = [sys.executable, "-m", "pytest", "tests/test_razorpay_integration.py",
                      "-k", "test_payment_signature_verification", "-q"]
    try:
        section("1. Inject a known bug into signature.py (scripted)")
        with open(SIG_FILE, "w", encoding="utf-8", newline="\n") as f:
            f.write(original.replace(CORRECT_LINE, BUGGY_LINE))
        print("Swapped the order_id and payment_id operands in the signed message.")

        section("2. Run the real signature test (expected to fail)")
        code, out = run(signature_test, BACKEND_DIR)
        tail(out)
        print(f"Result: {'FAILED as expected' if code != 0 else 'UNEXPECTED PASS: the test did not catch the bug'}")
        bug_caught = code != 0
    finally:
        section("3. Restore signature.py from the backup")
        shutil.copyfile(backup_path, SIG_FILE)
        shutil.rmtree(backup_dir, ignore_errors=True)
        print("Original file restored. This step is a restore, not an automated diagnosis.")

    section("4. Run the full backend test suite (real result)")
    code, out = run([sys.executable, "-m", "pytest", "-q"], BACKEND_DIR)
    tail(out, 4)
    summary = re.search(r"(\d+) passed", out)
    tests_ok = code == 0
    print(f"Result: exit code {code}; {summary.group(0) if summary else 'no pass count found'}")

    section("5. Run the linter (real result)")
    lint_code, lint_out = run([sys.executable, "-m", "ruff", "check", "backend/app", "backend/tests"], ROOT_DIR)
    tail(lint_out, 4)
    print(f"Result: exit code {lint_code}")

    section("Not run by this script")
    print("Container build, secret scan, deployment, latency benchmark: see .gitlab-ci.yml.")

    section("Summary (all values measured in this run)")
    print(f"  Injected bug caught by test : {bug_caught}")
    print(f"  Backend test suite          : {'passed' if tests_ok else 'FAILED'}")
    print(f"  Lint                        : {'clean' if lint_code == 0 else 'issues found or ruff missing'}")
    return 0 if (bug_caught and tests_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
