"""Prueba de humo de los usuarios de MinIO que crea minio-init.

    docker compose --profile fuentes up -d
    docker compose exec lab python /workspace/smoke/minio.py

Pasos con el usuario del nodo lab (variables AWS_* del contenedor):
  1. Lista los buckets: tienen que estar raw-data, processed y warehouse.
  2. Escribe, lee y borra un objeto en processed (política readwrite).
  3. Intenta administrar MinIO con mc (`mc admin user list`): tiene que fallar.

Opcional, con el usuario de Polaris (solo bucket warehouse), pasando sus
credenciales del .env al ejecutar:
    docker compose exec -e MINIO_POLARIS_USER=polaris \\
        -e MINIO_POLARIS_PASSWORD=polarisminio123 lab python /workspace/smoke/minio.py
  4. Escribe y borra en warehouse: tiene que poder.
  5. Escribe en processed: tiene que fallar con AccessDenied.
Termina con código 0 si todo se comporta como se espera.
"""
import os
import subprocess
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

ENDPOINT = os.environ.get("AWS_ENDPOINT_URL", "http://minio:9000")
FALLOS = []


def cliente(usuario, clave):
    return boto3.client("s3", endpoint_url=ENDPOINT, aws_access_key_id=usuario,
                        aws_secret_access_key=clave, region_name="us-east-1",
                        config=Config(s3={"addressing_style": "path"}))


def comprobar(nombre, ok, detalle=""):
    print(f"[{'OK' if ok else 'FALLO'}] {nombre}{': ' + detalle if detalle else ''}")
    if not ok:
        FALLOS.append(nombre)


def denegado(funcion):
    """True si la operación falla con AccessDenied."""
    try:
        funcion()
        return False
    except ClientError as e:
        return e.response["Error"]["Code"] == "AccessDenied"


# --- Usuario lab ---------------------------------------------------------------
usuario = os.environ["AWS_ACCESS_KEY_ID"]
s3 = cliente(usuario, os.environ["AWS_SECRET_ACCESS_KEY"])
print(f"Usuario del nodo lab: {usuario}")

buckets = {b["Name"] for b in s3.list_buckets()["Buckets"]}
comprobar("1) buckets visibles", {"raw-data", "processed", "warehouse"} <= buckets,
          ", ".join(sorted(buckets)))

clave = "smoke/minio.txt"
s3.put_object(Bucket="processed", Key=clave, Body=b"hola desde el lab")
leido = s3.get_object(Bucket="processed", Key=clave)["Body"].read()
s3.delete_object(Bucket="processed", Key=clave)
comprobar("2) escribir, leer y borrar en processed", leido == b"hola desde el lab")

admin = subprocess.run(["mc", "admin", "user", "list", "local"],
                       capture_output=True, text=True)
salida = (admin.stdout + admin.stderr).strip().splitlines()
comprobar("3) mc admin denegado", admin.returncode != 0,
          salida[-1] if salida else f"código {admin.returncode}")

# --- Usuario polaris (opcional) --------------------------------------------------
if os.environ.get("MINIO_POLARIS_USER"):
    pol = cliente(os.environ["MINIO_POLARIS_USER"], os.environ["MINIO_POLARIS_PASSWORD"])
    pol.put_object(Bucket="warehouse", Key="smoke/polaris.txt", Body=b"polaris")
    pol.delete_object(Bucket="warehouse", Key="smoke/polaris.txt")
    comprobar("4) polaris escribe en warehouse", True)
    comprobar("5) polaris no puede escribir en processed",
              denegado(lambda: pol.put_object(Bucket="processed", Key="smoke/x.txt", Body=b"x")))
else:
    print("(Sin MINIO_POLARIS_USER: no se prueba el usuario de Polaris)")

print("\nTodo correcto." if not FALLOS else f"\nFallos: {', '.join(FALLOS)}")
sys.exit(1 if FALLOS else 0)
