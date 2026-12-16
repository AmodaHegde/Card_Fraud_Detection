import os
import joblib
import pandas as pd
from schemas import TransactionEvent, InferenceResult

class InferenceService:
    def __init__(self, model_path: str = "artifacts/model.joblib", encoder_path: str = "artifacts/encoder.joblib"):
        self.model = None
        self.encoder = None
        self.model_version = "heuristic-v0"
        if os.path.exists(model_path) and os.path.exists(encoder_path):
            self.model = joblib.load(model_path)
            self.encoder = joblib.load(encoder_path)
            self.model_version = "xgb-v1"

    def score(self, tx: TransactionEvent) -> InferenceResult:
        # Strip ground-truth labels so inference never sees is_fraud
        if self.model is not None:
            row = pd.DataFrame([{
                "amount": tx.amount,
                "channel_key": tx.channel_key,
                "tx_hour": tx.transaction_ts.hour,
                "tx_dayofweek": tx.transaction_ts.weekday(),
                # Add remaining features once connected to your feature cache
            }])
            prob = float(self.model.predict_proba(row)[0][1])
        else:
            # Temporary fallback rule until v1 XGBoost model artifact is dropped in artifacts/
            prob = 0.88 if tx.amount > 1000 else 0.04

        decision = "BLOCK" if prob >= 0.5 else "APPROVE"
        return InferenceResult(
            transaction_id=tx.transaction_id,
            fraud_probability=round(prob, 4),
            decision=decision,
            model_version=self.model_version,
        )
