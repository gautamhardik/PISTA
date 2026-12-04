import os
import sys
import ctypes
import json
import joblib
import pandas as pd
import numpy as np
from app.core.config import settings
from app.core.logging import logger

def _ensure_openmp() -> None:
    """
    LightGBM needs the OpenMP runtime (libgomp.so.1) on Linux. Some serverless images
    do not ship it. When the host has none, load the copy bundled in backend/vendor/.
    The bundled file has its internal name set to libgomp.so.1 so the dynamic linker
    reuses it when LightGBM asks for that name.
    """
    if not sys.platform.startswith("linux"):
        return
    try:
        ctypes.CDLL("libgomp.so.1")
        return
    except OSError:
        pass
    bundled = os.path.join(settings.BASE_DIR, "vendor", "libgomp.so.1")
    if os.path.exists(bundled):
        try:
            ctypes.CDLL(bundled, mode=ctypes.RTLD_GLOBAL)
            logger.info("Host has no libgomp; loaded the bundled copy.")
        except OSError as e:
            logger.error(f"Could not load the bundled libgomp: {e}")
    else:
        logger.error("Host has no libgomp and no bundled copy was found.")


class ModelNotReadyError(RuntimeError):
    """Raised when a score is requested but no model is loaded."""


class ModelService:
    def __init__(self):
        self.model = None
        self.calibrator = None
        self.calibrator_x = None
        self.calibrator_y = None
        self.categorical_cols = []
        self.challenger_bundle = None
        self.feature_schema = None
        self.feature_order = []
        self.metadata = {}
        self.is_ready = False
        self._load_artifacts()

    def _load_artifacts(self):
        try:
            logger.info("Loading champion and challenger artifacts...")

            # 1. Load Champion Model
            _ensure_openmp()
            if os.path.exists(settings.MODEL_PATH):
                try:
                    self.model = joblib.load(settings.MODEL_PATH)
                    logger.info(f"Loaded Champion Model from {settings.MODEL_PATH}")
                except Exception as e:
                    logger.error(f"Champion booster failed to load: {e}")
                    self.model = None
            else:
                logger.warning(f"Champion model not found at {settings.MODEL_PATH}")

            # 2. Load Feature Schema
            if os.path.exists(settings.FEATURE_SCHEMA_PATH):
                with open(settings.FEATURE_SCHEMA_PATH, "r", encoding="utf-8") as f:
                    self.feature_schema = json.load(f)
                    self.feature_order = self.feature_schema.get("feature_order", [])
                    features_dict = self.feature_schema.get("features", {})
                    self.categorical_cols = [
                        col for col in self.feature_order
                        if features_dict.get(col, {}).get("is_categorical", False)
                    ]
                logger.info(f"Loaded {len(self.feature_order)} feature schema definitions ({len(self.categorical_cols)} categoricals).")

            # 3. Load Calibrator
            cal_json_path = os.path.join(os.path.dirname(settings.CALIBRATOR_PATH), "calibrator.json")
            if os.path.exists(cal_json_path):
                try:
                    with open(cal_json_path, "r", encoding="utf-8") as f:
                        cal_data = json.load(f)
                        self.calibrator_x = np.array(cal_data["x"])
                        self.calibrator_y = np.array(cal_data["y"])
                    logger.info("Loaded JSON Isotonic Calibrator (zero-dependency).")
                except Exception as e:
                    logger.warning(f"Failed to load calibrator.json: {e}")
            elif os.path.exists(settings.CALIBRATOR_PATH):
                try:
                    self.calibrator = joblib.load(settings.CALIBRATOR_PATH)
                    logger.info(f"Loaded Isotonic Calibrator from {settings.CALIBRATOR_PATH}")
                except Exception as e:
                    logger.warning(f"Could not load joblib calibrator: {e}")

            # 4. Load Metadata
            if os.path.exists(settings.METADATA_PATH):
                with open(settings.METADATA_PATH, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
                logger.info(f"Loaded Model Metadata: {self.metadata.get('model_name')}")

            # 5. Load Challenger (Optional / Lazy — requires xgboost & catboost)
            if os.path.exists(settings.CHALLENGER_BUNDLE_PATH):
                try:
                    self.challenger_bundle = joblib.load(settings.CHALLENGER_BUNDLE_PATH)
                    logger.info("Loaded Challenger Ensemble Bundle.")
                except Exception as e:
                    logger.warning(
                        f"Challenger bundle skipped (optional deps missing in slim runtime): {e}"
                    )
                    self.challenger_bundle = None

            # Ready only when a real booster and its feature schema are both loaded.
            self.is_ready = self.model is not None and len(self.feature_order) > 0
            if self.is_ready:
                logger.info("ModelService initialized: booster and feature schema loaded.")
            else:
                logger.error("ModelService NOT ready: booster or feature schema missing. Scoring requests will be rejected.")

            # Warm up JIT predictor
            if self.model is not None:
                try:
                    sample_row = pd.DataFrame([{col: np.nan for col in self.feature_order}])
                    for col in getattr(self, "categorical_cols", []):
                        sample_row[col] = sample_row[col].astype('category')
                    self.predict_raw(sample_row)
                except Exception as e:
                    logger.warning(f"Model warm-up prediction failed: {e}")
        except Exception as e:
            logger.error(f"Error loading PISTA model artifacts: {str(e)}")
            self.is_ready = False

    def predict_raw(self, df_features: pd.DataFrame) -> float:
        """
        Run booster inference on an aligned feature dataframe.

        Raises ModelNotReadyError when no booster is loaded. There is deliberately no
        heuristic substitute: a score that did not come from the model must not be served.
        """
        if not self.is_ready or self.model is None:
            raise ModelNotReadyError("The fraud model is not loaded; scoring is unavailable.")

        df_eval = df_features[self.feature_order].copy()
        for col in df_eval.columns:
            if df_eval[col].dtype == object or isinstance(df_eval[col].dtype, pd.StringDtype):
                df_eval[col] = df_eval[col].astype('category')

        preds = self.model.predict(df_eval, num_iteration=self.model.best_iteration)
        return float(preds[0])

    @property
    def calibrator_loaded(self) -> bool:
        return self.calibrator_x is not None or self.calibrator is not None

    def calibrate_probability(self, raw_prob: float) -> float:
        """Pass raw model score through fitted Isotonic Calibrator."""
        if self.calibrator_x is not None:
            calibrated = float(np.interp(raw_prob, self.calibrator_x, self.calibrator_y))
            return float(np.clip(calibrated, 0.0, 1.0))
        if self.calibrator is not None:
            try:
                calibrated = self.calibrator.predict(np.array([raw_prob]))[0]
                return float(np.clip(calibrated, 0.0, 1.0))
            except Exception as e:
                logger.error(f"Calibrator failed; returning the uncalibrated score: {e}")
        return raw_prob

# Load at module level for serverless (Vercel) - persists across warm invocations
model_service = ModelService()
