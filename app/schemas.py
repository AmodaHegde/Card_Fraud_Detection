from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class TransactionEvent(BaseModel):
    transaction_id: str
    card_token: str
    merchant_id: str
    channel_key: int
    transaction_ts: datetime
    amount: float
    currency: str = "USD"
    ip_country: str
    is_fraud: int
    fraud_type: str = "NONE"

class InferenceResult(BaseModel):
    transaction_id: str
    fraud_probability: float
    decision: str  # "APPROVE" or "BLOCK"
    model_version: str

class EnrichedTransactionRecord(TransactionEvent):
    fraud_probability: float
    decision: str
    model_version: str
