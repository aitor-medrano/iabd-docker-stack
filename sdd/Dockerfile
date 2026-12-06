# Nodo de desarrollo guiado por especificaciones (bloque final): OpenSpec,
# agentes de código (OpenCode y, opcionalmente, Claude Code), pytest y DuckDB
# con las extensiones del RAG (vss y fts). Imagen multiarquitectura.
#
# El agente ejecuta comandos: por eso trabaja dentro de este contenedor, como
# usuario sin privilegios, y solo ve la carpeta workspace montada.

# Node.js de la imagen oficial: OpenSpec necesita Node >= 22.20.
ARG NODE_VERSION=22.23.5
FROM node:${NODE_VERSION}-bookworm-slim AS node

FROM python:3.12-slim

# Versiones del stack: llegan del .env a través del compose (build args).
ARG DUCKDB_VERSION=1.5.6
ARG OPENSPEC_VERSION=2.3.0
ARG OPENCODE_VERSION=2.4.5
ARG CLAUDE_CLI_VERSION=2.1.337
# Claude Code solo funciona con una cuenta de Anthropic: se puede omitir con
# INSTALAR_CLAUDE_CODE=false
ARG INSTALAR_CLAUDE_CODE=true

# Solo el binario de Node y npm: copiar todo /usr/local pisaría el Python de la imagen
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && node -e "const [M,m]=process.versions.node.split('.').map(Number); if (M<22||(M===22&&m<20)) { console.error('Node '+process.version+' < 22.20'); process.exit(1) }" \
 && node --version && npm --version

# git: OpenSpec y los agentes trabajan sobre repositorios; ripgrep: búsquedas de los agentes
RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl ca-certificates ripgrep less procps \
    && rm -rf /var/lib/apt/lists/*

# OpenSpec y los agentes, con la versión fijada en el .env.
# OpenCode 2 se publica como @opencode/cli; opencode-ai es la rama 1.x.
RUN npm install -g "@fission-ai/openspec@${OPENSPEC_VERSION}" "@opencode/cli@${OPENCODE_VERSION}" \
 && if [ "${INSTALAR_CLAUDE_CODE}" = "true" ]; then \
        npm install -g "@anthropic-ai/claude-code@${CLAUDE_CLI_VERSION}" && claude --version; \
    fi \
 && npm cache clean --force \
 && openspec --version && opencode --version

# Python: pruebas, ingesta del corpus HTML y bibliotecas de las tareas de Lara
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt "duckdb==${DUCKDB_VERSION}" \
 && python -c "import duckdb; assert duckdb.__version__ == '${DUCKDB_VERSION}', duckdb.__version__"

# Usuario sin privilegios: Claude Code rechaza --dangerously-skip-permissions
# como root, y así el agente no puede tocar el sistema del contenedor.
# Las extensiones de DuckDB viven en /opt/duckdb, fuera del volumen de
# /home/iabd: ~/.duckdb es un enlace a esa carpeta. Así, si se reconstruye la
# imagen con otra versión de DuckDB, el volumen (que solo se copia de la imagen
# la primera vez) no se queda con las extensiones antiguas.
RUN useradd --create-home --uid 1000 --shell /bin/bash iabd \
 && mkdir -p /opt/duckdb && chown iabd:iabd /opt/duckdb \
 && ln -s /opt/duckdb /home/iabd/.duckdb && chown -h iabd:iabd /home/iabd/.duckdb
USER iabd

# Extensiones de DuckDB horneadas en la imagen (no dependen de la red del aula):
#   vss -> índices HNSW para la búsqueda por similitud del RAG
#   fts -> búsqueda por palabras clave (BM25) del buscador sin RAG
RUN python -c "import duckdb; duckdb.sql('INSTALL vss; INSTALL fts;'); print(duckdb.sql(\"SELECT extension_name, installed FROM duckdb_extensions() WHERE extension_name IN ('vss', 'fts')\").fetchall())"

# Sin telemetría desde los equipos del aula
ENV OPENSPEC_TELEMETRY=0 \
    DO_NOT_TRACK=1

WORKDIR /workspace/sdd

# El contenedor se queda en marcha y se entra con: docker compose exec sdd bash
CMD ["sleep", "infinity"]
