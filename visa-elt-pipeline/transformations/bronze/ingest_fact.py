from pyspark import pipelines as dp
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DecimalType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

SOURCE_FILE_PATH = "/Volumes/visa/visa_data/csv-volume"

# Explicit schema prevents Auto Loader from reading numeric/timestamp columns as strings
TRANSACTIONS_SCHEMA = StructType([
    StructField("transaction_id", StringType(), True),
    StructField("card_token", StringType(), True),
    StructField("merchant_id", StringType(), True),
    StructField("channel_key", LongType(), True),
    StructField("transaction_ts", TimestampType(), True),
    StructField("amount", DecimalType(12, 2), True),
    StructField("currency", StringType(), True),
    StructField("ip_country", StringType(), True),
    StructField("is_fraud", IntegerType(), True),
    StructField("fraud_type", StringType(), True),
])


@dp.table(
    name="bronze_transactions",
    comment="Raw ingested payment transactions from CSV volume",
)
def bronze_transactions():
    return (
        spark.readStream
        .format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("header", "true")
        .option("pathGlobFilter", "transactions*.csv")
        .schema(TRANSACTIONS_SCHEMA)
        .load(SOURCE_FILE_PATH)
        .withColumn("_source_file", F.col("_metadata.file_path"))
        .withColumn("_ingested_at", F.current_timestamp())
    )