#!/usr/bin/env bash
# CWP · utilidades de despliegue en el ZGX.
#   ./cwp.sh up       construye y arranca (modo servicio)
#   ./cwp.sh dev      arranca con recarga en caliente
#   ./cwp.sh down     para los contenedores (los datos se conservan)
#   ./cwp.sh logs     sigue los logs del backend
#   ./cwp.sh status   estado de servicios, API y LLM
#   ./cwp.sh test     tests del backend dentro del contenedor
#   ./cwp.sh export   copia de base de datos y ficheros para llevar a otro equipo (cwp-mac.sh import)
set -euo pipefail
cd "$(dirname "$0")"

ensure_env() {
  if [ ! -f .env ]; then
    cp .env.example .env
    secret=$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 48)
    sed -i "s/^JWT_SECRET=.*/JWT_SECRET=${secret}/" .env
    echo "· .env creado a partir de .env.example (JWT_SECRET aleatorio). Revisa LLM_MODEL."
  fi
}

check_ollama() {
  local base model
  base=$(grep -E '^LLM_BASE_URL=' .env | cut -d= -f2- | sed 's#host.docker.internal#127.0.0.1#')
  model=$(grep -E '^LLM_MODEL=' .env | cut -d= -f2-)
  if curl -fsS -m 5 "${base%/}/models" >/tmp/cwp_models.json 2>/dev/null; then
    if grep -q "\"${model}\"" /tmp/cwp_models.json; then
      echo "· Ollama responde y el modelo ${model} está disponible."
    else
      echo "! Ollama responde pero no encuentra ${model}. Ejecuta: ollama pull ${model}"
    fi
  else
    echo "! No llego a Ollama en ${base}. Comprueba OLLAMA_HOST=0.0.0.0:11434 en su servicio."
  fi
}

case "${1:-up}" in
  up)
    ensure_env; check_ollama
    docker compose up --build -d
    echo "· Consola: http://127.0.0.1:$(grep -E '^FRONTEND_PORT=' .env | cut -d= -f2 || echo 5179)"
    ;;
  dev)
    ensure_env; check_ollama
    docker compose -f docker-compose.yml $( [ -f docker-compose.override.yml ] && echo -f docker-compose.override.yml ) -f docker-compose.dev.yml up --build
    ;;
  down)
    docker compose down
    ;;
  logs)
    docker compose logs -f backend
    ;;
  status)
    docker compose ps
    curl -fsS -m 5 "http://127.0.0.1:$(grep -E '^BACKEND_PORT=' .env | cut -d= -f2 || echo 8003)/health" && echo
    check_ollama
    ;;
  test)
    docker compose exec backend pytest tests -q
    ;;
  export)
    mkdir -p backups
    base="backups/cwp-export-$(date +%Y%m%d-%H%M%S)"
    docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' > "$base.sql"
    docker compose exec -T backend tar czf - -C /data cwp > "$base-ficheros.tgz"
    grep -E '^CWP_ORG_NAME=' .env > "$base.meta" 2>/dev/null || true
    tar czf "$base.tgz" -C backups "$(basename "$base").sql" "$(basename "$base")-ficheros.tgz" "$(basename "$base").meta"
    rm -f "$base.sql" "$base-ficheros.tgz" "$base.meta"
    echo "· Exportado: $base.tgz ($(du -h "$base.tgz" | cut -f1))"
    echo "  En el Mac: ./cwp-mac.sh import $(basename "$base").tgz"
    ;;
  *)
    sed -n '2,10p' "$0"; exit 1
    ;;
esac
