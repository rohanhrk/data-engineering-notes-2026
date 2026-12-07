
from pyspark.sql import SparkSession


spark = (
    SparkSession.builder
    .appName("P2P Spark Validation")
    .master("local[2]")
    .getOrCreate()
)

try:
    print("Spark version:", spark.version)

    df = spark.range(1, 6)

    df.show()

    print("Total records:", df.count())

finally:
    spark.stop()
