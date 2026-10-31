#!/usr/bin/env bash
# CWP · utilidades de despliegue en el ZGX.
#   ./cwp.sh up       construye y arranca (modo servicio)
#   ./cwp.sh dev      arranca con recarga en caliente
#   ./cwp.sh down     para los contenedores (los datos se conservan)
#   ./cwp.sh logs     sigue los logs del backend
#   ./cwp.sh status   estado de servicios, API y LLM
#   ./cwp.sh test     tests del backend dentro del contenedor
#   ./cwp.sh pruebas  pila de pruebas de CWP 3.0 Spider (código montado + campaña de demostración)
#   ./cwp.sh test-spider   tests de Spider · ./cwp.sh spider-demo   crea otra campaña de demostración
#   ./cwp.sh export   copia de base de datos y ficheros para llevar a otro equipo (cwp-mac.sh import)
#   ./cwp.sh migrar <carpeta CWP anterior>   trae sus datos a esta instalación (pasan a la empresa «principal»)
#   ./cwp.sh contaplus-demo | google-autorizar | google-preparar [--demo]   conectores del despacho (ver cwp-mac.sh)
set -euo pipefail
cd "$(dirname "$0")"

ensure_env() {
  if [ ! -f .env ]; then
    cp .env.example .env
    secret=$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 48)
    sed -i "s/^CWP_INTERNAL_TOKEN=$(openssl rand -hex 24)
JWT_SECRET=.*/JWT_SECRET=${secret}/" .env
    echo "· .env creado a partir de .env.example (JWT_SECRET aleatorio). Revisa LLM_MODEL."
  fi
  # Multiempresa: clave de cifrado de secretos (claves de IA, tokens de Google). Se genera una vez.
  if ! grep -qE '^CWP_SECRETS_KEY=.+' .env; then
    key=$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 48)
    if grep -qE '^CWP_SECRETS_KEY=' .env; then sed -i "s/^CWP_SECRETS_KEY=.*/CWP_SECRETS_KEY=${key}/" .env
    else printf '\nCWP_SECRETS_KEY=%s\n' "$key" >> .env; fi
    echo "· CWP_SECRETS_KEY generada en .env (no la cambies: cifra las claves guardadas)."
  fi
}

env_get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2-; }

wait_api() {
  local port i; port=$(env_get BACKEND_PORT); port=${port:-8003}
  for i in $(seq 1 90); do
    curl -fsS -m 3 "http://127.0.0.1:${port}/health" >/dev/null 2>&1 && return 0
    sleep 2
  done
  return 1
}

show_urls() {
  local fp dom; fp=$(env_get FRONTEND_PORT); fp=${fp:-5179}; dom=$(env_get CWP_BASE_DOMAIN)
  echo "· Consola (empresa por defecto): http://127.0.0.1:${fp}"
  if [ -n "$dom" ]; then
    echo "· Empresas: http://<empresa>.${dom}   ·   operador: http://$(env_get CWP_DEFAULT_TENANT || echo principal).${dom} → Plataforma"
  fi
}

check_ollama() {
  local base model
  base=$(grep -E '^LLM_BASE_URL=' .env | cut -d= -f2- | sed -e 's#host.docker.internal#127.0.0.1#' -e 's#//ollama:#//127.0.0.1:#')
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
    mkdir -p datos/google datos/contaplus/empresas datos/contaplus/enlace datos/spider
    docker compose up --build -d
    wait_api || { echo "! La API no responde. Mira ./cwp.sh logs"; exit 1; }
    show_urls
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
  pruebas)
    ensure_env; check_ollama
    mkdir -p datos/google datos/contaplus/empresas datos/contaplus/enlace datos/spider
    docker compose -f docker-compose.yml $( [ -f docker-compose.override.yml ] && echo -f docker-compose.override.yml ) \
      -f docker-compose.pruebas.yml up --build -d
    wait_api || { echo "! La API no responde. Mira ./cwp.sh logs"; exit 1; }
    show_urls
    echo "· Spider: Transformación → Descubrimiento (campaña de demostración sembrada)"
    ;;
  test-spider)
    docker compose exec backend pytest tests/test_spider.py tests/test_spider_api.py tests/test_db_types.py -q
    ;;
  spider-demo)
    docker compose exec -T -e CWP_SEED_SPIDER_DEMO=1 backend python -c "
