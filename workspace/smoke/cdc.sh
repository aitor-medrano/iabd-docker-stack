#!/usr/bin/env bash
# Prueba de humo de la receta `cdc`: un UPDATE en retail_db.orders llega a Kafka
# a través de Debezium. Se lanza DESDE EL HOST, en la carpeta del stack (en
# Windows, desde Git Bash o WSL), porque usa varios contenedores:
#
#   docker compose --profile cdc up -d
#   bash workspace/smoke/cdc.sh
#
# Pasos:
#   1. Kafka Connect tiene instalados Debezium MySQL, Aiven JDBC y Aiven S3.
#   2. Registra (o actualiza) el conector debezium-retail y espera a que su
#      tarea esté RUNNING. Hace la instantánea inicial de orders y order_items.
#   3. Cambia el estado del pedido 1 a SMOKE_CDC con un UPDATE.
#   4. Busca ese cambio en el topic retail.retail_db.orders.
#   5. Deja el pedido 1 como estaba (ese segundo cambio también llega al topic).
# Termina con código 0 si el cambio llega al topic.
set -uo pipefail
# En Git Bash (Windows), que no convierta las rutas /opt/... de los comandos
# que se ejecutan dentro de los contenedores en rutas de Windows.
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/../.." || exit 1
DC="docker compose"
FALLOS=0
ok()    { echo "[OK]    $*"; }
fallo() { echo "[FALLO] $*"; FALLOS=$((FALLOS + 1)); }
connect() { $DC exec -T kafka-connect sh -c "$1"; }
mysql_root() { $DC exec -T mysql-retail sh -c "mysql -N -uroot -p\"\$MYSQL_ROOT_PASSWORD\" retail_db -e \"$1\" 2>/dev/null"; }

# --- 1. Plugins -----------------------------------------------------------------
PLUGINS=$(connect 'curl -s localhost:8083/connector-plugins | jq -r ".[].class"')
for c in io.debezium.connector.mysql.MySqlConnector \
         io.aiven.connect.jdbc.JdbcSourceConnector \
         io.aiven.kafka.connect.s3.AivenKafkaConnectS3SinkConnector; do
  echo "$PLUGINS" | grep -qx "$c" && ok "plugin ${c##*.}" || fallo "falta el plugin $c"
done

# --- 2. Registrar Debezium --------------------------------------------------------
connect 'jq .config /opt/kafka/connectors/debezium-retail.json | curl -s -o /dev/null -w "%{http_code}" -X PUT -H "Content-Type: application/json" --data @- localhost:8083/connectors/debezium-retail/config' \
  | grep -qE '^20[01]$' && ok "conector debezium-retail registrado" || fallo "no se pudo registrar debezium-retail"
ESTADO=""
for _ in $(seq 1 60); do
  ESTADO=$(connect 'curl -s localhost:8083/connectors/debezium-retail/status | jq -r ".tasks[0].state // empty"')
  [ "$ESTADO" = "RUNNING" ] && break; sleep 2
done
[ "$ESTADO" = "RUNNING" ] && ok "tarea de debezium-retail en RUNNING" \
  || { fallo "la tarea de debezium-retail está en '${ESTADO}'"; connect 'curl -s localhost:8083/connectors/debezium-retail/status' | head -c 1500; echo; }

# --- 3. UPDATE ------------------------------------------------------------------------
ORIGINAL=$(mysql_root "SELECT order_status FROM orders WHERE order_id = 1" | tr -d '\r')
mysql_root "UPDATE orders SET order_status = 'SMOKE_CDC' WHERE order_id = 1" \
  && ok "UPDATE del pedido 1 (${ORIGINAL} -> SMOKE_CDC)"

# --- 4. El cambio en el topic ------------------------------------------------------------
# Lee el topic desde el principio (la instantánea de orders son ~69 000 mensajes).
if $DC exec -T kafka /opt/kafka/bin/kafka-console-consumer.sh \
     --bootstrap-server kafka:9092 --topic retail.retail_db.orders \
     --from-beginning --timeout-ms 90000 2>/dev/null | grep -m 1 -q SMOKE_CDC; then
  ok "el UPDATE ha llegado al topic retail.retail_db.orders"
else
  fallo "el UPDATE no aparece en retail.retail_db.orders en 90 s"
fi

# --- 5. Deshacer ------------------------------------------------------------------------------
[ -n "$ORIGINAL" ] && mysql_root "UPDATE orders SET order_status = '${ORIGINAL}' WHERE order_id = 1" \
  && ok "pedido 1 restaurado a ${ORIGINAL}"

echo
[ "$FALLOS" -eq 0 ] && echo "Todo correcto." || echo "Fallos: ${FALLOS}"
exit "$FALLOS"