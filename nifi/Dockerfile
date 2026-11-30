# Imagen de NiFi del curso: la oficial más
#   - el driver JDBC de MySQL, que NiFi no distribuye. En el servicio
#     DBCPConnectionPool: Database Driver Location(s) =
#     /opt/nifi/drivers/mysql-connector-j.jar
#   - los NAR de Parquet (ParquetReader y ParquetRecordSetWriter), que en NiFi 2
#     salieron de la distribución por defecto y que usa el caso 7 (AEMET) de los
#     apuntes. nifi-parquet-nar necesita su NAR padre, nifi-hadoop-libraries-nar
#     (unos 60 MB).
# NiFi 2.x ya trae Kafka, S3 (AWS), MongoDB, bases de datos (DBCP), registros e
# Iceberg. Los NAR van a lib/ (no a nar_extensions, que es un volumen).
ARG NIFI_VERSION=2.12.0
FROM apache/nifi:${NIFI_VERSION}

ARG NIFI_VERSION
ARG MYSQL_CONNECTOR_VERSION=8.4.0

USER root
ADD https://repo1.maven.org/maven2/com/mysql/mysql-connector-j/${MYSQL_CONNECTOR_VERSION}/mysql-connector-j-${MYSQL_CONNECTOR_VERSION}.jar \
    /opt/nifi/drivers/mysql-connector-j.jar
ADD https://repo1.maven.org/maven2/org/apache/nifi/nifi-hadoop-libraries-nar/${NIFI_VERSION}/nifi-hadoop-libraries-nar-${NIFI_VERSION}.nar \
    /opt/nifi/nifi-current/lib/
ADD https://repo1.maven.org/maven2/org/apache/nifi/nifi-parquet-nar/${NIFI_VERSION}/nifi-parquet-nar-${NIFI_VERSION}.nar \
    /opt/nifi/nifi-current/lib/
RUN chown -R nifi:nifi /opt/nifi/drivers \
 && chown nifi:nifi /opt/nifi/nifi-current/lib/nifi-hadoop-libraries-nar-${NIFI_VERSION}.nar \
                    /opt/nifi/nifi-current/lib/nifi-parquet-nar-${NIFI_VERSION}.nar \
 && chmod 644 /opt/nifi/drivers/mysql-connector-j.jar /opt/nifi/nifi-current/lib/*.nar
USER nifi
