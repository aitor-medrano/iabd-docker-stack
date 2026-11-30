#!/bin/bash
# Punto de entrada de los contenedores de Spark del curso.
#   1. Genera $SPARK_HOME/conf/spark-defaults.conf desde la plantilla.
#   2. Deja PySpark importable (python/ y py4j de la distribución de Spark).
#   3. Ejecuta el comando del servicio (Jupyter, master, worker o Connect).
set -e

python3 /opt/iabd/render_conf.py /opt/iabd/spark-defaults.conf.template \
  "${SPARK_HOME}/conf/spark-defaults.conf"

PY4J=$(ls "${SPARK_HOME}"/python/lib/py4j-*-src.zip | head -n 1)
export PYTHONPATH="${SPARK_HOME}/python:${PY4J}${PYTHONPATH:+:${PYTHONPATH}}"

exec "$@"
