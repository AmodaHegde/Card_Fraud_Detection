import io
import os
import uuid
from datetime import datetime, timezone
import pandas as pd
from databricks.sdk import WorkspaceClient
from schemas import EnrichedTransactionRecord

class DatabricksSinkService:
    def __init__(self, volume_dir: str = "/Volumes/visa/visa_data/csv-volume", batch_size: int = 200):
        self.volume_dir = volume_dir.rstrip("/")
        self.batch_size = batch_size
        self.buffer: list[dict] = []
        # Automatically reads DATABRICKS_HOST and DATABRICKS_TOKEN from environment
        self.client = WorkspaceClient() if os.getenv("DATABRICKS_HOST") else None

    def enqueue(self, record: EnrichedTransactionRecord) -> dict:
        self.buffer.append(record.model_dump())
        if len(self.buffer) >= self.batch_size:
            return self.flush()
        return {"status": "buffered", "buffer_size": len(self.buffer)}

    def flush(self) -> dict:
        if not self.buffer:
            return {"status": "empty", "uploaded_rows": 0}

        batch = self.buffer.copy()
        self.buffer.clear()

        df = pd.DataFrame(batch)
        df["transaction_ts"] = pd.to_datetime(df["transaction_ts"]).dt.strftime("%Y-%m-%d %H:%M:%S")

        ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"transactions_stream_{ts_tag}_{uuid.uuid4().hex[:6]}.csv"
        target_path = f"{self.volume_dir}/{filename}"

        csv_bytes = df.to_csv(index=False).encode("utf-8")

        if self.client:
            self.client.files.upload(target_path, io.BytesIO(csv_bytes), overwrite=True)
            return {"status": "uploaded_to_databricks", "path": target_path, "rows": len(batch)}
        else:
            # Local dry-run fallback if DATABRICKS_HOST is not set yet
            os.makedirs("local_outbox", exist_ok=True)
            local_path = f"local_outbox/{filename}"
            with open(local_path, "wb") as f:
                f.write(csv_bytes)
            return {"status": "saved_locally", "path": local_path, "rows": len(batch)}
