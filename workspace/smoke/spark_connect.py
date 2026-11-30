"""Prueba de humo de la receta `spark-airflow`: Airflow -> Spark Connect.

Se ejecuta con el Python del entorno ELT de Airflow, que trae el cliente ligero
pyspark-client (sin Java). El trabajo lo hace el servidor spark-connect.

    docker compose --profile spark-airflow up -d
    docker compose exec airflow-scheduler /opt/airflow/elt/bin/python /workspace/smoke/spark_connect.py

Pasos:
  1. Conectar con SPARK_REMOTE (sc://spark-connect:15002) y hacer un cálculo.
  2. Leer la tabla Iceberg smoke.clientes (la crea workspace/smoke/lakehouse.py)
     y escribir smoke.clientes_connect en el catálogo lago.
Termina con código 0 si todo funciona.
"""
import os
import sys

from pyspark.sql import SparkSession

REMOTE = os.environ.get("SPARK_REMOTE", "sc://spark-connect:15002")
FALLOS = []

spark = SparkSession.builder.remote(REMOTE).getOrCreate()
print(f"Conectado a {REMOTE}: Spark {spark.version} ({type(spark).__module__})")

# --- 1. Cálculo sencillo -------------------------------------------------------
total = spark.range(1_000_000).selectExpr("sum(id) AS s").first()["s"]
print(f"1) suma de 0..999999 = {total}")
if total != 499999500000:
    FALLOS.append("cálculo")

# --- 2. Iceberg en Polaris -------------------------------------------------------
try:
    origen = spark.table("lago.smoke.clientes")
    n = origen.count()
    origen.writeTo("lago.smoke.clientes_connect").createOrReplace()
    m = spark.table("lago.smoke.clientes_connect").count()
    print(f"2) lago.smoke.clientes: {n} filas; lago.smoke.clientes_connect: {m} filas")
    if n != m:
        FALLOS.append("iceberg")
except Exception as e:  # noqa: BLE001
    FALLOS.append("iceberg")
    print(f"2) FALLO con Iceberg: {type(e).__name__}: {str(e).splitlines()[0]}")
    print("   ¿Has lanzado antes workspace/smoke/lakehouse.py? ¿Está Polaris levantado?")

spark.stop()
print("\nTodo correcto." if not FALLOS else f"\nFallos: {', '.join(FALLOS)}")
sys.exit(1 if FALLOS else 0)
