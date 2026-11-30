"""Conexiones al lakehouse del curso desde el contenedor lab.

    from lago import catalogo, duckdb_lago, duckdb_retail

Las variables de entorno las inyecta el compose en el contenedor lab.
"""
import os

import duckdb
from pyiceberg.catalog import load_catalog

# Catálogo Iceberg (Polaris)
URI = os.environ["POLARIS_URI"]                 # http://polaris:8181/api/catalog
WAREHOUSE = os.environ["POLARIS_WAREHOUSE"]     # iabd
CLIENT_ID, CLIENT_SECRET = os.environ["POLARIS_CREDENTIAL"].split(":", 1)

# Almacenamiento (MinIO)
S3_KEY = os.environ["AWS_ACCESS_KEY_ID"]
S3_SECRET = os.environ["AWS_SECRET_ACCESS_KEY"]

# Origen relacional (MySQL)
MYSQL = (f"host={os.environ['MYSQL_HOST']} user={os.environ['MYSQL_USER']} "
         f"password={os.environ['MYSQL_PASSWORD']} "
         f"database={os.environ.get('MYSQL_DATABASE_SOURCE', 'retail_db')}")


def catalogo():
    """Catálogo de Polaris para PyIceberg."""
    return load_catalog("polaris", **{
        "type": "rest",
        "uri": URI,
        "warehouse": WAREHOUSE,
        "credential": f"{CLIENT_ID}:{CLIENT_SECRET}",
        "scope": "PRINCIPAL_ROLE:ALL",
        # MinIO no reparte credenciales temporales: cada cliente usa las suyas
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


def duckdb_lago(con=None):
    """Conexión DuckDB con el catálogo de Polaris adjunto como `lago`."""
    con = con or duckdb.connect()
    con.execute("LOAD httpfs; LOAD iceberg;")
    # Credenciales de MinIO, para leer y escribir los ficheros
    con.execute(f"""
        CREATE OR REPLACE SECRET minio (
            TYPE s3, KEY_ID '{S3_KEY}', SECRET '{S3_SECRET}', REGION 'us-east-1',
            ENDPOINT 'minio:9000', URL_STYLE 'path', USE_SSL false)""")
    # Credenciales de Polaris, para hablar con el catálogo (OAuth2)
    con.execute(f"""
        CREATE OR REPLACE SECRET polaris (
            TYPE iceberg, CLIENT_ID '{CLIENT_ID}', CLIENT_SECRET '{CLIENT_SECRET}',
            OAUTH2_SCOPE 'PRINCIPAL_ROLE:ALL', OAUTH2_SERVER_URI '{URI}/v1/oauth/tokens')""")
    con.execute(f"""
        ATTACH IF NOT EXISTS '{WAREHOUSE}' AS lago (
            TYPE iceberg, SECRET polaris, ENDPOINT '{URI}', ACCESS_DELEGATION_MODE 'none')""")
    return con


def duckdb_retail(con=None):
    """Conexión DuckDB con retail_db (MySQL) adjunta como `retail`."""
    con = con or duckdb.connect()
    con.execute("LOAD mysql;")
    con.execute(f"ATTACH IF NOT EXISTS '{MYSQL}' AS retail (TYPE mysql)")
    return con
