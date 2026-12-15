from pyspark import pipelines as dp
from pyspark.sql import functions as F

@dp.view(name="vw_clean_bronze_customer")
def vw_clean_bronze_customer():
    return(
        spark.readStream.table("bronze_dim_customer")
        .withColumn("effective_from_ts", F.to_timestamp("effective_from"))
        .withColumn("customer_since_dt", F.to_date("customer_since"))
        .filter(F.col("customer_id").isNotNull())
    )

dp.create_streaming_table(
    name="silver_dim_customer",
    comment="SCD Type 2 customer dimension managed automatically via Auto cdc"
)

dp.create_auto_cdc_flow(
    target="silver_dim_customer",
    source="vw_clean_bronze_customer",
    keys=["customer_id"],
    sequence_by = F.col("effective_from_ts"),
    stored_as_scd_type=2,
    except_column_list=["_source_file", "_ingested_at", "effective_from", "effective_to", "is_current"],
)

@dp.view(name="vw_clean_bronze_card")
def vw_clean_bronze_card():
    return (
        spark.readStream.table("bronze_dim_card")
        .withColumn("effective_from_ts", F.to_timestamp("effective_from"))
        .withColumn("opened_dt", F.to_date("opened_date"))
        .filter(F.col("card_token").isNotNull())
    )

dp.create_streaming_table(
    name="silver_dim_card",
    comment="SCD Type 2 card dimension managed automatically via AUTO CDC"
)

dp.create_auto_cdc_flow(
    target="silver_dim_card",
    source="vw_clean_bronze_card",
    keys=["card_token"],
    sequence_by=F.col("effective_from_ts"),
    stored_as_scd_type=2,
    except_column_list=["_source_file", "_ingested_at", "effective_from", "effective_to", "is_current", "card_key"],
)

@dp.view(name="vw_clean_bronze_merchant")
def vw_clean_bronze_merchant():
    return (
        spark.readStream.table("bronze_dim_merchant")
        .withColumn("effective_from_ts", F.to_timestamp("effective_from"))
        .withColumn("onboarded_dt", F.to_date("onboarded_date"))
        .filter(F.col("merchant_id").isNotNull())
    )

dp.create_streaming_table(
    name="silver_dim_merchant",
    comment="SCD Type 2 merchant dimension managed automatically via AUTO CDC"
)

dp.create_auto_cdc_flow(
    target="silver_dim_merchant",
    source="vw_clean_bronze_merchant",
    keys=["merchant_id"],
    sequence_by=F.col("effective_from_ts"),
    stored_as_scd_type=2,
    except_column_list=["_source_file", "_ingested_at", "effective_from", "effective_to", "is_current", "merchant_key"],
)

@dp.table(
    name="silver_dim_channel",
    comment="Clean static lookup table for payment channels"
)
def silver_dim_channel():
    return (
        spark.read.table("bronze_dim_channel")
        .withColumn("channel_key", F.col("channel_key").cast("long"))
        .drop("_source_file", "_ingested_at")
        .dropDuplicates(["channel_key"])
    )

