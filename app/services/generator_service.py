import os
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from schemas import TransactionEvent


class GeneratorService:
    def __init__(self, fraud_rate: float = 0.04):
        self.fraud_rate = fraud_rate
        self.cards, self.merchants, self.channels = self._load_or_seed_dimensions()
        self.active_cards = [
            c for c in self.cards if str(c.get("card_status", "ACTIVE")).upper() == "ACTIVE"
        ] or self.cards
        self.inactive_cards = [
            c for c in self.cards if str(c.get("card_status", "ACTIVE")).upper() != "ACTIVE"
        ] or self.cards

    def _find_csv(self, filename: str) -> Path | None:
        search_dirs = [
            Path("."),
            Path("data"),
            Path(".."),
            Path("../data"),
        ]
        for folder in search_dirs:
            candidate = folder / filename
            if candidate.exists():
                return candidate
        return None

    def _load_or_seed_dimensions(self):
        card_path = self._find_csv("dim_card.csv")
        cust_path = self._find_csv("dim_customer.csv")
        merch_path = self._find_csv("dim_merchant.csv")
        chan_path = self._find_csv("dim_channel.csv")

        if all([card_path, cust_path, merch_path, chan_path]):
            cards_df = pd.read_csv(card_path)
            customers_df = pd.read_csv(cust_path)
            merchants_df = pd.read_csv(merch_path)
            channels_df = pd.read_csv(chan_path)

            if "is_current" in customers_df.columns:
                customers_df = customers_df[customers_df["is_current"].astype(str).str.lower() == "true"]
            if "is_current" in cards_df.columns:
                cards_df = cards_df[cards_df["is_current"].astype(str).str.lower() == "true"]
            if "is_current" in merchants_df.columns:
                merchants_df = merchants_df[merchants_df["is_current"].astype(str).str.lower() == "true"]

            cust_by_key = customers_df.set_index("customer_key").to_dict("index") if "customer_key" in customers_df.columns else {}
            cust_by_id = customers_df.set_index("customer_id").to_dict("index") if "customer_id" in customers_df.columns else {}

            cards = []
            for row in cards_df.to_dict("records"):
                cust = None
                if "customer_id" in row and row["customer_id"] in cust_by_id:
                    cust = cust_by_id[row["customer_id"]]
                elif "customer_key" in row and row["customer_key"] in cust_by_key:
                    cust = cust_by_key[row["customer_key"]]
                if cust:
                    row["_customer"] = cust
                    cards.append(row)

            return cards, merchants_df.to_dict("records"), channels_df.to_dict("records")

        # Fallback in-memory seeds if CSVs are not placed locally inside D:\visa
        customers = {
            f"C{i:03d}": {
                "customer_id": f"C{i:03d}",
                "home_country": random.choice(["US", "IN", "UK", "SG"]),
                "risk_tier": random.choice(["LOW", "LOW", "MEDIUM", "HIGH"]),
            }
            for i in range(1, 51)
        }
        cards = [
            {
                "card_token": f"tok_{1000 + i}",
                "customer_id": f"C{(i % 50) + 1:03d}",
                "card_status": "FROZEN" if i % 15 == 0 else "ACTIVE",
                "_customer": customers[f"C{(i % 50) + 1:03d}"],
            }
            for i in range(1, 81)
        ]
        merchants = [
            {
                "merchant_id": f"M{i:03d}",
                "merchant_country": random.choice(["US", "IN", "UK", "SG", "AE", "BR"]),
                "risk_category": "HIGH" if i % 5 == 0 else "LOW",
            }
            for i in range(1, 41)
        ]
        channels = [
            {"channel_key": 1, "card_presence": "CP"},
            {"channel_key": 2, "card_presence": "CNP"},
        ]
        return cards, merchants, channels

    def _pick_channel(self, card_presence: str | None = None) -> dict:
        if card_presence:
            matches = [
                c for c in self.channels
                if card_presence in str(c.get("card_presence", "")).upper()
            ]
            if matches:
                return random.choice(matches)
        return random.choice(self.channels)

    def _pick_merchant(self, country: str | None = None, exclude_country: str | None = None, risk: str | None = None) -> dict:
        pool = self.merchants
        if country:
            sub = [m for m in pool if m.get("merchant_country") == country]
            if sub:
                pool = sub
        if exclude_country:
            sub = [m for m in pool if m.get("merchant_country") != exclude_country]
            if sub:
                pool = sub
        if risk:
            sub = [m for m in pool if str(m.get("risk_category", "")).upper() == risk]
            if sub:
                pool = sub
        return random.choice(pool)

    def next_transaction(self) -> TransactionEvent:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        is_fraud = 1 if random.random() < self.fraud_rate else 0

        if is_fraud == 1:
            fraud_type = random.choice([
                "card_testing_burst",
                "impossible_travel",
                "ato_spend_spike",
                "late_night_high_risk",
                "inactive_card_abuse",
                "merchant_enumeration",
            ])
            if fraud_type == "card_testing_burst":
                card = random.choice(self.active_cards)
                merchant = self._pick_merchant()
                channel = self._pick_channel("CNP")
                amount = round(random.uniform(1.0, 14.99), 2)
            elif fraud_type == "impossible_travel":
                card = random.choice(self.active_cards)
                merchant = self._pick_merchant(exclude_country=card["_customer"]["home_country"])
                channel = self._pick_channel("CP")
                amount = round(random.uniform(150.0, 950.0), 2)
            elif fraud_type == "ato_spend_spike":
                card = random.choice(self.active_cards)
                merchant = self._pick_merchant(risk="HIGH")
                channel = self._pick_channel("CNP")
                amount = round(float(np.random.lognormal(mean=6.8, sigma=0.5)), 2)
            elif fraud_type == "late_night_high_risk":
                card = random.choice(self.active_cards)
                merchant = self._pick_merchant(risk="HIGH")
                channel = self._pick_channel("CNP")
                amount = round(random.uniform(600.0, 2800.0), 2)
            elif fraud_type == "inactive_card_abuse":
                card = random.choice(self.inactive_cards)
                merchant = self._pick_merchant()
                channel = self._pick_channel("CNP")
                amount = round(random.uniform(100.0, 1200.0), 2)
            else:  # merchant_enumeration
                card = random.choice(self.active_cards)
                merchant = self._pick_merchant(risk="HIGH")
                channel = self._pick_channel("CNP")
                amount = random.choice([99.00, 199.00, 299.00, 499.00])
        else:
            fraud_type = "NONE"
            card = random.choice(self.active_cards)
            home_country = card["_customer"]["home_country"]
            if random.random() < 0.03:
                merchant = self._pick_merchant(exclude_country=home_country)
                amount = round(float(np.random.lognormal(mean=5.5, sigma=0.7)), 2)
            else:
                merchant = self._pick_merchant(country=home_country)
                amount = round(float(np.random.lognormal(mean=3.6, sigma=0.8)), 2)
            channel = self._pick_channel()

        is_cnp = "CNP" in str(channel.get("card_presence", "")).upper()
        ip_country = merchant["merchant_country"] if is_cnp else card["_customer"]["home_country"]

        return TransactionEvent(
            transaction_id=str(uuid.uuid4()),
            card_token=str(card["card_token"]),
            merchant_id=str(merchant["merchant_id"]),
            channel_key=int(channel["channel_key"]),
            transaction_ts=now,
            amount=amount,
            currency="USD",
            ip_country=str(ip_country),
            is_fraud=is_fraud,
            fraud_type=fraud_type,
        )
