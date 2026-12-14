import uuid
import random
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd

# ---------------------------------------------------------
# 1. Configuration
# ---------------------------------------------------------
SEED = 42
TOTAL_TRANSACTIONS = 100_000
FRAUD_RATE = 0.02  # ~2% fraud rate
DAYS_HISTORY = 45

DIM_PATHS = {
    "card": r"D:\visa\data\dimensions\dim_card.csv",
    "channel": r"D:\visa\data\dimensions\dim_channel.csv",
    "customer": r"D:\visa\data\dimensions\dim_customer.csv",
    "merchant": r"D:\visa\data\dimensions\dim_merchant.csv",
}
OUTPUT_CSV = r"D:\visa\data\fact\transactions.csv"

random.seed(SEED)
np.random.seed(SEED)


# ---------------------------------------------------------
# 2. Load & Index Active Dimension Records
# ---------------------------------------------------------
def load_dimensions():
    cards_df = pd.read_csv(DIM_PATHS["card"])
    channels_df = pd.read_csv(DIM_PATHS["channel"])
    customers_df = pd.read_csv(DIM_PATHS["customer"])
    merchants_df = pd.read_csv(DIM_PATHS["merchant"])

    # Filter active SCD Type 2 records where applicable
    if "is_current" in customers_df.columns:
        customers_df = customers_df[customers_df["is_current"].astype(str).str.lower() == "true"]
    if "is_current" in cards_df.columns:
        cards_df = cards_df[cards_df["is_current"].astype(str).str.lower() == "true"]
    if "is_current" in merchants_df.columns:
        merchants_df = merchants_df[merchants_df["is_current"].astype(str).str.lower() == "true"]

    # Map customer_key OR customer_id depending on which column your card CSV currently has
    cust_by_key = customers_df.set_index("customer_key").to_dict("index")
    cust_by_id = customers_df.set_index("customer_id").to_dict("index")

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

    merchants = merchants_df.to_dict("records")
    channels = channels_df.to_dict("records")

    return cards, merchants, channels


# ---------------------------------------------------------
# 3. Helper Filters for Dimension Attributes
# ---------------------------------------------------------
def pick_channel(channels, card_presence=None):
    if card_presence:
        filtered = [c for c in channels if str(c.get("card_presence", "")).upper() == card_presence]
        if filtered:
            return random.choice(filtered)
    return random.choice(channels)


def pick_merchant(merchants, country=None, exclude_country=None, risk_category=None):
    pool = merchants
    if country:
        sub = [m for m in pool if m.get("merchant_country") == country]
        if sub:
            pool = sub
    if exclude_country:
        sub = [m for m in pool if m.get("merchant_country") != exclude_country]
        if sub:
            pool = sub
    if risk_category:
        sub = [m for m in pool if str(m.get("risk_category", "")).upper() == risk_category]
        if sub:
            pool = sub
    return random.choice(pool)


def make_tx_record(card, merchant, channel, ts, amount, is_fraud, fraud_type="NONE"):
    cust = card["_customer"]
    # Simulate IP country matching merchant country for CNP or customer country for CP
    is_cnp = str(channel.get("card_presence", "")).upper() in ("CNP", "CARD_NOT_PRESENT", "ONLINE", "NOT_PRESENT")
    ip_country = merchant["merchant_country"] if is_cnp else cust["home_country"]

    return {
        "transaction_id": str(uuid.uuid4()),
        "card_token": card["card_token"],
        "merchant_id": merchant["merchant_id"],
        "channel_key": channel["channel_key"],
        "transaction_ts": ts.strftime("%Y-%m-%d %H:%M:%S"),
        "amount": round(float(amount), 2),
        "currency": "USD",
        "ip_country": ip_country,
        "is_fraud": int(is_fraud),
        # Keep fraud_type for debugging/EDA; drop it before training your ML model!
        "fraud_type": fraud_type,
    }


