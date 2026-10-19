#!/bin/bash
# CWP 5.0 (Kiril) · prepara el traspaso Mac → Synology.
# Genera backups/nas-traspaso-AAAAMMDD-HHMMSS.tgz con:
#   cwp.sql (BD), cwp-ficheros.tgz (ciclos y conocimiento), datos/ (Google, Subacuático…), .env.nas
# Requisito: Docker Desktop arrancado (arranca postgres si hace falta).
set -euo pipefail
cd "$(dirname "$0")"
DOMINIO="${1:-kiril.nostromo2122.synology.me}"
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }

docker info >/dev/null 2>&1 || { echo "✖ Docker no responde. Abre Docker Desktop."; exit 1; }
[ -f .env.mac ] || { echo "✖ Falta .env.mac"; exit 1; }

ts=$(date +%Y%m%d-%H%M%S); tmp="backups/nas-$ts"; mkdir -p "$tmp"
echo "· Exportando base de datos…"
dc up -d --wait postgres >/dev/null
dc exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' > "$tmp/cwp.sql"
echo "· Exportando ficheros (ciclos y conocimiento)…"
docker run --rm -v cwp_cwp_files:/data/cwp:ro alpine tar czf - -C /data cwp > "$tmp/cwp-ficheros.tgz"

echo "· Generando .env.nas desde .env.mac…"
awk -v d="https://$DOMINIO" -F= '
  BEGIN{ split("FRONTEND_PORT=127.0.0.1:5179|BACKEND_PORT=127.0.0.1:8003|ALLOWED_ORIGINS=" d "|FRONTEND_BASE_URL=" d "|PUBLIC_BACKEND_BASE_URL=" d "|ENVIRONMENT=development|APP_SECURITY_MODE=production|WEB_CONCURRENCY=3|CWP_SEED_DEMO_USERS=0|CWP_SEED_CICLO_ENSAYO=0|CWP_SEED_ORG_DEMO=0|CWP_SEED_SPIDER_DEMO=0|VITE_APP_VERSION=5.0|LLM_PROVIDER=cloud", a, "|");
         for(i in a){ k=a[i]; sub(/=.*/,"",k); v=a[i]; sub(/^[^=]*=/,"",v); o[k]=v } }
  /^[A-Z_][A-Z0-9_]*=/ { if($1 in o){ print $1 "=" o[$1]; seen[$1]=1; next } }
  { print }
  END{ for(k in o) if(!(k in seen)) print k "=" o[k] }' .env.mac > "$tmp/.env.nas"
chmod 600 "$tmp/.env.nas"

echo "· Empaquetando datos/ …"
tar czf "$tmp/datos.tgz" datos
out="backups/nas-traspaso-$ts.tgz"
tar czf "$out" -C "$tmp" cwp.sql cwp-ficheros.tgz datos.tgz .env.nas
rm -rf "$tmp"
echo "✔ Listo: $out ($(du -h "$out" | cut -f1))"
echo "  Cópialo al NAS:  scp -O $out <usuario>@<IP-NAS>:/volume1/docker/cwp/"
echo "  En el NAS:       sudo ./cwp-nas.sh importar $(basename "$out")"
