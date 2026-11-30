#!/bin/bash
# Prueba de humo de la receta `nifi`: NiFi responde, autentica y llega a
# Kafka, MinIO y MySQL. Se ejecuta DENTRO del contenedor de NiFi (tiene curl y jq):
#
#   docker compose --profile nifi up -d
#   docker compose exec nifi bash /workspace/smoke/nifi.sh
#
# Pasos:
#   1. Token de la API REST con el usuario único del .env.
#   2. Versión de NiFi y grupo de procesos raíz.
#   3. Procesadores y servicios que usa el Bloque 3, disponibles en la imagen.
#   4. Driver de MySQL en /opt/nifi/drivers.
#   5. Conectividad por la red bigdata con kafka:9092, minio:9000 y mysql-retail:3306.
#   6. Publicación real en Kafka: crea un grupo de procesos smoke-nifi con
#      GenerateFlowFile -> PublishKafka (topic smoke-nifi) -> embudo, comprueba
#      que el mensaje llega a la cola de éxito y borra el grupo.
# Termina con código 0 si todo funciona.

API="https://${HOSTNAME}:8443/nifi-api"
FALLOS=0
ok()    { echo "[OK]    $*"; }
fallo() { echo "[FALLO] $*"; FALLOS=$((FALLOS + 1)); }

# --- 1. Token ---------------------------------------------------------------
# El healthcheck da el contenedor por sano en cuanto el puerto responde, pero la
# API puede tardar algo más en estar lista: se reintenta durante 3 minutos.
# El código HTTP y el de salida de curl se guardan para el diagnóstico.
for intento in $(seq 1 36); do
  RESP=$(curl -sk -w '\n%{http_code}' -X POST "${API}/access/token" \
    --data-urlencode "username=${SINGLE_USER_CREDENTIALS_USERNAME}" \
    --data-urlencode "password=${SINGLE_USER_CREDENTIALS_PASSWORD}")
  CURL_RC=$?
  HTTP=$(echo "$RESP" | tail -n 1)
  TOKEN=$(echo "$RESP" | sed '$d')
  case "$HTTP" in 200|201) break ;; esac
  sleep 5
done
if [ "${#TOKEN}" -gt 20 ] && { [ "$HTTP" = "201" ] || [ "$HTTP" = "200" ]; }; then
  ok "token obtenido para ${SINGLE_USER_CREDENTIALS_USERNAME}"
else
  fallo "no se pudo obtener el token (curl ${CURL_RC}, HTTP ${HTTP:-ninguno}) en ${API}/access/token: ${TOKEN}"
  exit 1
fi
AUTH=(-H "Authorization: Bearer ${TOKEN}")

# --- 2. Versión y grupo raíz -------------------------------------------------
VERSION=$(curl -sk "${AUTH[@]}" "${API}/flow/about" | jq -r '.about.version // empty')
[ -n "$VERSION" ] && ok "NiFi ${VERSION}" || fallo "no responde /flow/about"
RAIZ=$(curl -sk "${AUTH[@]}" "${API}/flow/process-groups/root" | jq -r '.processGroupFlow.id // empty')
[ -n "$RAIZ" ] && ok "grupo de procesos raíz ${RAIZ}" || fallo "no responde el flujo raíz"

# --- 3. Procesadores del Bloque 3 -----------------------------------------------
TIPOS=$(curl -sk "${AUTH[@]}" "${API}/flow/processor-types" | jq -r '.processorTypes[].type')
for p in PublishKafka ConsumeKafka PutS3Object ListS3 FetchS3Object InvokeHTTP \
         PutDatabaseRecord ExecuteSQLRecord PutMongo QueryRecord PutIcebergRecord; do
  if echo "$TIPOS" | grep -q "\.${p}$"; then ok "procesador ${p}"; else fallo "falta el procesador ${p}"; fi
done

# Servicios de registros (Parquet viene en los NAR añadidos en ./nifi/Dockerfile)
SERVICIOS=$(curl -sk "${AUTH[@]}" "${API}/flow/controller-service-types" | jq -r '.controllerServiceTypes[].type')
for c in Kafka3ConnectionService JsonTreeReader JsonRecordSetWriter AvroReader \
         ParquetReader ParquetRecordSetWriter DBCPConnectionPool; do
  if echo "$SERVICIOS" | grep -q "\.${c}$"; then ok "servicio ${c}"; else fallo "falta el servicio ${c}"; fi
done

# --- 4. Driver de MySQL ---------------------------------------------------------
[ -s /opt/nifi/drivers/mysql-connector-j.jar ] && ok "driver /opt/nifi/drivers/mysql-connector-j.jar" \
  || fallo "falta /opt/nifi/drivers/mysql-connector-j.jar"

# --- 5. Conectividad ------------------------------------------------------------
for destino in kafka:9092 minio:9000 mysql-retail:3306; do
  if timeout 3 bash -c "</dev/tcp/${destino%:*}/${destino#*:}" 2>/dev/null; then
    ok "conexión con ${destino}"
  else
    fallo "sin conexión con ${destino} (¿está en la receta?)"
  fi
done

