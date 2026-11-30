"""Prueba de humo de la receta `streaming`: Kafka + Structured Streaming hacia Iceberg.

    docker compose --profile streaming up -d
    docker compose exec spark-lab python /workspace/smoke/streaming.py

Pasos:
  1. Productor (confluent-kafka): publica 500 pedidos de retail_db, con su
     importe, en el topic smoke-pedidos. Los pedidos se leen de MySQL con Spark.
  2. Structured Streaming: lee el topic, agrega por ventanas de 1 día y estado
     (con watermark) y escribe en la tabla Iceberg lago.smoke.pedidos_ventana.
     Para que la prueba termine sola usa trigger(availableNow=True) y el modo
     complete; las sesiones de Structured Streaming usan append con watermark.
  3. Lee la tabla resultante.
Termina con código 0 si la tabla tiene filas.
"""
import json
import os
import sys
import time

from confluent_kafka import Producer
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
TOPIC = "smoke-pedidos"
TABLA = "lago.smoke.pedidos_ventana"
CHECKPOINT = f"s3a://processed/smoke/checkpoints/pedidos_ventana_{int(time.time())}"

spark = SparkSession.builder.appName("smoke-streaming").getOrCreate()

# --- 1. Productor ---------------------------------------------------------------
url = f"jdbc:mysql://{os.environ['MYSQL_HOST']}:3306/{os.environ['MYSQL_DATABASE_SOURCE']}"
props = {"user": os.environ["MYSQL_USER"], "password": os.environ["MYSQL_PASSWORD"],
         "driver": "com.mysql.cj.jdbc.Driver"}
consulta = """(SELECT o.order_id, o.order_date, o.order_status,
                      SUM(oi.order_item_subtotal) AS importe
               FROM orders o JOIN order_items oi ON oi.order_item_order_id = o.order_id
               GROUP BY o.order_id, o.order_date, o.order_status
               ORDER BY o.order_id LIMIT 500) t"""
pedidos = spark.read.jdbc(url, consulta, properties=props).collect()

productor = Producer({"bootstrap.servers": BOOTSTRAP})
for p in pedidos:
    evento = {"order_id": p.order_id, "order_ts": p.order_date.isoformat(),
              "status": p.order_status, "importe": float(p.importe)}
    productor.produce(TOPIC, key=str(p.order_id), value=json.dumps(evento))
pendientes = productor.flush(30)
print(f"1) Productor: {len(pedidos)} pedidos publicados en {TOPIC} (sin confirmar: {pendientes})")
assert pendientes == 0

# --- 2. Structured Streaming -> Iceberg -----------------------------------------------
esquema = StructType([
    StructField("order_id", LongType()), StructField("order_ts", StringType()),
    StructField("status", StringType()), StructField("importe", DoubleType()),
])
eventos = (spark.readStream.format("kafka")
           .option("kafka.bootstrap.servers", BOOTSTRAP)
           .option("subscribe", TOPIC)
           .option("startingOffsets", "earliest")
           .load()
           .select(F.from_json(F.col("value").cast("string"), esquema).alias("e"))
           .select("e.*")
           .withColumn("order_ts", F.to_timestamp("order_ts")))
ventanas = (eventos.withWatermark("order_ts", "1 day")
            .groupBy(F.window("order_ts", "1 day"), "status")
            .agg(F.count("*").alias("pedidos"), F.round(F.sum("importe"), 2).alias("importe")))

spark.sql("CREATE NAMESPACE IF NOT EXISTS lago.smoke")
consulta_stream = (ventanas.writeStream
                   .format("iceberg")
                   .outputMode("complete")
                   .option("checkpointLocation", CHECKPOINT)
                   .trigger(availableNow=True)
                   .toTable(TABLA))
consulta_stream.awaitTermination()
print(f"2) Structured Streaming: consulta terminada, checkpoint en {CHECKPOINT}")

# --- 3. Resultado -------------------------------------------------------------------
resultado = spark.table(TABLA)
n = resultado.count()
print(f"3) {TABLA}: {n} filas")
resultado.orderBy("window").show(5, truncate=False)

spark.stop()
print("\nTodo correcto." if n > 0 else "\nFallo: la tabla está vacía.")
sys.exit(0 if n > 0 else 1)
