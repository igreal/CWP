#!/bin/bash
# CWP 9.0 · despliegue limpio en PRE (Mac). Datos intactos: sin down -v ni borrado de volúmenes.
#  1) imágenes sin caché  2) copia + up --build + migraciones (cwp-mac.sh actualizar)
#  3) recrea todos los contenedores  4) estado
cd "$(dirname "$0")"
set -euo pipefail
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }
echo "Carpeta: $(pwd)"
echo "Código:  $(git branch --show-current) · $(git log -1 --oneline)"
[ "$(git branch --show-current)" = "cwp-9.0" ] || { echo "✘ No estás en la rama cwp-9.0"; exit 1; }
echo; echo "== 1/4 Imágenes sin caché (varios minutos)…"
dc build --no-cache
echo; echo "== 2/4 Copia de seguridad, arranque y migraciones…"
./cwp-mac.sh actualizar
echo; echo "== 3/4 Recreando todos los contenedores…"
dc up -d --force-recreate
sleep 8
echo; echo "== 4/4 Estado"
./cwp-mac.sh status
echo
echo "Copia previa en backups/ (la más reciente)."
echo "Siguiente: Consola → Plataforma → Paquetes .cwpkg → instalar paquetes-cwpkg/dist/2bajocero-0.4.1.cwpkg"
echo "Luego recarga el navegador con Cmd+Mayús+R. Puedes cerrar esta ventana."
