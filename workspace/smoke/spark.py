"""Prueba de humo de la receta `spark`: Spark (spark-lab) con MinIO, MySQL,
MongoDB e Iceberg en Polaris.

    docker compose --profile spark up -d
    docker compose exec spark-lab python /workspace/smoke/spark.py

Pasos:
  1. S3A: escribe y lee Parquet en s3a://processed/smoke/spark_s3a.
  2. JDBC en paralelo: lee retail_db.orders de mysql-retail en 4 particiones.
  3. MongoDB: lee retail_db.product_catalog (aviso, no fallo, si no está mongodb).
  4. Iceberg: lee lago.smoke.clientes (la crea workspace/smoke/lakehouse.py) y
     escribe lago.smoke.clientes_spark, que después pueden leer DuckDB y PyIceberg.
Termina con código 0 si los pasos 1, 2 y 4 funcionan.
"""
import os
import sys

from pyspark.sql import SparkSession

FALLOS = []
spark = SparkSession.builder.appName("smoke-spark").getOrCreate()
print(f"Spark {spark.version} · master {spark.sparkContext.master}")


def paso(nombre, funcion, obligatorio=True):
    try:
        print(f"[OK]    {nombre}: {funcion()}")
    except Exception as e:  # noqa: BLE001
        etiqueta = "FALLO" if obligatorio else "AVISO"
        if obligatorio:
            FALLOS.append(nombre)
        print(f"[{etiqueta}] {nombre}: {type(e).__name__}: {str(e).splitlines()[0][:200]}")


def s3a():
    ruta = "s3a://processed/smoke/spark_s3a"
    spark.range(100).withColumnRenamed("id", "n").coalesce(1).write.mode("overwrite").parquet(ruta)
    n = spark.read.parquet(ruta).count()
    assert n == 100, n
    return f"{n} filas escritas y leídas en {ruta}"


def jdbc():
    url = f"jdbc:mysql://{os.environ['MYSQL_HOST']}:3306/{os.environ['MYSQL_DATABASE_SOURCE']}"
    props = {"user": os.environ["MYSQL_USER"], "password": os.environ["MYSQL_PASSWORD"],
             "driver": "com.mysql.cj.jdbc.Driver"}
    limites = (spark.read.jdbc(url, "(SELECT MIN(order_id) lo, MAX(order_id) hi FROM orders) t",
                               properties=props).first())
    df = spark.read.jdbc(url, "orders", column="order_id",
                         lowerBound=limites["lo"], upperBound=limites["hi"],
                         numPartitions=4, properties=props)
    return f"{df.count()} pedidos en {df.rdd.getNumPartitions()} particiones"


def mongo():
    df = (spark.read.format("mongodb")
          .option("connection.uri", os.environ["MONGO_URI"])
          .option("database", "retail_db")
          .option("collection", "product_catalog")
          .load())
    return f"{df.count()} documentos; columnas: {', '.join(sorted(df.columns))}"


def iceberg():
    origen = spark.table("lago.smoke.clientes")
    n = origen.count()
    origen.writeTo("lago.smoke.clientes_spark").createOrReplace()
    m = spark.table("lago.smoke.clientes_spark").count()
    assert n == m, (n, m)
    return f"lago.smoke.clientes ({n} filas) copiada a lago.smoke.clientes_spark"


paso("S3A contra MinIO", s3a)
paso("JDBC paralelo contra mysql-retail", jdbc)
paso("Conector de MongoDB", mongo, obligatorio=False)
paso("Iceberg en Polaris", iceberg)

spark.stop()
print("\nTodo correcto." if not FALLOS else f"\nFallos: {', '.join(FALLOS)}")
sys.exit(1 if FALLOS else 0)
