#!/bin/bash
# CWP 5.0 · Synology DSM 7.2 (Container Manager). Ejecutar con sudo desde la carpeta del repo.
#
#   sudo ./cwp-nas.sh up                     construye y arranca
#   sudo ./cwp-nas.sh down                   para (los datos se conservan)
#   sudo ./cwp-nas.sh status                 contenedores, API e IA
#   sudo ./cwp-nas.sh logs [servicio]        sigue logs (por defecto backend)
#   sudo ./cwp-nas.sh importar <nas-traspaso-*.tgz>   SUSTITUYE BD, ficheros, datos/ y .env.nas
#   sudo ./cwp-nas.sh backup                 copia BD + ficheros en backups/
#   sudo ./cwp-nas.sh actualizar             backup + git pull + reconstrucción
#   sudo ./cwp-nas.sh admin-password [email] [clave]
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE=.env.nas
say()  { printf '· %s\n' "$*"; }
die()  { printf '✖ %s\n' "$*" >&2; exit 1; }
get()  { grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2-; }

if docker compose version >/dev/null 2>&1; then DC=(docker compose); else DC=(docker-compose); fi
dc() { "${DC[@]}" --env-file "$ENV_FILE" -f docker-compose.yml -f docker-compose.nas.yml "$@"; }

check() {
  [ "$(id -u)" = 0 ] || die "Ejecuta con sudo."
  docker info >/dev/null 2>&1 || die "Docker no responde (¿Container Manager instalado y arrancado?)."
  [ -f "$ENV_FILE" ] || die "Falta $ENV_FILE (cópialo de .env.nas.example o usa 'importar')."
}
ensure_datos() {
  mkdir -p datos/google datos/contaplus/empresas datos/contaplus/enlace datos/spider \
           datos/subacuatico/{piezas,credenciales,afiliados/informes,marca,musica} \
           datos/contenidos datos/pbc datos/imagenes backups
}
wait_api() {
  local i; for i in $(seq 1 120); do
    curl -fsS -m 3 "http://127.0.0.1:5179/health" >/dev/null 2>&1 && return 0; sleep 3
  done; return 1
}

build_serie() {  # el NAS (2 núcleos) no aguanta 16 builds en paralelo: de uno en uno
  local s
  for s in mcp-utils mcp-media backend frontend $(dc config --services); do
    say "build $s"; dc build "$s" >/dev/null || die "Falla el build de $s (repite con: dc build $s)"
  done
}
wait_pg() {  # el healthcheck pasa con el servidor temporal del primer init: esperar al definitivo
  local i; for i in $(seq 1 60); do
    dc exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select 1"' >/dev/null 2>&1 && \
      { sleep 3; dc exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select 1"' >/dev/null 2>&1 && return 0; }
    sleep 2
  done; die "Postgres no acepta conexiones."
}
cmd_up() {
  check; ensure_datos
  say "Construyendo (en serie) y arrancando CWP…"
  build_serie
  dc up -d
  wait_api && say "API OK · $(get FRONTEND_BASE_URL)" || die "La API no responde. Mira: sudo ./cwp-nas.sh logs"
}
cmd_status() {
  check; dc ps
  curl -fsS -m 5 http://127.0.0.1:5179/health && echo || echo "API no responde"
  dc exec -T backend python - <<'PY' 2>/dev/null || true
from app.services.llm.foundry_client import ping_llm
r = ping_llm(); print("IA:", "OK" if r.get("ok") else "FALLO", r.get("model"), str(r.get("reply") or r.get("error"))[:200])
PY
}
cmd_backup() {
  check; mkdir -p backups; local b="backups/cwp-$(date +%Y%m%d-%H%M%S)"
  dc exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' > "$b.sql"
  docker run --rm -v cwp_cwp_files:/data/cwp:ro alpine tar czf - -C /data cwp > "$b-ficheros.tgz"
  say "Copia: $b.sql + $b-ficheros.tgz"
}
cmd_importar() {
  local pkg="${1:-}"; [ -f "$pkg" ] || die "Uso: sudo ./cwp-nas.sh importar nas-traspaso-*.tgz"
  [ "$(id -u)" = 0 ] || die "Ejecuta con sudo."
  printf 'Esto SUSTITUYE la BD, ficheros, datos/ y .env.nas de este NAS por %s.\nEscribe IMPORTAR: ' "$pkg"
  local r; read -r r; [ "$r" = "IMPORTAR" ] || die "Cancelado."
  local tmp; tmp=$(mktemp -d); tar xzf "$pkg" -C "$tmp"
  [ -f "$ENV_FILE" ] && cp "$ENV_FILE" "$ENV_FILE.antes-$(date +%s)"
  cp "$tmp/.env.nas" "$ENV_FILE"; chmod 600 "$ENV_FILE"
  tar xzf "$tmp/datos.tgz" -C .
  check; ensure_datos
  dc stop backend frontend >/dev/null 2>&1 || true
  dc up -d --wait postgres redis
  wait_pg
  say "Restaurando base de datos…"
  dc exec -T postgres sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;" -c "DO \$\$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '"'"'cwp_app'"'"') THEN CREATE ROLE cwp_app NOLOGIN NOSUPERUSER NOBYPASSRLS; END IF; END \$\$;"'
  local errs; errs=$(dc exec -T postgres sh -c 'psql -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$tmp/cwp.sql" 2>&1 >/dev/null | grep -c ERROR || true)
  [ "$errs" = "0" ] || say "Aviso: ${errs} errores en la restauración (revisa)."
  cmd_up
  say "Restaurando ficheros…"
  docker run --rm -i -v cwp_cwp_files:/data/cwp alpine sh -c 'rm -rf /data/cwp/* && tar xzf - -C /data' < "$tmp/cwp-ficheros.tgz"
  rm -rf "$tmp"
  dc restart backend >/dev/null; wait_api || die "La API no arranca tras importar."
  say "Importado. Usuarios y contraseñas: los del Mac."
}
cmd_actualizar() {
  check; cmd_backup
  local antes; antes=$(git rev-parse --short HEAD)
  git pull --ff-only || die "git pull falló (¿cambios locales en el NAS? git status)"
  say "Código: $antes → $(git rev-parse --short HEAD)"
  git --no-pager log --oneline "$antes..HEAD" | sed 's/^/    /'
  cmd_up
}
cmd_admin_password() {
  check; local email="${1:-$(get CWP_ADMIN_EMAIL)}" pw="${2:-$(get CWP_ADMIN_PASSWORD)}"
  dc exec -T -e E="$email" -e P="$pw" backend python - <<'PY'
import os
from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.models.user import User
db = SessionLocal(); u = db.query(User).filter(User.email == os.environ["E"]).first()
if not u: raise SystemExit("No existe " + os.environ["E"])
u.hashed_password = get_password_hash(os.environ["P"]); db.commit(); print("Contraseña restablecida:", u.email)
PY
}

case "${1:-}" in
  up) cmd_up ;;
  down) check; dc down ;;
  status) cmd_status ;;
  logs) check; dc logs -f --tail 200 "${2:-backend}" ;;
  backup) cmd_backup ;;
  importar) cmd_importar "${2:-}" ;;
  actualizar) cmd_actualizar ;;
  admin-password) shift; cmd_admin_password "$@" ;;
  *) sed -n 2,11p "$0" ;;
esac
