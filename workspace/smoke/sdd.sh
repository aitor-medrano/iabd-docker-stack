#!/usr/bin/env bash
# =============================================================================
# Prueba de humo de la receta sdd (bloque final). Se ejecuta DENTRO del nodo:
#   docker compose --profile sdd up -d
#   docker compose exec sdd bash /workspace/smoke/sdd.sh
#
# 1) Versiones de Node, OpenSpec, los agentes, Python y pytest.
# 2) Un ciclo completo de OpenSpec en un proyecto temporal: init, cambio con
#    sus cuatro artefactos, validación estricta, test con pytest y archivo.
# 3) OpenCode detecta las skills que deja openspec init en .agents/skills.
# 4) DuckDB con las extensiones vss (índice HNSW) y fts (BM25) horneadas.
# No necesita red ni cuentas de los agentes, y no deja nada en workspace.
# =============================================================================
set -euo pipefail

echo "1) Versiones"
node -e "const [M,m]=process.versions.node.split('.').map(Number); if (M<22||(M===22&&m<20)) process.exit(1)"
echo "   node     $(node --version)"
echo "   openspec $(openspec --version)"
echo "   $(opencode --version)"
if command -v claude >/dev/null; then echo "   claude   $(claude --version)"; else echo "   claude   (no instalado)"; fi
echo "   python   $(python --version | cut -d' ' -f2), pytest $(python -m pytest --version | cut -d' ' -f2)"

echo "2) Ciclo de OpenSpec"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cd "$TMP"
git init -q
openspec init --tools none --language es --no-animation >/dev/null
openspec new change saludo >/dev/null 2>&1
C=openspec/changes/saludo
mkdir -p "$C/specs/saludo"
cat > "$C/proposal.md" <<'MD'
# Proposal

## Why

Prueba de humo del nodo sdd.

## What Changes

- Una función que saluda.

## Capabilities

### New Capabilities

- `saludo`: saludar por el nombre.

### Modified Capabilities

Ninguna.

## Impact

Nuevo módulo `saludo.py`.
MD
cat > "$C/specs/saludo/spec.md" <<'MD'
# Spec Delta

## Purpose

Saludar a una persona por su nombre en la prueba de humo del nodo sdd.

## ADDED Requirements

### Requirement: Saludo
El sistema deberá (SHALL) saludar a la persona por su nombre.

#### Scenario: Saludo a Marina
- **WHEN** se saluda a Marina
- **THEN** el saludo es «Hola, Marina»
MD
cat > "$C/design.md" <<'MD'
# Design

## Decisions

- Función `saludar(nombre)` en `saludo.py`.
MD
cat > "$C/tasks.md" <<'MD'
# Tasks

## 1. Implementación

- [x] 1.1 Escribir el test del escenario
- [x] 1.2 Crear `saludo.py`
MD
openspec validate saludo --strict
cat > test_saludo.py <<'PY'
from saludo import saludar


# Requirement: Saludo
def test_saludo_a_marina():
    assert saludar("Marina") == "Hola, Marina"
PY
cat > saludo.py <<'PY'
def saludar(nombre):
    return f"Hola, {nombre}"
PY
python -m pytest -q --no-header -p no:cacheprovider test_saludo.py
openspec archive saludo --yes >/dev/null
openspec list --specs | grep -q "saludo.*requirements 1"
echo "   spec saludo archivada con 1 requisito"

echo "3) Skills de OpenSpec en OpenCode"
SK=$(mktemp -d)
trap 'rm -rf "$TMP" "$SK"; opencode service stop >/dev/null 2>&1 || true' EXIT
(cd "$SK" && git init -q && openspec init --tools opencode --scope project --language es >/dev/null 2>&1)
Q="/api/skill?location%5Bdirectory%5D=$(python -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$SK")"
N=0
# El servicio de OpenCode carga las skills de una carpeta la primera vez que se le pregunta
for _ in $(seq 10); do
    N=$(opencode api GET "$Q" | python -c "import json, sys; print(sum(s['id'].startswith('openspec') for s in json.load(sys.stdin)['data']))")
    [ "$N" -ge 7 ] && break
    sleep 1
done
[ "$N" -ge 7 ] || { echo "   OpenCode solo ve $N skills de OpenSpec"; exit 1; }
echo "   OpenCode ve las $N skills de OpenSpec en .agents/skills"

echo "4) DuckDB con vss y fts"
python - <<'PY'
import duckdb

con = duckdb.connect()
con.execute("LOAD vss; LOAD fts;")
con.execute("CREATE TABLE trozos (id INTEGER, texto VARCHAR, v FLOAT[3])")
con.execute("""INSERT INTO trozos VALUES
    (1, 'Iceberg guarda snapshots de cada tabla', [1, 0, 0]),
    (2, 'Kafka reparte los topics en particiones', [0, 1, 0]),
    (3, 'dbt transforma los datos con SQL', [0, 0, 1])""")
con.execute("CREATE INDEX hnsw ON trozos USING HNSW (v)")
cercano = con.sql("""SELECT id FROM trozos
                     ORDER BY array_distance(v, [0.9, 0.1, 0]::FLOAT[3]) LIMIT 1""").fetchone()[0]
assert cercano == 1, cercano
con.execute("PRAGMA create_fts_index('trozos', 'id', 'texto')")
encontrado = con.sql("""SELECT id FROM (SELECT id, fts_main_trozos.match_bm25(id, 'particiones') AS s
                        FROM trozos) WHERE s IS NOT NULL""").fetchone()[0]
assert encontrado == 2, encontrado
print(f"   duckdb {duckdb.__version__}: HNSW -> trozo {cercano}, BM25 -> trozo {encontrado}")
PY

echo "OK: el nodo sdd tiene OpenSpec, los agentes con sus skills, pytest y DuckDB con vss y fts."
