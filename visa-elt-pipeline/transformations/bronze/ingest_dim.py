from pyspark import pipelines as dp
from pyspark.sql import functions as F  

SOURCE_FILE_PATH= '/Volumes/visa/visa_data/csv-volume'

def read_bronze_csv(filename):
    return(
        spark.readStream    
        .format('cloudFiles')
        .option('cloudFiles.format', 'csv')
        .option('header', 'true')
        .option("pathGlobFilter", filename)
        .load(SOURCE_FILE_PATH)
        .withColumn('_source_file', F.col('_metadata.file_path'))
        .withColumn('_ingested_at', F.current_timestamp())
    )

@dp.table(name="bronze_dim_customer")
def bronze_dim_customer():
    return read_bronze_csv("dim_customer.csv")


@dp.table(name="bronze_dim_card")
def bronze_dim_card():
    return read_bronze_csv("dim_card.csv")


@dp.table(name="bronze_dim_merchant")
def bronze_dim_merchant():
    return read_bronze_csv("dim_merchant.csv")


@dp.table(name="bronze_dim_channel")
def bronze_dim_channel():   
    return read_bronze_csv("dim_channel.csv")
