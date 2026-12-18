# Visa Transaction Simulation and Lakehouse Pipeline

This repository is a synthetic card-payment data project. It generates customer,
card, merchant, channel, and transaction CSVs; serves a small FastAPI service for
simulating and scoring transactions; and contains Databricks Lakeflow Spark
Declarative Pipelines transformations that ingest CSVs into bronze tables and
build cleaned, dimension-enriched silver tables.

All data is artificial. It is intended for development and analytics exercises,
not for real payment processing or fraud decisions.

## Repository contents

| Path | Purpose |
| --- | --- |
| `scripts/dim_producer.py` | Creates synthetic customer, card, merchant, and channel dimensions. |
| `scripts/txn_producer.py` | Creates a chronological transaction fact CSV with injected fraud scenarios. |
| `data/dimensions/`, `data/fact/` | Local generated CSV inputs and sample fact data (ignored by Git). |
| `app/` | FastAPI simulation API, event schemas, generator, inference, and Databricks file sink. |
| `visa-elt-pipeline/transformations/bronze/` | Auto Loader ingestion for dimension and transaction CSVs. |
| `visa-elt-pipeline/transformations/silver/` | Dimension cleanup/SCD Type 2 processing and transaction deduplication/enrichment. |
| `pyproject.toml`, `uv.lock` | Python package metadata and locked dependencies. |

## Requirements and setup

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/)

Install the project dependencies from the repository root:

```powershell
uv sync
```

## Generate local CSV data

Generate dimensions (defaults: 10,000 customers, 15,000 cards, 5,000 merchants;
the channel table contains nine rows):

```powershell
uv run python scripts/dim_producer.py --output-dir data/dimensions
```

The transaction producer reads those four dimension files and writes
`data/fact/transactions.csv`. Its current configuration is at the top of
`scripts/txn_producer.py`: 100,000 rows, a 2% target fraud rate, 45 days of
history, and seed 42. It currently uses absolute `D:\visa\data\...` paths; edit
`DIM_PATHS` and `OUTPUT_CSV` there if the repository is in another location.

```powershell
uv run python scripts/txn_producer.py
```

The generated fact includes six injected scenarios: card-testing bursts,
impossible travel, account-takeover spend spikes, late-night high-risk purchases,
inactive-card abuse, and merchant enumeration. It also includes `fraud_type` for
analysis. Exclude that scenario label from model features when predicting
`is_fraud` to avoid label leakage.

## Run the simulation API

From the repository root, start the development server with:

```powershell
uv run uvicorn main:app --app-dir app --reload
```

The interactive API documentation is available at `http://127.0.0.1:8000/docs`.

| Method | Path | Behavior |
| --- | --- | --- |
| `POST` | `/simulate/single` | Generate one event, score it, and enqueue the enriched record. |
| `POST` | `/simulate/start?tps=5` | Start a background stream at the requested transactions per second. |
| `POST` | `/simulate/stop` | Stop the stream and flush the pending batch. |
| `POST` | `/sink/flush` | Flush the pending batch. |

The generator loads the local dimension CSVs when it finds all four; otherwise
it uses small in-memory seed dimensions. Inference loads
`artifacts/model.joblib` and `artifacts/encoder.joblib` when both files exist.
Without them, it uses a simple amount threshold (`amount > 1000`) as a temporary
heuristic. This is a demo fallback, not a trained fraud model.

The sink buffers 200 records by default. If `DATABRICKS_HOST` is configured, it
uses the Databricks SDK and its configured credentials to upload CSV batches to
`/Volumes/visa/visa_data/csv-volume`. Without `DATABRICKS_HOST`, flushes write
CSV batches to `local_outbox/` instead. Ensure the target volume exists and the
configured identity can write to it before using the Databricks sink.

## Databricks pipeline

The transformations under `visa-elt-pipeline/transformations/` expect source
files in `/Volumes/visa/visa_data/csv-volume`:

- Bronze Auto Loader tables ingest `dim_customer.csv`, `dim_card.csv`,
  `dim_merchant.csv`, `dim_channel.csv`, and files matching
  `transactions*.csv`.
- Silver processing cleans and applies SCD Type 2 handling to customer, card,
  and merchant dimensions; deduplicates and validates transactions; and joins
  transaction events to point-in-time dimension records and channel attributes.

Configure a Databricks Lakeflow Spark Declarative Pipeline with this repository's
transformation directory and set up the catalog, schema, volume, and permissions
to match the paths used in the code. The pipeline requires a compatible
Databricks environment and is not runnable with the local Python server alone.

## Data model

The dimensions describe synthetic Indian customer and merchant profiles, cards,
and nine payment channels. Dimension rows include business keys, attributes,
and effective dates/current flags. The fact table records transaction ID,
card token, merchant ID, channel key, timestamp, amount, currency, IP country,
fraud label, and scenario label. Silver fact output adds the relevant customer,
card, merchant, and channel attributes.