# --- 6. Publicación en Kafka -------------------------------------------------------
# Funciones auxiliares para la API: cada cambio necesita la revisión actual.
post() { curl -sk "${AUTH[@]}" -H "Content-Type: application/json" -X POST "${API}$1" -d "$2"; }
put()  { curl -sk "${AUTH[@]}" -H "Content-Type: application/json" -X PUT  "${API}$1" -d "$2"; }
rev()  { curl -sk "${AUTH[@]}" "${API}$1" | jq -r '.revision.version'; }
esperar() {  # esperar <ruta> <filtro jq> <valor> <segundos>
  for _ in $(seq 1 "$4"); do
    [ "$(curl -sk "${AUTH[@]}" "${API}$1" | jq -r "$2")" = "$3" ] && return 0; sleep 1
  done; return 1
}

PG=$(post "/process-groups/${RAIZ}/process-groups" \
  '{"revision":{"version":0},"component":{"name":"smoke-nifi","position":{"x":0,"y":0}}}' | jq -r '.id // empty')
if [ -z "$PG" ]; then
  fallo "no se pudo crear el grupo smoke-nifi"
else
  CS=$(post "/process-groups/${PG}/controller-services" \
    '{"revision":{"version":0},"component":{"type":"org.apache.nifi.kafka.service.Kafka3ConnectionService","name":"smoke-kafka","properties":{"bootstrap.servers":"kafka:9092"}}}' | jq -r '.id // empty')
  put "/controller-services/${CS}/run-status" \
    "{\"revision\":{\"version\":$(rev /controller-services/${CS})},\"state\":\"ENABLED\"}" >/dev/null
  esperar "/controller-services/${CS}" '.component.state' ENABLED 30 \
    && ok "servicio Kafka3ConnectionService habilitado (kafka:9092)" || fallo "no se habilita Kafka3ConnectionService"

  GEN=$(post "/process-groups/${PG}/processors" \
    '{"revision":{"version":0},"component":{"type":"org.apache.nifi.processors.standard.GenerateFlowFile","name":"generar","position":{"x":0,"y":0},"config":{"schedulingPeriod":"1 day","properties":{"Custom Text":"hola desde NiFi"}}}}' | jq -r '.id // empty')
  PUB=$(post "/process-groups/${PG}/processors" \
    "{\"revision\":{\"version\":0},\"component\":{\"type\":\"org.apache.nifi.kafka.processors.PublishKafka\",\"name\":\"publicar\",\"position\":{\"x\":0,\"y\":200},\"config\":{\"autoTerminatedRelationships\":[\"failure\"],\"properties\":{\"Kafka Connection Service\":\"${CS}\",\"Topic Name\":\"smoke-nifi\"}}}}" | jq -r '.id // empty')
  FUN=$(post "/process-groups/${PG}/funnels" \
    '{"revision":{"version":0},"component":{"position":{"x":0,"y":400}}}' | jq -r '.id // empty')
  conectar() {  # conectar <origen> <tipo origen> <destino> <tipo destino>
    post "/process-groups/${PG}/connections" \
      "{\"revision\":{\"version\":0},\"component\":{\"source\":{\"id\":\"$1\",\"groupId\":\"${PG}\",\"type\":\"$2\"},\"destination\":{\"id\":\"$3\",\"groupId\":\"${PG}\",\"type\":\"$4\"},\"selectedRelationships\":[\"success\"]}}" | jq -r '.id // empty'
  }
  C1=$(conectar "$GEN" PROCESSOR "$PUB" PROCESSOR)
  C2=$(conectar "$PUB" PROCESSOR "$FUN" FUNNEL)

  put "/processors/${PUB}/run-status" "{\"revision\":{\"version\":$(rev /processors/${PUB})},\"state\":\"RUNNING\"}" >/dev/null
  put "/processors/${GEN}/run-status" "{\"revision\":{\"version\":$(rev /processors/${GEN})},\"state\":\"RUN_ONCE\"}" >/dev/null
  if esperar "/connections/${C2}" '.status.aggregateSnapshot.flowFilesQueued >= 1' true 60; then
    ok "PublishKafka ha publicado en el topic smoke-nifi (el mensaje está en la cola de éxito)"
  else
    fallo "PublishKafka no ha publicado en 60 s: mira los avisos del grupo smoke-nifi en el lienzo"
  fi

  # Limpieza: parar, vaciar colas, deshabilitar el servicio y borrar el grupo
  put "/flow/process-groups/${PG}" "{\"id\":\"${PG}\",\"state\":\"STOPPED\"}" >/dev/null
  for c in "$C1" "$C2"; do [ -n "$c" ] && post "/flowfile-queues/${c}/drop-requests" '' >/dev/null; done
  sleep 2
  put "/controller-services/${CS}/run-status" \
    "{\"revision\":{\"version\":$(rev /controller-services/${CS})},\"state\":\"DISABLED\"}" >/dev/null
  esperar "/controller-services/${CS}" '.component.state' DISABLED 30 >/dev/null
  if curl -sk "${AUTH[@]}" -X DELETE "${API}/process-groups/${PG}?version=$(rev /process-groups/${PG})" | jq -e '.id' >/dev/null; then
    ok "grupo smoke-nifi borrado"
  else
    echo "[AVISO] no se pudo borrar el grupo smoke-nifi: bórralo a mano desde el lienzo"
  fi
fi

echo
[ "$FALLOS" -eq 0 ] && echo "Todo correcto." || echo "Fallos: ${FALLOS}"
exit "$FALLOS"