#!/usr/bin/env bash
# =============================================================================
# medir-memoria.sh — mide la memoria en reposo de cada receta del stack.
#
# Para cada receta: para todo el stack, la levanta, espera a que sus servicios
# estén sanos, deja pasar ESPERA segundos para que se asiente, toma un
# `docker stats` de los contenedores del proyecto y la vuelve a parar.
# No borra volúmenes (down sin -v).
#
# Uso, desde la carpeta del stack (en Windows, con Git Bash o WSL):
#   bash medir-memoria.sh                      # todas las recetas
#   bash medir-memoria.sh cdc "lab polaris"    # solo las indicadas
#   ESPERA=60 bash medir-memoria.sh            # más tiempo de asentamiento
#
# Resultados en medidas/AAAAMMDD-HHMM/:
#   servicios.csv   receta;contenedor;MiB;límite
#   resumen.txt     total por receta, listo para la tabla de docker-compose.yml
#
# Las imágenes propias (Spark, Airflow, Kafka Connect, NiFi) se construyen la
# primera vez que se levanta su receta: esa vez tarda más.
# =============================================================================
set -u
# En Git Bash (Windows), que no convierta las rutas /opt/... de los comandos
# que se ejecutan dentro de los contenedores en rutas de Windows.
export MSYS_NO_PATHCONV=1

PROYECTO=iabd-de
ESPERA=${ESPERA:-45}        # segundos de asentamiento tras quedar sano
TIMEOUT=${TIMEOUT:-600}     # segundos máximos esperando a que esté sano

RECETAS_TODAS=(
  "fuentes"
  "fuentes spark-lab"
  "lab polaris"
  "orquestacion"
  "spark"
  "streaming"
  "spark-airflow"
  "spark-cluster"
  "kafka"
  "kafka-cluster"
  "cdc"
  "nifi"
  "integrador"
  "lake"
  "hdfs3"
  "sdd"
)
if [ $# -gt 0 ]; then RECETAS=("$@"); else RECETAS=("${RECETAS_TODAS[@]}"); fi

DIR="medidas/$(date +%Y%m%d-%H%M)"
mkdir -p "$DIR"
CSV="$DIR/servicios.csv"
RESUMEN="$DIR/resumen.txt"
echo "receta;contenedor;MiB;limite" > "$CSV"

# Todos los perfiles del proyecto, para que el down no se deje nada
PERFILES_TODOS=()
for p in $(docker compose config --profiles); do PERFILES_TODOS+=(--profile "$p"); done

parar_todo() {
  docker compose "${PERFILES_TODOS[@]}" down --remove-orphans >/dev/null 2>&1
}

# "229MiB" o "1.112GiB" -> MiB enteros
a_mib() {
  awk -v v="$1" 'BEGIN {
    n = v; sub(/[A-Za-z]+$/, "", n); u = v; sub(/^[0-9.]+/, "", u)
    f = (u=="GiB") ? 1024 : (u=="MiB") ? 1 : (u=="KiB") ? 1/1024 : (u=="B") ? 1/1048576 : \
        (u=="GB") ? 953.674 : (u=="MB") ? 0.953674 : (u=="kB") ? 0.000931 : 0
    printf "%d", n * f + 0.5 }'
}

# Espera a que ningún contenedor del proyecto esté arrancando o enfermo.
# Devuelve 1 si se agota el tiempo o algún one-shot termina con error.
esperar_sano() {
  local inicio=$SECONDS estado pendientes fallidos
  while :; do
    estado=$(docker ps -a --filter "label=com.docker.compose.project=$PROYECTO" \
               --format '{{.Names}} {{.Status}}')
    pendientes=$(echo "$estado" | grep -E 'health: starting|unhealthy|Created|Restarting' || true)
    fallidos=$(echo "$estado" | grep -E 'Exited \([1-9][0-9]*\)' || true)
    if [ -n "$fallidos" ]; then echo "$fallidos"; return 1; fi
    if [ -z "$pendientes" ]; then return 0; fi
    if [ $((SECONDS - inicio)) -ge "$TIMEOUT" ]; then echo "$pendientes"; return 1; fi
    sleep 5
  done
}

printf "%-22s %8s  %s\n" "Receta" "Reposo" "Contenedores" > "$RESUMEN"

for receta in "${RECETAS[@]}"; do
  echo "=== $receta ==="
  perfiles=()
  for p in $receta; do perfiles+=(--profile "$p"); done

  parar_todo
  if ! docker compose "${perfiles[@]}" up -d; then
    echo "  ERROR al levantar $receta"
    printf "%-22s %8s  %s\n" "$receta" "ERROR" "no arranca (puerto ocupado, imagen...)" >> "$RESUMEN"
    continue
  fi
  if ! esperar_sano; then
    echo "  AVISO: $receta no ha quedado sana; se mide igualmente"
    aviso=" (NO SANA)"
  else
    aviso=""
  fi
  echo "  asentando ${ESPERA}s..."
  sleep "$ESPERA"

  nombres=$(docker ps --filter "label=com.docker.compose.project=$PROYECTO" --format '{{.Names}}')
  if [ -z "$nombres" ]; then
    printf "%-22s %8s  %s\n" "$receta" "ERROR" "ningún contenedor en marcha" >> "$RESUMEN"; continue
  fi
  total=0; n=0
  while IFS=';' read -r nombre uso; do
    [ -z "$nombre" ] && continue
    mib=$(a_mib "${uso%% / *}")
    limite=${uso##* / }
    echo "$receta;$nombre;$mib;$limite" >> "$CSV"
    printf "  %-32s %6s MiB / %s\n" "$nombre" "$mib" "$limite"
    total=$((total + mib)); n=$((n + 1))
  done < <(docker stats --no-stream --format '{{.Name}};{{.MemUsage}}' $nombres)

  gb=$(awk -v t="$total" 'BEGIN { printf "%.1f", t/1024 }' | tr . ,)
  echo "  TOTAL: $total MiB (${gb} GB)$aviso"
  printf "%-22s %5s GB  %d%s\n" "$receta" "$gb" "$n" "$aviso" >> "$RESUMEN"
done

parar_todo
echo
cat "$RESUMEN"
echo
echo "Detalle por servicio: $CSV"