"""
AeroNavX ML Model Lazy Loader
Lazy-loads ONNX delay predictor from HuggingFace Hub.
Falls back to rule-based logic if unavailable.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

HF_REPO = "teyfikoz/aeronavx-delay-model"
CACHE_DIR = Path.home() / ".cache" / "aeronavx"
FEATURE_COLS = ["carrier_enc", "origin_enc", "dest_enc", "month", "day_of_week", "dep_hour", "distance_km"]

# Rule-based fallback: historically high-delay carriers
_RULE_BASED_DELAY_PROB = {
    "NK": 0.42, "F9": 0.38, "B6": 0.35, "AA": 0.28,
    "UA": 0.27, "DL": 0.22, "WN": 0.20, "AS": 0.18,
}
_RULE_BASED_DELAY_MINUTES = {
    "NK": 48, "F9": 42, "B6": 38, "AA": 32, "UA": 30, "DL": 25, "WN": 22, "AS": 20,
}


def _rule_based_predict(carrier: str, dep_hour: int) -> dict:
    """Rule-based fallback when ML model unavailable."""
    prob = _RULE_BASED_DELAY_PROB.get(carrier, 0.25)
    # Peak hours add ~10% delay probability
    if dep_hour in range(7, 10) or dep_hour in range(16, 20):
        prob = min(prob + 0.10, 0.95)
    minutes = _RULE_BASED_DELAY_MINUTES.get(carrier, 28) if prob > 0.20 else 0
    return {"delay_prob": round(prob, 3), "delay_minutes_if_delayed": minutes, "source": "rule_based"}


class DelayModelLoader:
    """
    Lazy-loads the AeroNavX delay prediction model from HuggingFace Hub.
    Falls back gracefully to rule-based prediction.
    """

    def __init__(self):
        self._clf = None
        self._reg = None
        self._encoders: Optional[dict] = None
        self._loaded = False

    def _try_load(self) -> bool:
        if self._loaded:
            return self._clf is not None

        try:
            import onnxruntime as ort
            from huggingface_hub import hf_hub_download

            CACHE_DIR.mkdir(parents=True, exist_ok=True)

            clf_path = hf_hub_download(repo_id=HF_REPO, filename="delay_classifier.onnx", cache_dir=CACHE_DIR)
            reg_path = hf_hub_download(repo_id=HF_REPO, filename="delay_regressor.onnx", cache_dir=CACHE_DIR)
            enc_path = hf_hub_download(repo_id=HF_REPO, filename="encoders.json", cache_dir=CACHE_DIR)

            self._clf = ort.InferenceSession(clf_path)
            self._reg = ort.InferenceSession(reg_path)
            self._encoders = json.loads(Path(enc_path).read_text())
            self._loaded = True
            logger.info("AeroNavX delay model loaded from HuggingFace Hub")
            return True
        except ImportError:
            logger.warning("onnxruntime or huggingface_hub not installed; using rule-based fallback")
        except Exception as exc:
            logger.warning("AeroNavX ML model unavailable (%s); using rule-based fallback", exc)
        self._loaded = True
        return False

    def _encode_feature(self, carrier: str, origin: str, dest: str, month: int,
                         day_of_week: int, dep_hour: int, distance_km: float) -> list[float]:
        enc = self._encoders or {}
        carrier_enc = enc.get("carrier", []).index(carrier) if carrier in enc.get("carrier", []) else 0
        origin_enc = enc.get("origin", []).index(origin) if origin in enc.get("origin", []) else 0
        dest_enc = enc.get("dest", []).index(dest) if dest in enc.get("dest", []) else 0
        return [float(carrier_enc), float(origin_enc), float(dest_enc),
                float(month), float(day_of_week), float(dep_hour), float(distance_km)]

    def predict(self, carrier: str, origin: str, dest: str, month: int,
                day_of_week: int, dep_hour: int, distance_km: float) -> dict:
        """
        Predict delay probability and expected delay minutes.
        Returns rule-based estimate if ML model is unavailable.
        """
        if not self._try_load() or self._clf is None:
            return _rule_based_predict(carrier, dep_hour)

        try:
            import numpy as np
            features = self._encode_feature(carrier, origin, dest, month, day_of_week, dep_hour, distance_km)
            x = np.array([features], dtype=np.float32)
            clf_input = {self._clf.get_inputs()[0].name: x}
            prob_output = self._clf.run(None, clf_input)
            # ONNX GBC outputs probabilities as 2nd element
            delay_prob = float(prob_output[1][0][1]) if len(prob_output) > 1 else float(prob_output[0][0])

            delay_minutes = 0.0
            if delay_prob > 0.20:
                reg_input = {self._reg.get_inputs()[0].name: x}
                reg_output = self._reg.run(None, reg_input)
                delay_minutes = max(0.0, float(reg_output[0][0]))

            return {
                "delay_prob": round(delay_prob, 3),
                "delay_minutes_if_delayed": round(delay_minutes, 1),
                "source": "ml_model",
            }
        except Exception as exc:
            logger.warning("ML inference failed (%s); falling back to rule-based", exc)
            return _rule_based_predict(carrier, dep_hour)
