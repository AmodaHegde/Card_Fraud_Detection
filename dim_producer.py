#!/usr/bin/env python3
"""Generate synthetic dim_customer, dim_card, dim_merchant, and dim_channel CSVs.

Install dependency: pip install Faker
Example:
    python generate_dimensions.py --customers 10000 --cards 15000 \
        --merchants 5000 --seed 42 --output-dir data/dimensions

All records are synthetic. This script does not generate a dim_date table.
"""

import argparse
import csv
import random
from datetime import date, datetime, time, timezone
from pathlib import Path

from faker import Faker


INDIAN_STATES_AND_UTS = [
    "AN", "AP", "AR", "AS", "BR", "CH", "CT", "DL", "GA", "GJ",
    "HR", "HP", "JH", "KA", "KL", "LA", "LD", "MP", "MH", "MN",
    "ML", "MZ", "NL", "OD", "PB", "PY", "RJ", "SK", "TN", "TG",
    "TR", "UP", "UK", "WB",
]
CUSTOMER_SEGMENTS = ["retail", "small_business"]
RISK_TIERS = ["low", "medium", "high"]
CARD_PRODUCTS = ["credit", "debit", "prepaid"]
CARD_NETWORKS = ["visa", "mastercard", "rupay"]
CARD_STATUSES = ["active", "blocked", "closed"]
MERCHANT_CATEGORIES = [
    ("5411", "grocery"),
    ("5812", "restaurants"),
    ("5732", "electronics"),
    ("5311", "department_stores"),
    ("5912", "pharmacy"),
    ("5541", "fuel"),
    ("4111", "transport"),
    ("7011", "lodging"),
    ("5651", "clothing"),
    ("5999", "miscellaneous_retail"),
]
MERCHANT_RISK_CATEGORIES = ["low", "medium", "high"]

# A small controlled reference domain: define plausible combinations explicitly.
CHANNEL_VALUES = [
    ("in_store", "present", "chip", "pin", "pos_terminal"),
    ("in_store", "present", "contactless", "none", "pos_terminal"),
    ("in_store", "present", "magnetic_stripe", "pin", "pos_terminal"),
    ("e_commerce", "not_present", "card_on_file", "3ds", "browser"),
    ("e_commerce", "not_present", "card_on_file", "none", "browser"),
    ("mobile_app", "not_present", "wallet_token", "biometric", "mobile"),
    ("mobile_wallet", "present", "wallet_token", "biometric", "mobile"),
    ("atm", "present", "chip", "pin", "atm_terminal"),
    ("telephone_order", "not_present", "keyed", "none", "call_center"),
]


def iso_utc_midnight(value: date) -> str:
    return datetime.combine(value, time.min, tzinfo=timezone.utc).isoformat()


def write_csv(output_dir: Path, filename: str, rows: list[dict[str, object]]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows):,} rows: {path}")


def generate_customers(count: int, seed: int) -> list[dict[str, object]]:
    rng = random.Random(seed)
    fake = Faker("en_IN")
    fake.seed_instance(seed)
    today = date.today()
    rows = []

    for customer_key in range(1, count + 1):
        since = fake.date_between(start_date=date(2010, 1, 1), end_date=today)
        rows.append({
            "customer_key": customer_key,
            "customer_id": f"CUST_{customer_key:08d}",
            "customer_segment": rng.choice(CUSTOMER_SEGMENTS),
            "home_country": "IN",
            "home_region": rng.choice(INDIAN_STATES_AND_UTS),
            "customer_since": since.isoformat(),
            "risk_tier": rng.choices(RISK_TIERS, weights=[70, 25, 5], k=1)[0],
            "effective_from": iso_utc_midnight(since),
            "effective_to": "9999-12-31T00:00:00+00:00",
            "is_current": True,
        })
    return rows


def generate_cards(count: int, customer_count: int, seed: int) -> list[dict[str, object]]:
    rng = random.Random(seed + 10)
    fake = Faker("en_IN")
    fake.seed_instance(seed + 10)
    today = date.today()
    rows = []

    for card_key in range(1, count + 1):
        opened = fake.date_between(start_date=date(2010, 1, 1), end_date=today)
        rows.append({
            "card_key": card_key,
            "card_token": f"CARD_{card_key:010d}",
            "customer_key": rng.randint(1, customer_count),
            "card_product": rng.choice(CARD_PRODUCTS),
            "card_network": rng.choice(CARD_NETWORKS),
            "issue_country": "IN",
            "opened_date": opened.isoformat(),
            "card_status": rng.choices(CARD_STATUSES, weights=[90, 5, 5], k=1)[0],
            "effective_from": iso_utc_midnight(opened),
            "effective_to": "9999-12-31T00:00:00+00:00",
            "is_current": True,
        })
    return rows


def generate_merchants(count: int, seed: int) -> list[dict[str, object]]:
    rng = random.Random(seed + 20)
    fake = Faker("en_IN")
    fake.seed_instance(seed + 20)
    today = date.today()
    rows = []

    for merchant_key in range(1, count + 1):
        onboarded = fake.date_between(start_date=date(2010, 1, 1), end_date=today)
        mcc, category = rng.choice(MERCHANT_CATEGORIES)
        rows.append({
            "merchant_key": merchant_key,
            "merchant_id": f"MERCH_{merchant_key:08d}",
            "merchant_name": fake.company(),
            "merchant_category_code": mcc,
            "merchant_category": category,
            "merchant_country": "IN",
            "merchant_region": rng.choice(INDIAN_STATES_AND_UTS),
            "merchant_city": fake.city(),
            "risk_category": rng.choices(
                MERCHANT_RISK_CATEGORIES, weights=[70, 25, 5], k=1
            )[0],
            "merchant_status": rng.choices(["active", "inactive"], weights=[95, 5], k=1)[0],
            "onboarded_date": onboarded.isoformat(),
            "effective_from": iso_utc_midnight(onboarded),
            "effective_to": "9999-12-31T00:00:00+00:00",
            "is_current": True,
        })
    return rows


def generate_channels() -> list[dict[str, object]]:
    return [
        {
            "channel_key": channel_key,
            "channel_type": values[0],
            "card_presence": values[1],
            "entry_mode": values[2],
            "authentication_method": values[3],
            "device_type": values[4],
        }
        for channel_key, values in enumerate(CHANNEL_VALUES, start=1)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int, default=10_000,
                        help="customer rows (default: 10000)")
    parser.add_argument("--cards", type=int, default=15_000,
                        help="card rows (default: 15000)")
    parser.add_argument("--merchants", type=int, default=5_000,
                        help="merchant rows (default: 5000)")
    parser.add_argument("--seed", type=int, default=42,
                        help="random seed for repeatable output (default: 42)")
    parser.add_argument("--output-dir", type=Path, default=Path("."),
                        help="directory for CSV outputs (default: current directory)")
    args = parser.parse_args()

    for name in ("customers", "cards", "merchants"):
        if getattr(args, name) < 1:
            parser.error(f"--{name} must be at least 1")

    write_csv(args.output_dir, "dim_customer.csv",
              generate_customers(args.customers, args.seed))
    write_csv(args.output_dir, "dim_card.csv",
              generate_cards(args.cards, args.customers, args.seed))
    write_csv(args.output_dir, "dim_merchant.csv",
              generate_merchants(args.merchants, args.seed))
    write_csv(args.output_dir, "dim_channel.csv", generate_channels())


if __name__ == "__main__":
    main()
