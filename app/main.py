import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks
from schemas import EnrichedTransactionRecord
from services.generator_service import GeneratorService
from services.inference_service import InferenceService
from services.databricks_sink_service import DatabricksSinkService

generator = GeneratorService()
inference = InferenceService()
sink = DatabricksSinkService(batch_size=200)
sim_running = False

async def simulation_worker(tps: float = 2.0):
    global sim_running
    delay = 1.0 / max(tps, 0.1)
    while sim_running:
        tx = generator.next_transaction()
        pred = inference.score(tx)
        enriched = EnrichedTransactionRecord(
            **tx.model_dump(),
            fraud_probability=pred.fraud_probability,
            decision=pred.decision,
            model_version=pred.model_version,
        )
        sink.enqueue(enriched)
        await asyncio.sleep(delay)

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    global sim_running
    sim_running = False
    sink.flush()  # Ensure remaining buffered transactions aren't lost on shutdown

app = FastAPI(title="SignalLock Transaction & Inference Gateway", lifespan=lifespan)

@app.post("/simulate/single")
def simulate_single():
    """Generates 1 transaction, scores it live, and queues it for Databricks."""
    tx = generator.next_transaction()
    pred = inference.score(tx)
    enriched = EnrichedTransactionRecord(
        **tx.model_dump(),
        fraud_probability=pred.fraud_probability,
        decision=pred.decision,
        model_version=pred.model_version,
    )
    sink_status = sink.enqueue(enriched)
    return {"transaction": tx, "inference": pred, "sink": sink_status}

@app.post("/simulate/start")
async def start_stream(background_tasks: BackgroundTasks, tps: float = 5.0):
    """Starts continuous background transaction generation at `tps` transactions/sec."""
    global sim_running
    if sim_running:
        return {"message": "Simulation already running"}
    sim_running = True
    background_tasks.add_task(simulation_worker, tps)
    return {"message": f"Started continuous simulation at {tps} tx/sec"}

@app.post("/simulate/stop")
def stop_stream():
    """Stops continuous simulation and flushes remaining buffer to Databricks."""
    global sim_running
    sim_running = False
    flush_res = sink.flush()
    return {"message": "Simulation stopped", "flush": flush_res}

@app.post("/sink/flush")
def manual_flush():
    """Force-uploads buffered transactions to Databricks immediately."""
    return sink.flush()
