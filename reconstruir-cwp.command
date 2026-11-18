#!/bin/bash
# CWP 5.0 · fuerza la reconstrucción de la consola y la API desde esta carpeta.
cd "$(dirname "$0")"
set -e
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }
echo "Carpeta: $(pwd)"
grep -q "<title>CWP · Cognition Workers Platform</title>" frontend/index.html && echo "✔ Código con marca CWP" || { echo "✘ Esta carpeta no tiene la marca CWP"; exit 1; }
echo "Reconstruyendo consola y API sin caché (unos minutos)…"
dc build --no-cache frontend backend
dc up -d --force-recreate frontend backend
sleep 5
echo
docker inspect cwp-frontend-1 --format 'Consola creada: {{.Created}}' 2>/dev/null || true
docker exec cwp-frontend-1 grep -o "<title>[^<]*</title>" /usr/share/nginx/html/index.html 2>/dev/null || true
echo
echo "Listo. Abre http://127.0.0.1:5179 y recarga con Cmd+Mayús+R. Puedes cerrar esta ventana."
