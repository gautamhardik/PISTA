import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "PISTA Transaction Intelligence API"
    VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"

    # Base directories (backend/app/core -> backend)
    APP_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    BASE_DIR: str = os.path.dirname(APP_DIR)
    ARTIFACTS_DIR: str = os.path.join(BASE_DIR, "artifacts")
    CHAMPION_DIR: str = os.path.join(ARTIFACTS_DIR, "champion")
    CHALLENGER_DIR: str = os.path.join(ARTIFACTS_DIR, "challenger")

    # Model Artifact Paths
    MODEL_PATH: str = os.path.join(CHAMPION_DIR, "model.joblib")
    FEATURE_SCHEMA_PATH: str = os.path.join(CHAMPION_DIR, "feature_schema.json")
    CALIBRATOR_PATH: str = os.path.join(CHAMPION_DIR, "calibrator.joblib")
    METADATA_PATH: str = os.path.join(CHAMPION_DIR, "metadata.json")
    CHALLENGER_BUNDLE_PATH: str = os.path.join(CHALLENGER_DIR, "ensemble_bundle.joblib")
    # Per-band validation counts exported by Notebook 4 (copied next to the model it describes)
    VALIDATION_SUMMARY_PATH: str = os.path.join(CHAMPION_DIR, "risk_band_operational_summary.csv")

    # Operational thresholds on the calibrated probability
    TAU_REVIEW: float = 0.25
    TAU_BLOCK: float = 0.75

    # Razorpay credentials. There are deliberately no defaults: with an empty secret
    # every signature check fails and the payment endpoints answer 503.
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    # Demo only: lets the checkout client override amount, card id and model features
    # when a payment is verified. Never enable outside a demo.
    RAZORPAY_ALLOW_CLIENT_OVERRIDES: bool = False

    # Shared API key. When set, every /api/v1 route except the Razorpay webhook
    # requires the header `X-API-Key`. When empty the API is open (local development).
    PISTA_API_KEY: str = ""

    # Database (default: local SQLite file; override via DATABASE_URL)
    DATABASE_URL: str = "sqlite:///./riskguard_production.db"

    # CORS: comma-separated list of allowed origins
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Upper bound on /predict/batch size
    MAX_BATCH_SIZE: int = 500

    model_config = SettingsConfigDict(
        env_file=os.path.join(BASE_DIR, ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def razorpay_configured(self) -> bool:
        return bool(self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_SECRET)

settings = Settings()