# ---------------------------------------------------------
# 4. Generate Legitimate + 6 Fraud Scenarios
# ---------------------------------------------------------
def generate_dataset():
    cards, merchants, channels = load_dimensions()
    active_cards = [c for c in cards if str(c.get("card_status", "ACTIVE")).upper() == "ACTIVE"]
    inactive_cards = [c for c in cards if str(c.get("card_status", "ACTIVE")).upper() != "ACTIVE"]
    if not inactive_cards:
        inactive_cards = random.sample(cards, k=max(1, len(cards) // 20))

    end_time = datetime.now(timezone.utc).replace(tzinfo=None)
    start_time = end_time - timedelta(days=DAYS_HISTORY)
    total_seconds = int((end_time - start_time).total_seconds())

    records = []
    target_fraud_rows = int(TOTAL_TRANSACTIONS * FRAUD_RATE)

    # --- A. Inject Fraud Typologies (~2% total rows) ---
    fraud_rows_created = 0
    while fraud_rows_created < target_fraud_rows:
        scenario = random.choices(
            [
                "card_testing_burst",
                "impossible_travel",
                "ato_spend_spike",
                "late_night_high_risk",
                "inactive_card_abuse",
                "merchant_enumeration",
            ],
            weights=[0.25, 0.15, 0.20, 0.15, 0.10, 0.15],
            k=1,
        )[0]

        base_ts = start_time + timedelta(seconds=random.randint(0, total_seconds - 7200))

        if scenario == "card_testing_burst":
            # 5 to 10 small CNP transactions within 3 minutes on one card
            card = random.choice(active_cards)
            burst_len = random.randint(5, 10)
            for i in range(burst_len):
                tx_ts = base_ts + timedelta(seconds=i * random.randint(10, 25))
                merchant = pick_merchant(merchants)
                channel = pick_channel(channels, card_presence="not_present")
                amt = np.random.uniform(1.00, 14.99)
                records.append(make_tx_record(card, merchant, channel, tx_ts, amt, 1, scenario))
                fraud_rows_created += 1

        elif scenario == "impossible_travel":
            # Legit domestic CP swipe followed 15-25 mins later by foreign CP swipe
            card = random.choice(active_cards)
            home_country = card["_customer"]["home_country"]
            m_dom = pick_merchant(merchants, country=home_country)
            m_for = pick_merchant(merchants, exclude_country=home_country)
            ch_cp = pick_channel(channels, card_presence="CP")

            records.append(make_tx_record(card, m_dom, ch_cp, base_ts, np.random.uniform(20, 120), 0, "NONE"))
            tx_ts_2 = base_ts + timedelta(minutes=random.randint(12, 25))
            records.append(make_tx_record(card, m_for, ch_cp, tx_ts_2, np.random.uniform(150, 950), 1, scenario))
            fraud_rows_created += 1

        elif scenario == "ato_spend_spike":
            # Low-risk customer suddenly hits HIGH-risk merchant for 5x-12x normal spend
            low_risk_cards = [c for c in active_cards if str(c["_customer"].get("risk_tier", "")).upper() == "LOW"]
            card = random.choice(low_risk_cards or active_cards)
            merchant = pick_merchant(merchants, risk_category="HIGH")
            channel = pick_channel(channels, card_presence="not_present")
            amt = np.random.lognormal(mean=6.8, sigma=0.5)  # ~$500 - $2,500
            records.append(make_tx_record(card, merchant, channel, base_ts, amt, 1, scenario))
            fraud_rows_created += 1

        elif scenario == "late_night_high_risk":
            # 2-3 back-to-back high-value purchases between 01:00 and 04:00
            card = random.choice(active_cards)
            night_ts = base_ts.replace(hour=random.randint(1, 3), minute=random.randint(0, 59))
            for i in range(random.randint(2, 3)):
                tx_ts = night_ts + timedelta(minutes=i * random.randint(4, 15))
                merchant = pick_merchant(merchants, risk_category="HIGH")
                channel = pick_channel(channels, card_presence="not_present")
                amt = np.random.uniform(600, 2800)
                records.append(make_tx_record(card, merchant, channel, tx_ts, amt, 1, scenario))
                fraud_rows_created += 1

        elif scenario == "inactive_card_abuse":
            # Frozen/expired/compromised card attempted online
            card = random.choice(inactive_cards)
            merchant = pick_merchant(merchants)
            channel = pick_channel(channels, card_presence="not_present")
            amt = np.random.uniform(100, 1200)
            records.append(make_tx_record(card, merchant, channel, base_ts, amt, 1, scenario))
            fraud_rows_created += 1

        elif scenario == "merchant_enumeration":
            # 6-10 distinct cards hitting one HIGH-risk merchant with round amounts in 10 mins
            merchant = pick_merchant(merchants, risk_category="HIGH")
            sampled_cards = random.sample(active_cards, k=min(8, len(active_cards)))
            round_amt = random.choice([99.00, 199.00, 299.00, 499.00])
            for i, card in enumerate(sampled_cards):
                tx_ts = base_ts + timedelta(seconds=i * random.randint(20, 60))
                channel = pick_channel(channels, card_presence="not_present")
                records.append(make_tx_record(card, merchant, channel, tx_ts, round_amt, 1, scenario))
                fraud_rows_created += 1

    # --- B. Fill Remaining Rows with Legitimate Traffic (+ Hard Negatives) ---
    remaining = TOTAL_TRANSACTIONS - len(records)
    for _ in range(remaining):
        card = random.choice(active_cards)
        home_country = card["_customer"]["home_country"]
        base_ts = start_time + timedelta(seconds=random.randint(0, total_seconds))

        # 3% Hard Negatives: legitimate foreign travel or big-ticket purchases
        if random.random() < 0.03:
            merchant = pick_merchant(merchants, exclude_country=home_country)
            channel = pick_channel(channels)
            amt = np.random.lognormal(mean=5.5, sigma=0.7)  # ~$150 - $900
        else:
            merchant = pick_merchant(merchants, country=home_country)
            channel = pick_channel(channels)
            # Realistic right-skewed normal spend (~$10 to $250)
            amt = np.random.lognormal(mean=3.6, sigma=0.8)

        records.append(make_tx_record(card, merchant, channel, base_ts, amt, 0, "NONE"))

    # Sort chronologically so Databricks window aggregations behave realistically
    df = pd.DataFrame(records)
    df = df.sort_values("transaction_ts").reset_index(drop=True)
    return df


if __name__ == "__main__":
    df = generate_dataset()
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Saved {len(df):,} rows to {OUTPUT_CSV}")
    print(f"Overall fraud rate: {df['is_fraud'].mean():.2%}")
    print("\nBreakdown by scenario:")
    print(df["fraud_type"].value_counts())