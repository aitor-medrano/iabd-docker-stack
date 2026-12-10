# Imagen de Spark del curso: una sola imagen para spark-lab (JupyterLab con
# PySpark), spark-master, los workers y el servidor de Spark Connect.
#
# Base oficial apache/spark (Ubuntu 22.04, Java 21, Python 3.10). Es
# multiarquitectura: en Apple Silicon corre como arm64 nativo.
# Las versiones llegan como build args desde el .env.

ARG SPARK_IMAGE=apache/spark:4.1.1-scala2.13-java21-python3-ubuntu
FROM ${SPARK_IMAGE}

USER root

ARG SPARK_VERSION=4.1.1
ARG ICEBERG_VERSION=1.11.0
ARG MYSQL_CONNECTOR_VERSION=8.4.0
ARG MONGO_SPARK_VERSION=11.1.0
ARG DELTA_VERSION=4.1.0
# Dependencias que fijan los POM de los conectores (comprobadas en Maven Central):
#   spark-sql-kafka-0-10_2.13 4.1.1 -> kafka-clients 3.9.1, commons-pool2 2.12.1
#     y spark-token-provider-kafka-0-10 (el resto ya viene con Spark)
#   mongo-spark-connector 11.1.0    -> mongodb-driver-sync [5.1.1,5.1.99)
#   hadoop-aws 3.4.2 (el Hadoop de Spark 4.1.1) -> AWS SDK bundle 2.29.52 y
#     analyticsaccelerator-s3 1.2.1
ARG KAFKA_CLIENTS_VERSION=3.9.1
ARG COMMONS_POOL2_VERSION=2.12.1
ARG MONGO_DRIVER_VERSION=5.1.4
ARG HADOOP_AWS_VERSION=3.4.2
ARG AWS_SDK_BUNDLE_VERSION=2.29.52
ARG ANALYTICS_ACCELERATOR_VERSION=1.2.1
ARG CONFLUENT_KAFKA_VERSION=2.16.2

ENV EXTRA_JARS_DIR=/opt/spark/extra-jars

# curl para los healthchecks (la imagen base solo trae wget)
RUN apt-get update && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

# JAR adicionales desde Maven Central. Si alguno no existe, la construcción falla.
RUN set -eux; \
    mkdir -p "${EXTRA_JARS_DIR}"; cd "${EXTRA_JARS_DIR}"; \
    M=https://repo1.maven.org/maven2; \
    for ruta in \
      org/apache/iceberg/iceberg-spark-runtime-4.1_2.13/${ICEBERG_VERSION}/iceberg-spark-runtime-4.1_2.13-${ICEBERG_VERSION}.jar \
      org/apache/iceberg/iceberg-aws-bundle/${ICEBERG_VERSION}/iceberg-aws-bundle-${ICEBERG_VERSION}.jar \
      org/apache/spark/spark-sql-kafka-0-10_2.13/${SPARK_VERSION}/spark-sql-kafka-0-10_2.13-${SPARK_VERSION}.jar \
      org/apache/spark/spark-token-provider-kafka-0-10_2.13/${SPARK_VERSION}/spark-token-provider-kafka-0-10_2.13-${SPARK_VERSION}.jar \
      org/apache/spark/spark-avro_2.13/${SPARK_VERSION}/spark-avro_2.13-${SPARK_VERSION}.jar \
      org/apache/kafka/kafka-clients/${KAFKA_CLIENTS_VERSION}/kafka-clients-${KAFKA_CLIENTS_VERSION}.jar \
      org/apache/commons/commons-pool2/${COMMONS_POOL2_VERSION}/commons-pool2-${COMMONS_POOL2_VERSION}.jar \
      com/mysql/mysql-connector-j/${MYSQL_CONNECTOR_VERSION}/mysql-connector-j-${MYSQL_CONNECTOR_VERSION}.jar \
      org/mongodb/spark/mongo-spark-connector_2.13/${MONGO_SPARK_VERSION}/mongo-spark-connector_2.13-${MONGO_SPARK_VERSION}.jar \
      org/mongodb/mongodb-driver-sync/${MONGO_DRIVER_VERSION}/mongodb-driver-sync-${MONGO_DRIVER_VERSION}.jar \
      org/mongodb/mongodb-driver-core/${MONGO_DRIVER_VERSION}/mongodb-driver-core-${MONGO_DRIVER_VERSION}.jar \
      org/mongodb/bson/${MONGO_DRIVER_VERSION}/bson-${MONGO_DRIVER_VERSION}.jar \
      org/mongodb/bson-record-codec/${MONGO_DRIVER_VERSION}/bson-record-codec-${MONGO_DRIVER_VERSION}.jar \
      org/apache/hadoop/hadoop-aws/${HADOOP_AWS_VERSION}/hadoop-aws-${HADOOP_AWS_VERSION}.jar \
      software/amazon/awssdk/bundle/${AWS_SDK_BUNDLE_VERSION}/bundle-${AWS_SDK_BUNDLE_VERSION}.jar \
      software/amazon/s3/analyticsaccelerator/analyticsaccelerator-s3/${ANALYTICS_ACCELERATOR_VERSION}/analyticsaccelerator-s3-${ANALYTICS_ACCELERATOR_VERSION}.jar \
      io/delta/delta-spark_2.13/${DELTA_VERSION}/delta-spark_2.13-${DELTA_VERSION}.jar \
      io/delta/delta-storage/${DELTA_VERSION}/delta-storage-${DELTA_VERSION}.jar \
    ; do wget -nv "${M}/${ruta}"; done; \
    ls -1 "${EXTRA_JARS_DIR}"

# Python del driver (spark-lab): JupyterLab, pandas/pyarrow para toPandas y las
# UDF vectorizadas, y confluent-kafka para los productores del Bloque 3.
# PySpark NO se instala con pip: se usa el de la distribución ($SPARK_HOME/python).
# delta-spark con --no-deps para que no arrastre otro PySpark.
# pandas < 3: Spark 4.1 está probado con pandas 2.x.
RUN pip install --no-cache-dir \
      "jupyterlab>=4.2" "pandas>=2.2,<3" "matplotlib" "pyarrow>=17" \
      "confluent-kafka==${CONFLUENT_KAFKA_VERSION}" \
 && pip install --no-cache-dir --no-deps "delta-spark==${DELTA_VERSION}"

# `python` y PySpark también en `docker compose exec`, que no pasa por el
# entrypoint: la imagen base solo trae `python3`, y PySpark (python/ y py4j de la
# distribución) se añade a sys.path con un .pth en site-packages.
RUN set -eux; \
    ln -sf /usr/bin/python3 /usr/bin/python; \
    SITE=$(python3 -c 'import site; print(site.getsitepackages()[0])'); \
    mkdir -p "$SITE"; \
    { echo "${SPARK_HOME}/python"; ls "${SPARK_HOME}"/python/lib/py4j-*-src.zip; } > "$SITE/pyspark-dist.pth"; \
    python -c 'import pyspark, py4j; print("PySpark", pyspark.__version__)'

# Plantilla de configuración y punto de entrada
COPY spark-defaults.conf.template render_conf.py iabd-entrypoint.sh /opt/iabd/
RUN chmod +x /opt/iabd/iabd-entrypoint.sh \
 && mkdir -p "${SPARK_HOME}/conf" /opt/spark/logs /opt/spark/work \
 && chown -R spark:spark "${SPARK_HOME}/conf" /opt/spark/logs /opt/spark/work

USER spark
ENTRYPOINT ["/opt/iabd/iabd-entrypoint.sh"]
CMD ["bash"]
