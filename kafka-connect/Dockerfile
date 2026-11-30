# Imagen de Kafka Connect del curso: la oficial de Kafka (misma versión que el
# broker) con tres conectores instalados en /opt/kafka/plugins-iabd:
#   - Debezium para MySQL (CDC a partir del binlog)        Maven Central
#   - Aiven JDBC (origen y destino JDBC; trae el driver de MySQL 8.4.0)   GitHub
#   - Aiven S3 sink (escribe topics en MinIO)               GitHub
# Versiones comprobadas en noviembre de 2026; llegan como build args del .env.
ARG KAFKA_IMAGE=apache/kafka:4.3.2
FROM ${KAFKA_IMAGE}

ARG DEBEZIUM_VERSION=3.7.1.Final
ARG AIVEN_JDBC_VERSION=6.13.0
ARG AIVEN_S3_VERSION=3.4.4

USER root
# La imagen base (Alpine) no trae curl ni jq: los usan el healthcheck y las
# pruebas de humo para hablar con la API REST de Connect.
RUN apk add --no-cache curl jq tar

RUN set -eux; \
    P=/opt/kafka/plugins-iabd; mkdir -p "$P"; cd /tmp; \
    curl -fsSL -o debezium.tgz \
      "https://repo1.maven.org/maven2/io/debezium/debezium-connector-mysql/${DEBEZIUM_VERSION}/debezium-connector-mysql-${DEBEZIUM_VERSION}-plugin.tar.gz"; \
    tar xzf debezium.tgz -C "$P"; \
    curl -fsSL -o jdbc.tar \
      "https://github.com/aiven/jdbc-connector-for-apache-kafka/releases/download/v${AIVEN_JDBC_VERSION}/jdbc-connector-for-apache-kafka-${AIVEN_JDBC_VERSION}.tar"; \
    tar xf jdbc.tar -C "$P"; \
    curl -fsSL -o s3.tar \
      "https://github.com/Aiven-Open/cloud-storage-connectors-for-apache-kafka/releases/download/v${AIVEN_S3_VERSION}/s3-sink-connector-for-apache-kafka-${AIVEN_S3_VERSION}.tar"; \
    tar xf s3.tar -C "$P"; \
    rm -f debezium.tgz jdbc.tar s3.tar; \
    chown -R appuser:appuser "$P"; \
    ls -1 "$P"

USER appuser
