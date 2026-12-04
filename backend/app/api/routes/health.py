from fastapi import APIRouter
from fastapi.responses import JSONResponse
from app.services.model_service import model_service

router = APIRouter()

@router.get("/health", summary="Basic Liveness Probe")
async def health():
    return {"status": "ok", "service": "PISTA Transaction Intelligence"}

@router.get("/readiness", summary="Service Readiness Probe (alias)")
@router.get("/api/v1/health", summary="Service Readiness Probe")
async def readiness():
    """Answers 200 only when a real model is loaded; 503 otherwise."""
    ready = model_service.is_ready
    body = {
        "status": "ready" if ready else "not_ready",
        "model_loaded": model_service.model is not None,
        "calibrator_loaded": model_service.calibrator_loaded,
        "feature_count": len(model_service.feature_order),
        "model_name": model_service.metadata.get("model_name", "PISTA Tuned LightGBM Risk Engine")
    }
    return JSONResponse(status_code=200 if ready else 503, content=body)
