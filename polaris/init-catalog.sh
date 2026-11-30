#!/bin/sh
# =============================================================================
# polaris-init: crea el catálogo Iceberg "iabd" en Polaris sobre MinIO.
# Idempotente: si el catálogo ya existe (HTTP 409) sigue sin error, y volver a
# conceder un privilegio que ya está concedido no hace nada.
# Se ejecuta en la imagen alpine/curl, sin jq: el token se extrae con sed.
# =============================================================================
set -e

POLARIS=${POLARIS_URL:-http://polaris:8181}
REALM=${POLARIS_REALM:-POLARIS}
CATALOG=${POLARIS_CATALOG:-iabd}
LOCATION=${POLARIS_LOCATION:-s3://warehouse/iceberg}

echo "Obteniendo token de ${POLARIS_CLIENT_ID}..."
TOKEN=$(curl -s --fail-with-body "$POLARIS/api/catalog/v1/oauth/tokens" \
  --user "${POLARIS_CLIENT_ID}:${POLARIS_CLIENT_SECRET}" \
  -H "Polaris-Realm: $REALM" \
  -d grant_type=client_credentials \
  -d scope=PRINCIPAL_ROLE:ALL \
  | sed -n 's/.*"access_token" *: *"\([^"]*\)".*/\1/p')
[ -n "$TOKEN" ] || { echo "No se pudo obtener el token"; exit 1; }

# MinIO no ofrece STS: con stsUnavailable=true Polaris no intenta generar
# credenciales temporales y cada motor (DuckDB, PyIceberg, Spark) usa las suyas.
# endpoint es lo que ven los clientes; endpointInternal, lo que usa Polaris.
# Ambos son http://minio:9000: el catálogo solo funciona dentro de la red bigdata.
PAYLOAD='{
  "catalog": {
    "name": "'"$CATALOG"'",
    "type": "INTERNAL",
    "readOnly": false,
    "properties": { "default-base-location": "'"$LOCATION"'" },
    "storageConfigInfo": {
      "storageType": "S3",
      "allowedLocations": ["'"$LOCATION"'"],
      "endpoint": "http://minio:9000",
      "endpointInternal": "http://minio:9000",
      "pathStyleAccess": true,
      "stsUnavailable": true,
      "region": "us-east-1"
    }
  }
}'

echo "Creando el catálogo $CATALOG en $LOCATION..."
CODE=$(curl -s -o /tmp/resp.json -w "%{http_code}" -X POST \
  "$POLARIS/api/management/v1/catalogs" \
  -H "Authorization: Bearer $TOKEN" -H "Polaris-Realm: $REALM" \
  -H "Content-Type: application/json" -d "$PAYLOAD")
case "$CODE" in
  201) echo "Catálogo creado." ;;
  409) echo "El catálogo ya existía." ;;
  *)   echo "Error $CODE al crear el catálogo:"; cat /tmp/resp.json; exit 1 ;;
esac

# Al crear el catálogo, Polaris concede su rol catalog_admin al rol service_admin
# del usuario root. A catalog_admin le falta CATALOG_MANAGE_CONTENT para crear
# namespaces y tablas: se lo damos aquí.
echo "Concediendo CATALOG_MANAGE_CONTENT a catalog_admin..."
curl -s --fail-with-body -X PUT \
  "$POLARIS/api/management/v1/catalogs/$CATALOG/catalog-roles/catalog_admin/grants" \
  -H "Authorization: Bearer $TOKEN" -H "Polaris-Realm: $REALM" \
  -H "Content-Type: application/json" \
  -d '{"type":"catalog","privilege":"CATALOG_MANAGE_CONTENT"}'

echo "Polaris listo: catálogo $CATALOG."
