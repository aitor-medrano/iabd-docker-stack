# Plugins de Kafka Connect

Esta carpeta se monta en `kafka-connect` como `/opt/kafka/plugins` (`plugin.path`).
Para las sesiones de Kafka Connect (Bloque 3), descomprime aquí los conectores de Aiven:

- JDBC (`io.aiven.connect.jdbc.JdbcSourceConnector`), versión 6.10.0, más el driver `mysql-connector-j`.
- S3 sink (`io.aiven.kafka.connect.s3.AivenKafkaConnectS3SinkConnector`), para escribir en MinIO.

Kafka Connect no forma parte del curso: va en su propio perfil (`kafka-connect`) y no arranca con ninguna receta.
