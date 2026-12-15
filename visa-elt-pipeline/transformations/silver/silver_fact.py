from pyspark import pipelines as dp
from pyspark.sql import functions as F

@dp.view(name="vw_clean_bronze_transactions")
@dp.expect_or_drop("valid_transaction_id", "transaction_id IS NOT NULL")
@dp.expect_or_drop("valid_card_token", "card_token IS NOT NULL")
@dp.expect_or_drop("valid_timestamp", "transaction_ts IS NOT NULL")
@dp.expect("positive_amount", "amount > 0")
def vw_clean_bronze_transactions():
    return (
        spark.readStream.table("bronze_transactions")
        # Watermark + dropDuplicates handles network retries within a 24-hour window
        .withWatermark("transaction_ts", "24 hours")
        .dropDuplicates(["transaction_id"])
    )
@dp.table(
    name="silver_fact_transactions",
    comment="Cleaned payment transactions enriched with point-in-time SCD Type 2 dimension attributes",
)
def silver_fact_transactions():
    tx = spark.readStream.table("vw_clean_bronze_transactions").alias("t")

    # Static snapshots of Silver dimensions for stream-static point-in-time lookups
    card = spark.read.table("silver_dim_card").alias("c")
    cust = spark.read.table("silver_dim_customer").alias("cust")
    merch = spark.read.table("silver_dim_merchant").alias("m")
    chan = spark.read.table("silver_dim_channel").alias("ch")

    # Join 1: Transaction -> Card (Point-in-Time)
    tx_card = tx.join(
        card,
        on=(
            (F.col("t.card_token") == F.col("c.card_token"))
            & (F.col("t.transaction_ts") >= F.col("c.__START_AT"))
            & (
                F.col("c.__END_AT").isNull()
                | (F.col("t.transaction_ts") < F.col("c.__END_AT"))
            )
        ),
        how="left",
    )

    # Resolve customer join key depending on whether card carries customer_id or customer_key
    card_cols = spark.table("silver_dim_card").columns
    cust_cols = spark.table("silver_dim_customer").columns
    cust_join_col = "customer_id" if ("customer_id" in card_cols and "customer_id" in cust_cols) else "customer_key"

    # Join 2: Card -> Customer (Point-in-Time)
    tx_card_cust = tx_card.join(
        cust,
        on=(
            (F.col(f"c.customer_key") == F.col(f"cust.customer_key"))
            & (F.col("t.transaction_ts") >= F.col("cust.__START_AT"))
            & (
                F.col("cust.__END_AT").isNull()
                | (F.col("t.transaction_ts") < F.col("cust.__END_AT"))
            )
        ),
        how="left",
    )

    # Join 3: Transaction -> Merchant (Point-in-Time)
    tx_card_cust_merch = tx_card_cust.join(
        merch,
        on=(
            (F.col("t.merchant_id") == F.col("m.merchant_id"))
            & (F.col("t.transaction_ts") >= F.col("m.__START_AT"))
            & (
                F.col("m.__END_AT").isNull()
                | (F.col("t.transaction_ts") < F.col("m.__END_AT"))
            )
        ),
        how="left",
    )

    # Join 4: Transaction -> Channel (Static Lookup)
    enriched = tx_card_cust_merch.join(
        chan,
        on=(F.col("t.channel_key") == F.col("ch.channel_key")),
        how="left",
    )

    return enriched.select(
        # Transaction Identifiers & Core Measures
        F.col("t.transaction_id"),
        F.col("t.transaction_ts"),
        F.col("t.amount"),
        F.col("t.currency"),
        F.col("t.ip_country"),

        # Business Keys
        F.col("t.card_token"),
        F.col("cust.customer_id"),
        F.col("t.merchant_id"),
        F.coalesce(F.col("t.channel_key"), F.lit(-1)).alias("channel_key"),

        # Card Attributes (at transaction time)
        F.col("c.card_product"),
        F.col("c.card_network"),
        F.col("c.issue_country"),
        F.col("c.card_status"),

        # Customer Attributes (at transaction time)
        F.col("cust.customer_segment"),
        F.col("cust.home_country"),
        F.col("cust.home_region"),
        F.col("cust.risk_tier").alias("customer_risk_tier"),

        # Merchant Attributes (at transaction time)
        F.col("m.merchant_name"),
        F.col("m.merchant_category_code"),
        F.col("m.merchant_category"),
        F.col("m.merchant_country"),
        F.col("m.merchant_city"),
        F.col("m.risk_category").alias("merchant_risk_category"),
        F.col("m.merchant_status"),

        # Channel Attributes
        F.col("ch.channel_type"),
        F.col("ch.card_presence"),
        F.col("ch.entry_mode"),
        F.col("ch.authentication_method"),
        F.col("ch.device_type"),

        # Ground-Truth Labels (for Gold training & monitoring)
        F.col("t.is_fraud"),
        F.col("t.fraud_type"),
        F.current_timestamp().alias("_silver_processed_at"),
    )
