"""Prueba de humo de la receta `fuentes`: MySQL, MongoDB y MinIO desde el lab.

    docker compose --profile fuentes up -d
    docker compose exec lab python /workspace/smoke/fuentes.py

Termina con código 0 si todo responde como se espera y con 1 si algo falla.
Usa las variables de entorno que el compose inyecta en el nodo lab.
"""
import os
import sys

FALLOS = []


def comprueba(nombre, funcion):
    try:
        detalle = funcion()
        print(f"[OK]    {nombre}: {detalle}")
    except Exception as e:  # noqa: BLE001 — queremos ver cualquier fallo
        FALLOS.append(nombre)
        print(f"[FALLO] {nombre}: {type(e).__name__}: {e}")


def mysql_retail():
    import pymysql

    con = pymysql.connect(
        host=os.environ["MYSQL_HOST"],
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ.get("MYSQL_DATABASE_SOURCE", "retail_db"),
    )
    with con, con.cursor() as cur:
        conteos = {}
        for tabla in ("departments", "categories", "products", "customers", "orders", "order_items"):
            cur.execute(f"SELECT count(*) FROM {tabla}")
            conteos[tabla] = cur.fetchone()[0]
    assert conteos["products"] > 0, "products está vacía"
    return conteos


def mongo_lectura():
    from pymongo import MongoClient

    cli = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    col = cli["retail_db"]["product_catalog"]
    total = col.count_documents({})
    con_resenas = col.count_documents({"reviews": {"$exists": True}})
    assert total > 0, "product_catalog está vacía"
    return f"{total} productos, {con_resenas} con reseñas"


def mongo_solo_lectura():
    from pymongo import MongoClient
    from pymongo.errors import OperationFailure

    cli = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    try:
        cli["retail_db"]["product_catalog"].insert_one({"_id": -1, "name": "no debería entrar"})
    except OperationFailure as e:
        return f"escritura rechazada como se esperaba (código {e.code})"
    raise AssertionError(f"el usuario {os.environ.get('MONGO_USER')} ha podido escribir")


def minio_buckets():
    import boto3

    s3 = boto3.client("s3")  # endpoint y credenciales de las variables AWS_*
    buckets = sorted(b["Name"] for b in s3.list_buckets()["Buckets"])
    faltan = {"raw-data", "processed", "warehouse"} - set(buckets)
    assert not faltan, f"faltan los buckets {sorted(faltan)}"
    return buckets


if __name__ == "__main__":
    comprueba("mysql-retail (usuario iabd)", mysql_retail)
    comprueba("mongodb lectura", mongo_lectura)
    comprueba("mongodb solo lectura", mongo_solo_lectura)
    comprueba("minio buckets", minio_buckets)
    print("\nTodo correcto." if not FALLOS else f"\nFallos: {', '.join(FALLOS)}")
    sys.exit(1 if FALLOS else 0)
