from fastapi import APIRouter
from app.core.config import settings
from app.services.model_service import model_service

router = APIRouter()

@router.get("/model", summary="Active Production Model Metadata & Governance")
@router.get("/model/info", summary="Active Production Model Metadata & Governance Alias")
async def get_model_info():
    """Retrieve detailed governance metadata, metrics, and challenger benchmarks."""
    return {
        "champion": model_service.metadata,
        "features": {
            "total_count": len(model_service.feature_order),
            "sample_features": model_service.feature_order[:15]
        },
        "operating_policy": {
            "tau_review": settings.TAU_REVIEW,
            "tau_block": settings.TAU_BLOCK,
            "actions": {
                "APPROVE": f"P < {settings.TAU_REVIEW}",
                "REVIEW": f"{settings.TAU_REVIEW} <= P < {settings.TAU_BLOCK}",
                "BLOCK": f"P >= {settings.TAU_BLOCK}"
            }
        }
    }