from app.core.database import SessionLocal
from app.core.tenancy import system_scope, tenant_scope
from app.models.user import User
from app.services.tenant_service import ensure_default_tenant
from app.services.discovery.demo_flow import run_demo
with system_scope():
    db = SessionLocal(); tid = str(ensure_default_tenant(db).id); db.close()
with tenant_scope(tid):
    db = SessionLocal()
    admin = db.query(User).filter(User.is_superadmin.is_(True)).first()
    r = run_demo(db, admin)
    print('Campaña', r['campana_id'], r['mineria'], r['propuestas'])
"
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
  migrar)
    src="${2:-}"
    [ -n "$src" ] && [ -f "$src/docker-compose.yml" ] || { echo "Uso: ./cwp.sh migrar <carpeta del CWP anterior>"; exit 1; }
    src=$(cd "$src" && pwd)
    [ "$src" != "$(pwd)" ] || { echo "La carpeta de origen es esta misma."; exit 1; }
    ensure_env
    printf 'Se SUSTITUYEN la base de datos y los ficheros de esta instalación por los de %s\n(el origen no se modifica). Escribe MIGRAR: ' "$src"
    read -r r; [ "$r" = "MIGRAR" ] || { echo "Cancelado."; exit 1; }
    mkdir -p backups; base="backups/migracion-$(date +%Y%m%d-%H%M%S)"
    echo "· Copiando datos de $src…"
    (cd "$src" && docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner') > "$base.sql"
    (cd "$src" && docker compose exec -T backend tar czf - -C /data cwp) > "$base-ficheros.tgz"
    org=$(grep -E '^CWP_ORG_NAME=' "$src/.env" 2>/dev/null | cut -d= -f2- || true)
    [ -n "$org" ] && { sed -i "s/^CWP_ORG_NAME=.*/CWP_ORG_NAME=${org}/" .env; echo "· CWP_ORG_NAME=${org}"; }
    echo "· Restaurando en esta instalación (esquema vacío; las migraciones 021+ se aplican al arrancar)…"
    docker compose stop backend frontend >/dev/null 2>&1 || true
    docker compose up -d --wait postgres redis
    docker compose exec -T postgres sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;" -c "DO \$\$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '"'"'cwp_app'"'"') THEN CREATE ROLE cwp_app NOLOGIN NOSUPERUSER NOBYPASSRLS; END IF; END \$\$;"'
    errs=$(docker compose exec -T postgres sh -c 'psql -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$base.sql" 2>&1 >/dev/null | grep -c ERROR || true)
    [ "$errs" = "0" ] || echo "! La restauración dio ${errs} errores; revisa con: docker compose exec -T postgres psql -U cwp -d cwp < $base.sql"
    mkdir -p datos/google datos/contaplus/empresas datos/contaplus/enlace
    docker compose up -d --build
    wait_api || { echo "! La API no arranca tras migrar. Mira ./cwp.sh logs"; exit 1; }
    docker compose exec -T backend sh -c 'rm -rf /data/cwp/* && tar xzf - -C /data' < "$base-ficheros.tgz"
    docker compose restart backend >/dev/null; wait_api
    echo "✔ Migrado. Copia de lo traído: $base.sql y $base-ficheros.tgz"
    show_urls
    ;;
  contaplus-demo)
    shift; docker compose exec -T mcp-contaplus python servers/contaplus_demo.py "$@"
    ;;
  google-autorizar)
    [ -f datos/google/credentials.json ] || { echo "Falta datos/google/credentials.json (ver ./cwp-mac.sh google-autorizar)"; exit 1; }
    echo "· Desde otro equipo: ssh -L 8765:127.0.0.1:8765 <zgx> y abre la URL en su navegador."
    docker compose run --rm -p 127.0.0.1:8765:8765 mcp-gmail python servers/google_autorizar.py
    ;;
  google-preparar)
    shift; docker compose exec -T mcp-gmail python servers/google_preparar.py \
      --nombre "$(grep -E '^CWP_ORG_NAME=' .env | cut -d= -f2- || echo 'Administración de Fincas')" "$@"
    ;;
  *)
    sed -n '2,14p' "$0"; exit 1
    ;;
esac
