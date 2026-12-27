# Stack Docker del curso (IABD)

Un único proyecto Compose (`iabd-de`) dividido en ocho ficheros con `include`. Contiene todos los servicios de los apuntes de IABD (<https://aitor-medrano.github.io/iabd/>), de los tres bloques y del bloque final: fuentes (MySQL, MongoDB), MinIO (con la imagen de Silo, un fork de MinIO), el lago clásico (HDFS, YARN, Hive y Trino), nodo `lab` (DuckDB, dlt, dbt, PyIceberg), Airflow 3, Polaris (Iceberg), Spark 4.1, Kafka con Kafka Connect, NiFi 2 y el nodo `sdd` (OpenSpec, agentes de código y pytest) del bloque final.

## Estructura

```text
iabd-docker-stack/
├── docker-compose.yml        # name, include, red y la cabecera con recetas y memoria
├── .env                      # TODAS las versiones y credenciales
├── .gitattributes            # finales de línea LF también al clonar en Windows
├── .gitignore                # el trabajo propio (workspace, DAG, logs) no se versiona
├── .github/workflows/        # validar.yml: comprueba las recetas en cada push
├── medir-memoria.sh          # memoria en reposo de cada receta (medidas/)
├── compose/
│   ├── base.yml              # minio, mysql-retail, mongodb (+ init)
│   ├── lakehouse.yml         # Polaris + Postgres (+ db-init, bootstrap e init)
│   ├── ingenieria.yml        # lab + Airflow 3
│   ├── spark.yml             # spark-lab, spark-connect, spark-master, 2 workers
│   ├── kafka.yml             # kafka, kafka-1..3, kafka-ui, kafka-connect, schema-registry
│   ├── nifi.yml              # NiFi 2.x
│   ├── hadoop-hive.yml       # HDFS, YARN, Hive, Trino
│   └── sdd.yml               # nodo sdd del bloque final
├── duckdb/                   # imagen del nodo lab
├── airflow/                  # imagen de Airflow y DAG (dags/, plugins/, logs/)
├── spark/                    # imagen de Spark: Dockerfile, plantilla de spark-defaults.conf
├── polaris/init-catalog.sh   # crea el catálogo iabd
├── kafka/                    # configuración del worker de Connect y conectores (connectors/*.json)
├── kafka-connect/            # imagen de Kafka Connect: Debezium MySQL, Aiven JDBC y Aiven S3
├── nifi/                     # imagen de NiFi: driver de MySQL y NAR de Parquet
├── sdd/                      # imagen del nodo sdd: Node, OpenSpec, OpenCode, Claude Code, pytest y DuckDB
├── hadoop/ hive/ trino/      # configuración del lago clásico (Bloque 1)
├── sample-data/              # retail_db (SQL, CSV, Parquet) y catálogo de MongoDB
└── workspace/                # carpeta de trabajo compartida (lab, spark-lab, Airflow, sdd)
    ├── iceberg/lago.py       # conexiones a Polaris, MinIO y MySQL para los cuadernos
    ├── sdd/                  # proyectos del bloque final (no se versionan)
    └── smoke/                # pruebas de humo, una por receta
```

## Antes de arrancar

1. **Clona el repositorio**: `git clone https://github.com/aitor-medrano/iabd-docker-stack.git`. Para actualizarlo, `git pull`: tu trabajo en `workspace/`, tus DAG y los logs no están versionados, así que no habrá conflictos. Si lo descargas como ZIP en lugar de clonarlo, los finales de línea ya vienen en LF.
2. **Copia tu trabajo del Bloque 1** a `workspace/`: el proyecto de dbt (`workspace/dbt/iabd`), los scripts de dlt (`workspace/dlt/retail_el.py`) y `retail_el.duckdb`. El DAG `retail_elt` los necesita. Si tienes DAG o plugins propios, cópialos a `airflow/dags` y `airflow/plugins`.
3. **Comprueba el núcleo de la VM de Docker:** `docker run --rm alpine uname -r` tiene que dar 7.0.14 o superior. Con un núcleo entre 6.19 y 7.0.13, MongoDB 8.0.30+ se niega a arrancar.
4. Los volúmenes conservan los nombres del stack del Bloque 1 (`iabd-de_minio_data`, `iabd-de_mysql_retail_data`, `iabd-de_postgres_airflow_data`…): los datos de MinIO, `retail_db` y la historia de Airflow siguen ahí.

## Recetas

| Receta | Arranca | Sesiones de los apuntes |
|---|---|---|
| **Bloque 1. Ingeniería de datos** | | |
| `fuentes` | lab, mysql-retail, mongodb, minio | Formatos, SQL analítico, modelado dimensional, dlt y dbt |
| `lake` | Hadoop, Hive, Trino, minio, retail_db | Almacenamiento distribuido y motores de consulta |
| `hdfs3` | namenode y tres datanodes, sin YARN | Almacenamiento distribuido (actividades: caída de un nodo y bloque corrupto) |
| `elt` | lab, minio, Airflow, retail_db | Orquestación con Airflow |
| **Bloque 2. Procesamiento distribuido sobre el lakehouse** | | |
| `lab` + `polaris` | lab, mysql-retail, minio, Polaris | 1. Lakehouse con Iceberg |
| `orquestacion` | fuentes + Airflow + Polaris | 1. Lakehouse con Iceberg (actividad 2: publicar gold desde el DAG) |
| `fuentes` + `spark-lab` | fuentes + Spark local, sin Polaris | 2. Fundamentos de Spark (la misma consulta en DuckDB y en Spark) |
| `spark` | spark-lab, Polaris, minio, mysql, mongodb | 2 a 7 |
| `spark-cluster` | spark + master y 2 workers, sin mongodb | 2. Fundamentos de Spark (driver, executors y workers) |
| **Bloque 3. Datos en movimiento** | | |
| `kafka` | broker único + kafka-ui | 1. Kafka (I) |
| `kafka-cluster` | 3 brokers + kafka-ui | 2. Kafka (II) |
| `cdc` | kafka, kafka-connect, kafka-ui, mysql-retail, minio | 3. Kafka Connect y CDC |
| `nifi` | NiFi, kafka, kafka-ui, minio, mysql-retail | 4 y 5. NiFi |
| `streaming` | spark + kafka (1 broker), sin mongodb | 6 y 7. Structured Streaming |
| `integrador` | NiFi, kafka, kafka-connect, spark-lab, Polaris, minio, mysql-retail | 8. Proyecto integrador |
| `spark-airflow` | spark + spark-connect + Airflow, sin mongodb | 8. Proyecto integrador (tareas Spark del DAG, aparte de `integrador`) |
| **Bloque final. Desarrollo guiado por especificaciones** | | |
| `sdd` | sdd (OpenSpec, OpenCode, Claude Code, pytest, DuckDB con vss y fts) | 1 a 9: proyecto SDD con RAG y tareas de Lara (con `--profile mongodb` si la aplicación de captura necesita MongoDB) |

La sesión 8 del Bloque 2 (Databricks y Delta) no usa el stack.

Cada receta se arranca con `--profile`; para combinar varias, se repite el parámetro:

```bash
docker compose --profile fuentes up -d
docker compose --profile fuentes --profile spark-lab up -d
```

Para pararla, hay que indicar los mismos perfiles; si no, `docker compose down` no ve los servicios que están detrás de un perfil:

```bash
docker compose --profile fuentes --profile spark-lab down
```

No se pueden levantar a la vez: `spark-cluster` y `lake` (puerto 8080), y `kafka` y `kafka-cluster` (9094). Además, `lake` necesita libre el 3306 del equipo (`mysql-metastore`): si hay otro MySQL escuchando ahí, hay que pararlo antes.

## Servicios y puertos nuevos

| Servicio | Puerto del host | Notas |
|---|---|---|
| `minio` | 9000 · 9001 | API S3 · consola de Silo, con administración de usuarios y políticas. Usuarios: `minioadmin`/`minioadmin123` (administración), `lab`/`labminio123` y `polaris`/`polarisminio123` |
| `mongodb` | 27017 | `root`/`rootpass`; `iabd`/`iabd` de solo lectura sobre `retail_db` |
| `polaris` | 8181 · 8182 | API REST · salud |
| `spark-lab` | 8889 · 4040 | JupyterLab de Spark (el 8888 es del nodo `lab`) · Spark UI |
| `spark-connect` | 15002 · 4041 | Spark Connect · Spark UI del servidor |
| `spark-master` | 8080 · 7077 | Solo con `spark-cluster` |
| `kafka` | 9094 | `localhost:9094` desde el host; `kafka:9092` dentro de la red |
| `kafka-ui` | 8085 | En las páginas publicadas era el 8081, que aquí es el de la documentación de dbt del nodo `lab` |
| `kafka-connect` | 8083 | API REST de Kafka Connect |
| `schema-registry` | 8084 | Opcional: `http://localhost:8084/apis/ccompat/v7` |
| `nifi` | 8443 | `https://localhost:8443/nifi`, `nifi`/`nifinifinifi` (certificado autofirmado) |
| `sdd` | 8000 | Sin interfaz propia: se entra con `docker compose exec sdd bash`. El 8000 es para las aplicaciones del proyecto (FastAPI, Flask) |

Los puertos del Bloque 1 no cambian.

## Pruebas de humo

En este orden: la de Spark lee la tabla que crea la del lakehouse.

```bash
# 1. Fuentes desde el lab
docker compose --profile fuentes up -d
docker compose exec lab python /workspace/smoke/fuentes.py

# 1b. Usuarios de MinIO: lab sin administración y polaris limitado a warehouse
docker compose exec -e MINIO_POLARIS_USER=polaris -e MINIO_POLARIS_PASSWORD=polarisminio123 lab python /workspace/smoke/minio.py

# 2. PyIceberg y DuckDB sobre Polaris (crea smoke.clientes)
docker compose --profile lab --profile polaris up -d
docker compose exec lab python /workspace/smoke/lakehouse.py

# 3. Spark: S3A, JDBC paralelo, MongoDB e Iceberg
docker compose --profile spark up -d
docker compose exec spark-lab python /workspace/smoke/spark.py

# 4. Kafka + Structured Streaming hacia Iceberg
docker compose --profile streaming up -d
docker compose exec spark-lab python /workspace/smoke/streaming.py

# 5. Airflow -> Spark Connect
docker compose --profile spark-airflow up -d
docker compose exec airflow-scheduler /opt/airflow/elt/bin/python /workspace/smoke/spark_connect.py

# 6. NiFi: API REST, procesadores, driver de MySQL, conexiones y un mensaje publicado en Kafka
docker compose --profile nifi up -d
docker compose exec nifi bash /workspace/smoke/nifi.sh

# 7. CDC: un UPDATE en retail_db.orders llega a Kafka con Debezium (se lanza desde el host)
docker compose --profile cdc up -d
bash workspace/smoke/cdc.sh

# 8. Nodo sdd: OpenSpec (init, cambio, validate --strict, archive), pytest y DuckDB con vss y fts
docker compose --profile sdd up -d
docker compose exec sdd bash /workspace/smoke/sdd.sh

# Memoria en reposo de todas las recetas, una tras otra (Git Bash o WSL en Windows)
bash medir-memoria.sh
```

## Decisiones

- **`include` con `project_directory: .`**: las rutas (`./sample-data`, `./spark`…) y el `.env` se resuelven desde la raíz, como en el stack anterior. La red `bigdata` se declara igual en cada fichero (Compose lo admite), así que cada uno se puede validar por separado.
- **Perfiles**: Compose no activa las dependencias a través de `depends_on`, así que cada servicio lista su perfil de componente y todas las recetas en las que participa. Desaparece `all`. MongoDB no entra en `streaming`, `spark-airflow` ni `spark-cluster`, para ahorrar memoria.
- **Versiones en un solo sitio**: todo está en el `.env` y llega a las imágenes como *build args*. Las etiquetas de las imágenes propias llevan las versiones (`iabd-de-airflow:3.4.0-duckdb1.5.6-spark4.1.1`, `iabd-de-spark:4.1.1-iceberg1.11.0`): si cambias una versión, Compose vuelve a construir la imagen.
- **MinIO con la imagen de Silo**: el repositorio *open source* de MinIO se archivó en abril de 2026 y sus imágenes oficiales ya no se pueden descargar de Docker Hub. El servicio `minio` usa `pgsty/silo`, el fork comunitario de pgsty, y `minio-init` usa `pgsty/mc`. Las versiones están en el `.env` (`MINIO_IMAGE` y `MC_IMAGE`).
  - Silo tiene licencia AGPL-3.0 y publica imágenes para amd64 y arm64. Hasta agosto de 2026 se publicaba como `pgsty/minio`, que queda congelada.
  - Acepta el mismo `server /data --console-address :9001` y las variables `MINIO_*`, y mantiene el formato en disco de MinIO, así que se puede usar con los volúmenes `minio_data` que ya existen.
  - Su consola vuelve a tener la administración que MinIO quitó en 2025: usuarios, políticas y claves de acceso.
  - Por eso conservan el nombre MinIO el servicio, el contenedor, el volumen, las variables, las credenciales (`minioadmin`) y el cliente `mc`. En la imagen de Silo el cliente se llama `mcli`, y `mc` es un enlace a él: lo usan el *healthcheck* y `docker compose exec minio mc ...`.
  - El nodo `lab` sigue descargando `mc` de las *releases* de `minio/mc` (`duckdb/Dockerfile`).
  - `minio-init` tiene `mem_limit: 256m`: con 128m, el `mc` del fork se quedaba sin memoria en el primer arranque (Killed, exit 137).
- **Usuarios de MinIO**: `minio-init` crea, además de los buckets, dos usuarios con `mc admin`. También se pueden ver y gestionar desde la consola, entrando como `minioadmin`:
  - `lab` (política predefinida `readwrite`): todos los buckets, sin administración. Lo usan el nodo `lab` (también el alias `local` de `mc`) y Airflow.
  - `polaris` (política propia `polaris-warehouse`): solo el bucket `warehouse`. Lo usa el servidor Polaris.
  - `minioadmin` queda para administrar, y de momento también para Spark, Kafka Connect, NiFi, Hive y Trino.
  - Desde el `lab`, `mc admin` falla con *Access Denied*. Para administrar desde allí: `mc alias set admin http://minio:9000 minioadmin minioadmin123`.
  - Es idempotente: `mc admin user add` actualiza la contraseña si el usuario existe, `mc admin policy create` sustituye la política, y la asignación solo se hace si `mc admin user info` no la muestra ya (`policy attach` falla si ya está asignada). Sin `grep`, porque la imagen de `mc` (ubi-micro) no lo trae.
  - Comprobado en Docker real con Silo: `minio-init` crea los buckets, la política y los usuarios, y la consola muestra `lab` y `polaris` con sus políticas.
- **Polaris**: desde la 1.9.0, el *bootstrap* ya no crea su esquema en Postgres (`polaris_schema`); sin él falla con `no schema has been selected to create in`. Lo crea antes `polaris-db-init` (`CREATE SCHEMA IF NOT EXISTS`), un contenedor de un solo uso y no un script de `docker-entrypoint-initdb.d`, para que también funcione con un volumen `postgres_polaris_data` ya creado. Comprobado con Postgres 16 y el `schema.sql` de Polaris 1.9.0: el error se reproduce sin el esquema y desaparece con él.
- **Purga de tablas**: Polaris prohíbe por defecto `DROP TABLE ... PURGE` (`purge_table` en PyIceberg) con un 403 `Unable to purge entity`. El servicio `polaris` activa `polaris.features."DROP_WITH_PURGE_ENABLED": "true"` para todo el servidor, con el mismo formato que los docker-compose del repositorio de Polaris 1.9.0. Se hace en el servidor y no en las propiedades del catálogo para que también valga con un catálogo `iabd` ya creado (`init-catalog.sh` no lo modifica si existe). Hay que recrear el contenedor: `docker compose --profile lab --profile polaris up -d polaris`.
- **PyIceberg y el *credential vending***: PyIceberg 0.12 envía por defecto la cabecera `X-Iceberg-Access-Delegation: vended-credentials`, y Polaris rechaza crear o cargar una tabla (`Credential vending was requested ... but no credentials are available`) porque con `stsUnavailable` no puede emitirlas. `smoke/lakehouse.py` y `iceberg/lago.py` fijan `"header.X-Iceberg-Access-Delegation": "none"` y usan las claves `s3.*` de MinIO, igual que DuckDB con `ACCESS_DELEGATION_MODE 'none'`. No se usa `SKIP_CREDENTIAL_SUBSCOPING_INDIRECTION`: Polaris lo documenta como opción solo para pruebas y entrega al cliente las credenciales del servidor. Comprobado en Docker real: con la propiedad, `smoke/lakehouse.py` crea y escribe la tabla. Spark (cliente Java de Iceberg) no envía la cabecera si no se configura, y Trino tiene `vended-credentials-enabled=false`.
- **Spark**:
  - Una sola imagen para `spark-lab`, `spark-connect` y el clúster, basada en `apache/spark:4.1.1-scala2.13-java21-python3-ubuntu`.
  - Los JAR se descargan de Maven Central al construir la imagen: Iceberg 1.11.0 (runtime 4.1), Kafka (`spark-sql-kafka-0-10` 4.1.1 con `kafka-clients` 3.9.1, `commons-pool2` 2.12.1 y `spark-token-provider`), MySQL 8.4.0, MongoDB 11.1.0 (con el driver 5.1.4), S3A (`hadoop-aws` 3.4.2, AWS SDK 2.29.52, `analyticsaccelerator-s3` 1.2.1) y Delta 4.1.0. Las versiones de las dependencias salen de los POM de cada conector.
  - El SDK de AWS pesa unos 600 MB: la imagen de Spark será grande.
  - `spark-defaults.conf` se genera al arrancar desde `spark/spark-defaults.conf.template` con las variables del `.env`, así que las credenciales no se repiten. Los JAR van en `spark.jars` con rutas absolutas.
  - `docker compose exec` no pasa por el *entrypoint*, así que la imagen deja `python` (enlace a `python3`, lo único que trae la base) y PySpark importable sin él: un `.pth` en `site-packages` con `$SPARK_HOME/python` y el `py4j` de la distribución. La construcción falla si `import pyspark` no funciona.
  - `spark-lab` arranca sin Polaris: Spark carga el catálogo `lago` al usarlo por primera vez.
  - Delta: los JAR están, pero la extensión no se activa por defecto (el formato del curso es Iceberg). La plantilla indica cómo activarla en la sesión.
- **Airflow → Spark: Spark Connect**. Un servidor `spark-connect` (perfil `spark-airflow`) y, en el entorno ELT de Airflow, el cliente `pyspark-client` 4.1.1 (1,6 MB, sin Java), con `SPARK_REMOTE=sc://spark-connect:15002`. Las tareas lanzan `$ELT_BIN/python script.py`, como dlt y dbt. Se descarta `SparkSubmitOperator`, que obliga a meter Java y Spark en la imagen de Airflow y ejecuta el driver dentro del scheduler. `pandas` queda por debajo de 3 en ese entorno porque Spark 4.1 está probado con pandas 2.
- **Kafka**:
  - `apache/kafka:4.3.2` y heap de 512 MB.
  - *Listeners* como en la página publicada: `kafka:9092` dentro de la red, `localhost:9094` (9095 y 9096 en el clúster) desde el host.
  - `kafka-ui` publica el 8085 (en las páginas de Kafka publicadas, el 8081) para poder ir con el nodo `lab`, que usa el 8081 para la documentación de dbt. Hay que cambiar `localhost:8081` por `localhost:8085` en esas páginas.
  - `kafka-ui` se fija a la v0.7.2, la última de provectuslabs; el proyecto ya no se mantiene y su continuación es kafbat/kafka-ui.
  - Los conectores de ejemplo publicados apuntan ahora a `mysql-retail` (antes, `mysql-datos`) y leen las credenciales del entorno.
- **Kafka Connect y CDC** (receta `cdc`, obligatoria para la sesión 3 del Bloque 3):
  - Imagen propia (`kafka-connect/Dockerfile`) sobre `apache/kafka:4.3.2`, con tres conectores en `/opt/kafka/plugins-iabd`:
    - Debezium MySQL 3.7.1.Final, la última estable: admite Kafka Connect 3.1 o posterior y MySQL 8.0.
    - Aiven JDBC 6.13.0, que trae el driver de MySQL 8.4.0.
    - Aiven S3 sink 3.4.4 (proyecto `cloud-storage-connectors`).
  - `./kafka/connect-plugins` sigue en `plugin.path` para conectores propios.
  - Conectores listos en `kafka/connectors/`:
    - `debezium-retail` (`orders` y `order_items` → topics `retail.retail_db.*`).
    - `aiven-jdbc-orders`, el mismo origen con JDBC en modo `incrementing`: para comparar, porque no ve los `UPDATE`.
    - Los dos de ejemplo de los apuntes (categorías → topic → MinIO).
  - Las credenciales no están en los JSON: se escriben `${env:DEBEZIUM_PASSWORD}` y Connect las lee del entorno (`EnvVarConfigProvider`, activado por defecto en Kafka 4.3).
  - `mysql-retail`: el *binlog* ya venía activado en formato `ROW` en MySQL 8.0. Ahora queda explícito con `--server-id=1`, `--log-bin`, `--binlog-row-image=FULL` y una caducidad de 3 días. `binlog_format` no se pasa porque `ROW` es el valor por defecto y la variable está obsoleta desde la 8.0.34.
  - `mysql-retail` arranca con `--performance-schema=OFF` y `--innodb-buffer-pool-size=128M`: medido en Docker Desktop, con `performance_schema` activo usaba 672 MB de sus 768 MB; sin él, 229 MB. Debezium no lo necesita.
  - `retail-init` crea el usuario `debezium` con `SELECT, RELOAD, SHOW DATABASES, REPLICATION SLAVE, REPLICATION CLIENT`. dlt, DuckDB, Trino y Spark no se ven afectados: solo leen.
  - Schema Registry opcional: Apicurio Registry 3.3.5 (Apache 2.0), con la API compatible con Confluent en `/apis/ccompat/v7`. Perfil `schema-registry`, que se suma a `cdc`. Guarda los esquemas en memoria, así que se pierden al recrear el contenedor.
- **NiFi**:
  - `apache/nifi:2.12.0`, la última 2.x, con usuario único `nifi`/`nifinifinifi` (los de los apuntes publicados) por HTTPS en el 8443.
  - Heap de 1 GB en lugar de los 2 GB de los apuntes; `mem_limit` de 2 GB.
  - Imagen propia mínima (`nifi/Dockerfile`) que añade:
    - El driver de MySQL en `/opt/nifi/drivers/mysql-connector-j.jar`.
    - Los NAR de Parquet. NiFi 2 los sacó de la distribución por defecto, y el caso 7 (AEMET) de los apuntes usa `ParquetReader` y `ParquetRecordSetWriter`.
  - Kafka, S3, MongoDB, bases de datos, registros e Iceberg ya vienen en la imagen. He comprobado en el código de la 2.12.0 que existen los 11 procesadores y los 7 servicios que mira `smoke/nifi.sh`.
  - Flujos, configuración y repositorios en volúmenes, más `NIFI_SENSITIVE_PROPS_KEY` fija, para que el lienzo y las contraseñas de los flujos sobrevivan a un `down`.
  - Ve `/sample-data` (solo lectura) y `/workspace` (escribe en `workspace/nifi`).
  - **Ojo con los flujos publicados** (`Kafka-Caso4.json`, `Caso7-AEMET.json`): son de NiFi 1.19.1 y usan `PublishKafka_2_6`, `ConsumeKafka_2_6` y sus versiones `Record`, que en NiFi 2 ya no existen. Al importarlos, esos procesadores aparecerán como no disponibles: hay que cambiarlos por `PublishKafka`/`ConsumeKafka` con el servicio `Kafka3ConnectionService`. NiFi 2 tampoco admite plantillas XML. Encaja con "Adaptar las páginas de NiFi" de las sesiones 4 y 5 del Bloque 3.
- **Hadoop, Hive y Trino**:
  - Funcionan igual que en el Bloque 1, salvo los cambios de memoria y de salud:
    - Heap: `HADOOP_HEAPSIZE_MAX` en Hadoop, `-Xmx` en `SERVICE_OPTS` en Hive (sustituye al `-Xmx1G` fijo de la imagen) y `trino/etc/jvm.config` en Trino.
    - Todos los servicios de larga duración tienen *healthcheck*.
    - Un datanode se da por muerto a los 50 s sin latidos, y no a los 10 min 30 s (`dfs.namenode.heartbeat.recheck-interval` en `hdfs-site.xml`). Si ya tenías HDFS en marcha, reinicia el namenode para que lea el cambio: `docker compose restart namenode`.
  - El perfil `hdfs3` añade `datanode2` y `datanode3`, para ver cómo HDFS sobrevive a la caída de un nodo y repara un bloque corrupto. No forma parte de `lake` porque la replicación sigue siendo 1: un fichero subido con los tres nodos en marcha puede quedar repartido y perder bloques al volver a uno. Los nodos adicionales no publican puertos ni tienen volumen, así que sus bloques se borran con el contenedor. Para quitarlos: `docker compose rm -sf datanode2 datanode3`.
  - El catálogo `iceberg` de Trino contra Polaris es opcional y está en `trino/catalog-opcional/`. Si estuviera en `catalog/`, Trino no arrancaría con `lake` cuando Polaris no está levantado.
- **MongoDB**: el catálogo de `sample-data/mongo/` se ha regenerado a partir de los CSV de tu `retail_db` y es idéntico byte a byte al entregado antes.
- **Nodo sdd** (bloque final):
  - El agente de código ejecuta comandos, así que trabaja dentro del contenedor y no en el equipo del alumnado. Corre como el usuario `iabd` (uid 1000), sin privilegios: Claude Code rechaza `--dangerously-skip-permissions` como root, y así el agente no puede tocar el sistema del contenedor.
  - Solo ve `./workspace` (los proyectos van en `workspace/sdd`, que no se versiona) y su carpeta personal, que es el volumen `sdd_home`. Ahí quedan las credenciales de los agentes, que sobreviven a un `down`. No se monta ninguna clave del equipo (`~/.ssh`, `~/.aws`).
  - Imagen propia (`sdd/Dockerfile`) sobre `python:3.12-slim`, con el binario de Node 22 copiado de la imagen oficial (OpenSpec 2.x necesita Node 22.20 o superior; la construcción falla si no se cumple). OpenSpec, OpenCode y Claude Code se instalan con npm en la versión del `.env`. OpenCode es la versión 2, que se publica como `@opencode/cli` (el paquete `opencode-ai` es la rama 1.x). Claude Code se puede omitir con `INSTALAR_CLAUDE_CODE=false`.
  - La versión de Claude Code está en `CLAUDE_CLI_VERSION` y no en `CLAUDE_CODE_VERSION`: Claude Code exporta esa variable en su terminal, y Compose daría prioridad a su valor sobre el del `.env`.
  - Agente por defecto: OpenCode, porque es abierto y admite muchos proveedores, incluidos modelos gratuitos y locales. Con Ollama en el equipo del alumnado, el contenedor lo alcanza en `http://host.docker.internal:11434` (`extra_hosts` con `host-gateway`, para que funcione también en Linux). OpenCode 2 lo busca por defecto en `127.0.0.1`, así que hay que darle esa dirección en `providers.ollama.settings.baseURL` de `~/.config/opencode/opencode.json`, como explica la página del stack en los apuntes.
  - OpenCode 2 funciona como un servicio en segundo plano al que se conectan la terminal y los demás clientes. Dentro del contenedor arranca solo la primera vez que se usa `opencode`, sin systemd, y guarda su estado en `~/.config`, `~/.local` y `~/.cache` (el volumen `sdd_home`). Lee las *skills* de `.agents/skills/` del proyecto, que es donde las deja `openspec init --scope project`.
  - DuckDB con la versión del nodo `lab` y las extensiones `vss` (HNSW, para el RAG) y `fts` (BM25, para el buscador sin RAG) instaladas en la imagen, en `/opt/duckdb`. `~/.duckdb` es un enlace a esa carpeta, para que estén fuera del volumen `sdd_home`: el volumen solo se copia de la imagen la primera vez, y si guardara las extensiones, al subir la versión de DuckDB seguiría con las antiguas.
  - Python: pytest y pytest-cov (cobertura de ramas como control en la CI), BeautifulSoup y markdownify para la ingesta del HTML de los apuntes, y Flask, FastAPI, httpx, pymongo y mongomock para las tareas de Lara (tests sin MongoDB real).
  - Sin modelo de *embeddings* en la imagen: se añadirá cuando se decida el de la sesión de RAG del Bloque 3, para que el nodo `lab` y el `sdd` usen el mismo.
  - Sin telemetría: `OPENSPEC_TELEMETRY=0` y `DO_NOT_TRACK=1`.

## Comprobado fuera de Docker

- `docker compose config` resuelve todas las recetas y los perfiles de componente.
- Las versiones de imágenes y JAR existen (Docker Hub y Maven Central).
- `init-catalog.sh` se ha ejecutado dos veces contra una API que imita la de Polaris, y las dos terminan bien.
- Con PySpark 4.1.1 y Java 21:
  - La plantilla genera bien `spark-defaults.conf`.
  - La sesión arranca con el catálogo `lago` configurado y sin Polaris; solo fallan las operaciones sobre `lago.*`.
  - El servidor de Spark Connect arranca con esa configuración.
  - `pyspark-client` 4.1.1 se conecta y calcula (paso 1 de `smoke/spark_connect.py`).
  - La agregación por ventanas con *watermark* de `smoke/streaming.py` funciona con una fuente de ficheros.
- Las dependencias del entorno ELT de Airflow con `pyspark-client` resuelven juntas con uv (Python 3.12, amd64 y arm64).
- `smoke/nifi.sh` se ha ejecutado completo contra una API HTTPS que imita la de NiFi: todos los JSON que envía son válidos y el orden de las llamadas (crear, habilitar, arrancar, comprobar la cola, parar, vaciar, deshabilitar y borrar) es correcto.
- `smoke/cdc.sh` se ha ejecutado con un `docker` simulado: las comillas de los `mysql -e` y de las llamadas a la API de Connect funcionan.
- Los conectores de Aiven se han descargado de GitHub con las URL del Dockerfile y se ha revisado su contenido. El de JDBC trae `mysql-connector-j-8.4.0.jar`, y las clases coinciden con los JSON. El paquete de Debezium 3.7.1.Final existe en Maven Central.
- Kafka 4.3.2 trae `EnvVarConfigProvider` y lo deja activado por defecto (comprobado en el código y en la documentación de propiedades del sistema).
- Nodo sdd, fuera de Docker con Node 22.23.5 y Python 3.13:
  - `npm install -g` de OpenSpec 2.3.0, OpenCode 2.4.5 (`@opencode/cli`) y Claude Code 2.1.337, y sus `--version`.
  - `smoke/sdd.sh` completo hasta DuckDB: versiones, el ciclo `init` → `new change` → `validate --strict` → pytest → `archive` de OpenSpec, y OpenCode 2.4.5 detectando las siete *skills* de OpenSpec en `.agents/skills/` (con `opencode api GET /api/skill`).
  - El servicio en segundo plano de OpenCode 2.4.5 arranca solo en Linux sin systemd, y `opencode service stop` lo detiene.
  - Las dependencias de Python de `sdd/requirements.txt` con DuckDB 1.5.6 se instalan juntas.
  - `openspec init --tools opencode --scope project --language es` deja las *skills* en `.agents/skills/` del proyecto; sin `--scope project`, en la carpeta personal.
  - `docker compose config` resuelve `sdd` y `sdd` + `mongodb`.
- NiFi 2.12.0, en su código fuente: nombres de las variables de la imagen (`SINGLE_USER_CREDENTIALS_*`, `NIFI_WEB_PROXY_HOST`, `NIFI_JVM_HEAP_*`, `NIFI_SENSITIVE_PROPS_KEY`), clases de los procesadores y servicios, y los endpoints de la API que usa la prueba de humo. Los NAR de Parquet 2.12.0 existen en Maven Central.

## Comprobado en Docker real

Del 26 nov, con Windows y Docker Desktop, salvo que se indique otra fecha.

- `smoke/lakehouse.py` con `lab` + `polaris`, tras los arreglos de `polaris-db-init`, `X-Iceberg-Access-Delegation: none` y `DROP_WITH_PURGE_ENABLED`.
- `smoke/spark.py` con `spark`: S3A, JDBC paralelo (68 883 pedidos en 4 particiones), MongoDB (1 345 documentos) e Iceberg en Polaris. Después se añadieron al catálogo `lago` `rest.auth.type`, `oauth2-server-uri` y `rest-metrics-reporting-enabled=false` para quitar avisos, y un `coalesce(1)` en la escritura S3A de la prueba: falta repetirla con la imagen reconstruida.
- 10 dic, Silo (`pgsty/silo:RELEASE.2026-12-07T07-00-00Z`) en lugar de MinIO: arranca sobre un volumen `minio_data` que ya tenía datos, `minio-init` termina bien, `mc admin info local` funciona, `smoke/spark.py` pasa S3A, JDBC y MongoDB, y Spark lee las tablas de `lago`.
- 27 dic, `hdfs3` (en Linux): los dos nodos se suman a un HDFS ya en marcha, un fichero con replicación 2 se copia al clúster, sobrevive a la parada de `datanode2` (MD5 idéntico) y recupera sus réplicas; al retirar los nodos, lo que había en el `datanode` original sigue completo. `hdfs-init` termina bien, también con datos previos.

## Pendiente de verificar en Docker real

### Bloque 1

- Reconstruir las imágenes de `lab` y Airflow con DuckDB 1.5.6, dlt 1.32.0, dbt-core 1.12.7 y dbt-duckdb 1.11.1 (`docker compose --profile elt build`), y ejecutar el DAG `retail_elt` completo. Las dependencias resuelven juntas con uv (Python 3.12, amd64 y arm64), pero no se han ejecutado.
- `smoke/fuentes.py`, y dlt leyendo de MongoDB desde el `lab`.
- Usuarios de MinIO (con Silo): que `minio-init` termina bien dos veces seguidas con volúmenes nuevos, `smoke/minio.py` con el usuario de Polaris, y repetir `smoke/lakehouse.py` (Polaris con su usuario) y el DAG `retail_elt` (Airflow con el usuario `lab`).
- `lake`:
  - Que `hdfs-init` termina bien con la espera del modo seguro (`hdfs dfsadmin -safemode wait`).
  - Que `HADOOP_HEAPSIZE_MAX` y los `-Xmx` de Hive se aplican: `docker compose exec namenode ps aux | grep Xmx`.
  - Que Trino arranca con el `jvm.config` montado.
- Medir `lake` y `elt` con `bash medir-memoria.sh lake elt` y completar sus filas de la tabla de memoria de `docker-compose.yml`.

### Bloque 2

- Relanzar `docker compose run --rm polaris-bootstrap` y `polaris-init` para comprobar que se pueden repetir.
- Repetir `smoke/spark.py` con la imagen reconstruida (nuevas propiedades del catálogo `lago` y `coalesce(1)`).
- `fuentes` + `spark-lab`: Spark arranca sin Polaris.
- `spark-cluster`: la demo con `.master("spark://spark-master:7077")` desde `spark-lab`.
- En Apple Silicon, comprobar que la imagen de Spark corre como arm64.

### Bloque 3

- `cdc`:
  - Ejecutar `smoke/cdc.sh` (con Git Bash o WSL en Windows).
  - Comprobar que el *binlog* está activo: `docker compose exec mysql-retail mysql -uroot -prootpass -e "SHOW VARIABLES LIKE 'log_bin%'"`.
  - Registrar `aiven-jdbc-orders` y ver que no recoge el `UPDATE`.
  - Opcional: `docker compose --profile cdc --profile schema-registry up -d` y un productor Avro de `confluent-kafka` contra `http://schema-registry:8080/apis/ccompat/v7`. No he comprobado la compatibilidad de Apicurio 3.3.5 con el `SchemaRegistryClient` de `confluent-kafka` 2.16.
- `nifi`:
  - Ejecutar `smoke/nifi.sh`.
  - Entrar en `https://localhost:8443/nifi`. Si el navegador da "Invalid host header", el problema está en `NIFI_WEB_PROXY_HOST`.
  - Comprobar que un `down` + `up` conserva el lienzo.
  - Importar los flujos publicados y anotar qué procesadores hay que sustituir.
- `streaming`: `smoke/streaming.py`.
- `spark-airflow`: `smoke/spark_connect.py` desde el scheduler de Airflow.
- `integrador`: medir la memoria con trabajo real (límite 9,5 GB, estimado ~6,5 GB; en reposo, 2,8 GB). Si se pasa, lo primero es bajar el heap de NiFi a 768m o `SPARK_DRIVER_MEMORY` de `spark-lab` a 1g.

### Bloque final

- Construir la imagen del nodo `sdd` (`docker compose --profile sdd build`) en amd64 y en Apple Silicon (arm64): que existe la etiqueta `node:22.23.5-bookworm-slim` y que `@opencode/cli` instala su binario en las dos arquitecturas (publica los paquetes `@opencode/cli-linux-x64` y `@opencode/cli-linux-arm64`).
- Ejecutar `smoke/sdd.sh`, sobre todo el paso 4: la instalación de `vss` y `fts` en la imagen no se ha podido probar sin acceso a `extensions.duckdb.org`.
- Que el volumen `sdd_home` conserva las credenciales de OpenCode y Claude Code tras un `down` y un `up`.
- Con un proveedor de modelos conectado en OpenCode 2.4.5: que las *skills* de OpenSpec se pueden invocar desde la terminal (`/openspec-propose`) o pidiéndoselo al agente por su nombre. La API las lista, pero no aparecen en la lista de comandos.
- Que OpenCode 2.4.5 se conecta al Ollama del equipo con `providers.ollama.settings.baseURL` apuntando a `http://host.docker.internal:11434/v1` (la configuración se acepta, pero no se ha probado con un Ollama real).
- Con una carpeta del proyecto en Windows (fuera de WSL2): permisos y velocidad de `workspace/sdd` con el usuario `iabd`.
- Medir `sdd` con `bash medir-memoria.sh sdd` y completar su fila de la tabla de memoria de `docker-compose.yml`.
