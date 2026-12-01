"""Prueba de humo del lakehouse: PyIceberg y DuckDB sobre el catálogo Polaris.

    docker compose --profile orquestacion up -d     # o polaris + lab
    docker compose exec lab python /workspace/smoke/lakehouse.py

Pasos:
  1. PyIceberg crea smoke.clientes (borrándola antes si existía) y añade 3 filas.
  2. DuckDB se conecta al mismo catálogo, lee la tabla e inserta una fila.
  3. PyIceberg vuelve a cargar la tabla y ve la fila de DuckDB (4 filas).
  4. (Aviso, no fallo) DuckDB intenta un MERGE INTO sobre la tabla.

La tabla smoke.clientes se queda creada: la prueba de Spark la lee después.
Termina con código 0 si los pasos 1-3 funcionan.
"""
import os
import sys

import duckdb
import pyarrow as pa
from pyiceberg.catalog.rest import RestCatalog

URI = os.environ["POLARIS_URI"]                  # http://polaris:8181/api/catalog
WAREHOUSE = os.environ["POLARIS_WAREHOUSE"]      # iabd
CLIENT_ID, CLIENT_SECRET = os.environ["POLARIS_CREDENTIAL"].split(":", 1)
S3_KEY = os.environ["AWS_ACCESS_KEY_ID"]
S3_SECRET = os.environ["AWS_SECRET_ACCESS_KEY"]
TABLA = "smoke.clientes"

# --- 1. PyIceberg -----------------------------------------------------------
cat = RestCatalog("polaris", **{
    "uri": URI,
    "warehouse": WAREHOUSE,
    "credential": f"{CLIENT_ID}:{CLIENT_SECRET}",
    "scope": "PRINCIPAL_ROLE:ALL",
    # MinIO no da credenciales temporales (stsUnavailable): cada cliente usa las suyas
    "s3.endpoint": "http://minio:9000",
    "s3.access-key-id": S3_KEY,
    "s3.secret-access-key": S3_SECRET,
    "s3.path-style-access": "true",
    "s3.region": "us-east-1",
    # PyIceberg pide "vended-credentials" por defecto y Polaris lo rechaza si el
    # catálogo no puede emitirlas (MinIO sin STS). Con "none" el cliente usa
    # las claves s3.* de arriba.
    "header.X-Iceberg-Access-Delegation": "none",
})
cat.create_namespace_if_not_exists("smoke")
if cat.table_exists(TABLA):
    cat.purge_table(TABLA)
datos = pa.table({
    "id_cliente": pa.array([1, 2, 3], pa.int64()),
    "nombre": pa.array(["Marina", "Andreu", "Marta"], pa.string()),
    "ciudad": pa.array(["Elche", "Alicante", "Valencia"], pa.string()),
})
tabla = cat.create_table(TABLA, schema=datos.schema)
tabla.append(datos)
n1 = tabla.scan().to_arrow().num_rows
print(f"1) PyIceberg: {n1} filas en {TABLA} ({tabla.metadata_location})")
assert n1 == 3

# --- 2. DuckDB --------------------------------------------------------------
con = duckdb.connect()
con.execute("LOAD httpfs; LOAD iceberg;")
con.execute(f"""CREATE SECRET minio (TYPE s3, KEY_ID '{S3_KEY}', SECRET '{S3_SECRET}',
                REGION 'us-east-1', ENDPOINT 'minio:9000', URL_STYLE 'path', USE_SSL false)""")
con.execute(f"""CREATE SECRET polaris (TYPE iceberg, CLIENT_ID '{CLIENT_ID}',
                CLIENT_SECRET '{CLIENT_SECRET}', OAUTH2_SCOPE 'PRINCIPAL_ROLE:ALL',
                OAUTH2_SERVER_URI '{URI}/v1/oauth/tokens')""")
con.execute(f"""ATTACH '{WAREHOUSE}' AS lago (TYPE iceberg, SECRET polaris,
                ENDPOINT '{URI}', ACCESS_DELEGATION_MODE 'none')""")
print("2) DuckDB lee la tabla:")
print(con.sql(f"SELECT * FROM lago.{TABLA} ORDER BY id_cliente"))
con.execute(f"INSERT INTO lago.{TABLA} VALUES (4, 'Santi', 'Murcia')")

# --- 3. PyIceberg ve el cambio ----------------------------------------------
final = cat.load_table(TABLA).scan().to_arrow().sort_by("id_cliente")
print("3) PyIceberg tras el INSERT de DuckDB:", final.to_pylist())
assert final.num_rows == 4, f"Se esperaban 4 filas y hay {final.num_rows}"

# --- 4. MERGE desde DuckDB (informativo) ------------------------------------
try:
    con.execute(f"""
        MERGE INTO lago.{TABLA} AS t
        USING (SELECT 2::BIGINT AS id_cliente, 'Andreu' AS nombre, 'Elche' AS ciudad) AS s
        ON t.id_cliente = s.id_cliente
        WHEN MATCHED THEN UPDATE SET ciudad = s.ciudad
        WHEN NOT MATCHED THEN INSERT VALUES (s.id_cliente, s.nombre, s.ciudad)
    """)
    ciudad = con.sql(f"SELECT ciudad FROM lago.{TABLA} WHERE id_cliente = 2").fetchone()[0]
    print(f"4) MERGE desde DuckDB: correcto (ciudad de Andreu = {ciudad})")
except duckdb.Error as e:
    print(f"4) AVISO: DuckDB no ha podido hacer MERGE sobre Iceberg: {e}")

print("\nOK: PyIceberg y DuckDB comparten el catálogo de Polaris.")
sys.exit(0)
