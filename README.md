# Synthetic Visa Fraud Data Generator

This project generates reproducible, synthetic payment-transaction data for
fraud-analytics development and testing. It creates an India-focused star-schema
dataset containing customer, card, merchant, and channel dimensions plus a fact
table of card transactions.

All identifiers, records, and transactions are artificial. The generated data
must not be used as real cardholder, merchant, or payment data.

## Generated Dataset

The repository includes the following generated CSV files:

| File | Rows | Description |
| --- | ---: | --- |
| `data/dimensions/dim_customer.csv` | 10,000 | Synthetic customer profiles and risk tiers |
| `data/dimensions/dim_card.csv` | 15,000 | Synthetic cards linked to customers |
| `data/dimensions/dim_merchant.csv` | 5,000 | Synthetic merchants and merchant categories |
| `data/dimensions/dim_channel.csv` | 9 | Supported card-present, card-not-present, and ATM channels |
| `data/fact/transactions.csv` | 100,000 | Synthetic legitimate and fraudulent transactions |

The transaction generator uses a 45-day history window and approximately 2%
fraud injection. It also includes six fraud scenarios:

- Card-testing bursts
- Impossible travel
- ATO spend spikes
- Late-night high-risk purchases
- Inactive-card abuse
- Merchant enumeration

## Requirements

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/) for the recommended setup

The project dependencies are Faker, NumPy, and pandas.

## Setup

Create the virtual environment and install dependencies:

```powershell
uv sync
```

## Generate Dimension Tables

Run the dimension generator with the default sizes:

```powershell
uv run python dim_producer.py --output-dir data/dimensions
```

The available options are:

```text
--customers  10,000 by default
--cards      15,000 by default
--merchants   5,000 by default
--seed          42 by default
--output-dir  data/dimensions by default
```

Example with custom sizes:

```powershell
uv run python dim_producer.py --customers 20000 --cards 30000 --merchants 10000 --seed 42 --output-dir data/dimensions
```

The dimension generator writes:

- `dim_customer.csv`
- `dim_card.csv`
- `dim_merchant.csv`
- `dim_channel.csv`

## Generate Transactions

After the dimension CSVs are available, generate the transaction fact table:

```powershell
uv run python txn_producer.py
```

The transaction script is currently configured for Windows paths under
`D:\visa`. The defaults are:

- Input dimensions: `D:\visa\data\dimensions`
- Output file: `D:\visa\data\fact\transactions.csv`
- Transaction count: 100,000
- Fraud rate target: approximately 2%
- History: 45 days
- Random seed: 42

If the repository is moved to another location, update `DIM_PATHS` and
`OUTPUT_CSV` in `txn_producer.py`.

## Data Model

### Customer Dimension

`dim_customer.csv` includes:

- Customer key and synthetic customer ID
- Customer segment
- Home country and Indian state or union territory
- Customer start date
- Risk tier
- SCD Type 2 effective dates and current-record flag

### Card Dimension

`dim_card.csv` includes:

- Card key and synthetic card token
- Foreign key to the customer
- Card product and network
- Issue country and opened date
- Card status
- SCD Type 2 effective dates and current-record flag

### Merchant Dimension

`dim_merchant.csv` includes:

- Merchant key and synthetic merchant ID
- Merchant name, MCC, category, and location
- Risk category and status
- Onboarded date
- SCD Type 2 effective dates and current-record flag

### Channel Dimension

`dim_channel.csv` includes channel type, card presence, entry mode,
authentication method, and device type.

### Transaction Fact

`transactions.csv` includes:

- Transaction ID
- Card token
- Merchant ID
- Channel key
- UTC transaction timestamp
- Transaction amount and currency
- IP country
- Fraud label
- Fraud scenario name

The `fraud_type` column identifies generated scenarios for exploration and
debugging. Remove or exclude it when training a model so scenario labels do not
become an unintended shortcut for the `is_fraud` target.

## Project Structure

```text
visa/
|- dim_producer.py         # Generates dimension tables
|- txn_producer.py         # Generates synthetic transactions
|- data/
|  |- dimensions/          # Dimension CSV inputs
|  \- fact/                # Transaction CSV output
|- src/visa/__init__.py    # uv package entry point
|- pyproject.toml          # Package and dependency configuration
\- uv.lock                 # Reproducible dependency lock file
```