#!/usr/bin/env bash
# CWP · despliegue local en macOS (Apple Silicon) con Ollama y gpt-oss.
#
#   ./cwp-mac.sh up                 prepara Ollama + modelo y arranca CWP
#   ./cwp-mac.sh down               para CWP (datos y modelo se conservan)
#   ./cwp-mac.sh status             contenedores, API, Ollama y modelo
#   ./cwp-mac.sh logs               sigue los logs del backend
#   ./cwp-mac.sh modelo <tag>       cambia de modelo (p. ej. gpt-oss:120b) y lo descarga
#   ./cwp-mac.sh import <copia.tgz> carga una exportación del ZGX (./cwp.sh export)
#   ./cwp-mac.sh cargar [kit] [modo]  sustituye la organización por un paquete (por defecto paquetes/fincas;
#                                   modo plan | ensayo | apply, por defecto apply con copia de seguridad)
#   ./cwp-mac.sh contaplus-demo     genera la contabilidad de demostración (3 comunidades) en datos/contaplus
#   ./cwp-mac.sh google-autorizar   autoriza Gmail, Sheets, Docs y Drive (necesita datos/google/credentials.json)
#   ./cwp-mac.sh google-preparar [--demo]  crea carpetas, registro maestro y plantillas en Google Drive
#   ./cwp-mac.sh admin-password [email] [clave]  restablece la contraseña del admin (por defecto la de .env.mac)
#   ./cwp-mac.sh borrar             elimina contenedores Y datos de CWP (pide confirmación)
#   ./cwp-mac.sh actualizar         copia de seguridad y reconstrucción (aplica las migraciones nuevas)
#
# Requisitos: Docker Desktop (o OrbStack) arrancado. Ollama.app se instala con Homebrew si falta.
set -euo pipefail
cd "$(dirname "$0")"

ENV_FILE=.env.mac
OLLAMA_API=http://127.0.0.1:11434

say()  { printf '· %s\n' "$*"; }
warn() { printf '! %s\n' "$*" >&2; }
die()  { printf '✖ %s\n' "$*" >&2; exit 1; }

# ─── .env.mac ────────────────────────────────────────────────────────────────
get() { grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2-; }

set_kv() {  # set_kv CLAVE valor   (sed -i de macOS no es portable: awk + mv)
  local k="$1" v="$2" tmp
  tmp=$(mktemp)
  awk -v k="$k" -v v="$v" 'BEGIN{d=0} $0 ~ "^"k"=" {print k"="v; d=1; next} {print} END{if(!d) print k"="v}' \
    "$ENV_FILE" > "$tmp" && mv "$tmp" "$ENV_FILE"
}

ram_gb() { echo $(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1073741824 )); }

ensure_env() {
  [ -f "$ENV_FILE" ] && return
  cp .env.mac.example "$ENV_FILE"
  set_kv JWT_SECRET "$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 48)"
  local ram; ram=$(ram_gb)
  if [ "$ram" -ge 96 ]; then set_kv LLM_MODEL gpt-oss:120b; else set_kv LLM_MODEL gpt-oss:20b; fi
  say ".env.mac creado · RAM ${ram} GB → modelo $(get LLM_MODEL)"
  [ "$ram" -lt 24 ] && warn "Con ${ram} GB, gpt-oss:20b (≈14 GB) irá justo. Cierra otras aplicaciones."
  return 0
}

sync_llm_url() {
  if [ "$(get OLLAMA_MODO)" = "docker" ]; then
    set_kv LLM_BASE_URL http://ollama:11434/v1
  else
    set_kv LLM_BASE_URL http://host.docker.internal:11434/v1
  fi
}

dc() {
  local prof=()
  [ "$(get OLLAMA_MODO)" = "docker" ] && prof=(--profile ollama)
  docker compose --env-file "$ENV_FILE" -f docker-compose.yml -f docker-compose.mac.yml ${prof[@]+"${prof[@]}"} "$@"
}

# ─── Comprobaciones ──────────────────────────────────────────────────────────
check_host() {
  [ "$(uname -s)" = "Darwin" ] || warn "Este script está pensado para macOS (detectado $(uname -s))."
  [ "$(uname -m)" = "arm64" ] || warn "Mac Intel: Ollama irá solo con CPU; usa gpt-oss:20b."
  command -v docker >/dev/null || die "Falta Docker. Instala Docker Desktop: https://www.docker.com/products/docker-desktop/"
  docker info >/dev/null 2>&1 || die "Docker no responde. Abre Docker Desktop y espera a que arranque."
}

# ─── Ollama nativo (Ollama.app, GPU Metal) ───────────────────────────────────
ollama_up() { curl -fsS -m 3 "$OLLAMA_API/api/version" >/dev/null 2>&1; }

wait_ollama() {
  local i
  for i in $(seq 1 60); do ollama_up && return 0; sleep 1; done
  return 1
}

ensure_ollama_native() {
  if [ ! -d /Applications/Ollama.app ] && ! command -v ollama >/dev/null; then
    if command -v brew >/dev/null; then
      say "Instalando Ollama con Homebrew…"
      brew install --cask ollama
    else
      die "Falta Ollama. Descárgalo de https://ollama.com/download/mac, ábrelo una vez y repite."
    fi
  fi
  # Parámetros del servidor: la app los lee del entorno de launchd al arrancar.
  local k
  for k in OLLAMA_CONTEXT_LENGTH OLLAMA_KEEP_ALIVE OLLAMA_NUM_PARALLEL; do
    launchctl setenv "$k" "$(get "$k")"
  done
  launchctl setenv OLLAMA_FLASH_ATTENTION 1
  launchctl setenv OLLAMA_MAX_LOADED_MODELS 1
  # Caché KV en 8 bits: la mitad de memoria por token de contexto, sin pérdida apreciable.
  launchctl setenv OLLAMA_KV_CACHE_TYPE "$(kv_cache_type)"
  if [ -d /Applications/Ollama.app ]; then
    if ollama_up; then
      say "Reiniciando Ollama.app para aplicar contexto $(get OLLAMA_CONTEXT_LENGTH)…"
      osascript -e 'tell application "Ollama" to quit' >/dev/null 2>&1 || true
      sleep 3
    fi
    open -a Ollama
  elif ! ollama_up; then
    say "Arrancando «ollama serve» en segundo plano (log: ~/.cwp-ollama.log)…"
    OLLAMA_CONTEXT_LENGTH="$(get OLLAMA_CONTEXT_LENGTH)" OLLAMA_KEEP_ALIVE="$(get OLLAMA_KEEP_ALIVE)" \
    OLLAMA_NUM_PARALLEL="$(get OLLAMA_NUM_PARALLEL)" OLLAMA_FLASH_ATTENTION=1 OLLAMA_MAX_LOADED_MODELS=1 \
    OLLAMA_KV_CACHE_TYPE="$(kv_cache_type)" nohup ollama serve >"$HOME/.cwp-ollama.log" 2>&1 &
  fi
  wait_ollama || die "Ollama no responde en $OLLAMA_API."
  local bin; bin=$(command -v ollama || echo /Applications/Ollama.app/Contents/Resources/ollama)
  local model; model=$(get LLM_MODEL)
  if "$bin" list | awk 'NR>1{print $1}' | grep -qx "$model"; then
    say "Modelo $model ya descargado."
  else
    say "Descargando $model (puede tardar: 20b ≈ 14 GB, 120b ≈ 65 GB)…"
    "$bin" pull "$model"
  fi
}

# ─── Ollama en Docker (solo CPU) ─────────────────────────────────────────────
ensure_ollama_docker() {
  warn "Modo docker: Ollama sin GPU. Asigna a Docker Desktop RAM suficiente (Settings → Resources)."
  dc up -d ollama
  local i
  for i in $(seq 1 60); do dc exec -T ollama ollama list >/dev/null 2>&1 && break; sleep 2; done
  local model; model=$(get LLM_MODEL)
  if dc exec -T ollama ollama list | awk 'NR>1{print $1}' | grep -qx "$model"; then
    say "Modelo $model ya descargado en el contenedor."
  else
    say "Descargando $model en el contenedor…"
    dc exec ollama ollama pull "$model"
  fi
}

kv_cache_type() { local v; v=$(get OLLAMA_KV_CACHE_TYPE || true); echo "${v:-q8_0}"; }

ensure_ollama() {
  if [ "$(get OLLAMA_MODO)" = "docker" ]; then ensure_ollama_docker; else ensure_ollama_native; fi
}

warm_model() {  # carga el modelo en memoria para que la primera respuesta no espere
  local url model
  model=$(get LLM_MODEL)
  if [ "$(get OLLAMA_MODO)" = "docker" ]; then url="http://127.0.0.1:$(get OLLAMA_DOCKER_PORT)"; else url=$OLLAMA_API; fi
  say "Cargando $model en memoria…"
  curl -fsS -m 600 "$url/api/generate" -d "{\"model\":\"$model\",\"prompt\":\"\",\"keep_alive\":-1}" >/dev/null \
    || warn "No se pudo precargar el modelo (se cargará con la primera petición)."
}

# ─── CWP ─────────────────────────────────────────────────────────────────────
wait_api() {
  local port i; port=$(get BACKEND_PORT)
  for i in $(seq 1 90); do
    curl -fsS -m 3 "http://127.0.0.1:${port}/health" >/dev/null 2>&1 && return 0
    sleep 2
  done
  return 1
}

check_llm_from_backend() {
  local model; model=$(get LLM_MODEL)
  if dc exec -T backend curl -fsS -m 5 "$(get LLM_BASE_URL)/models" 2>/dev/null | grep -q "\"$model\""; then
    say "CWP ve a Ollama y el modelo $model."
  else
    warn "El backend no ve $model en $(get LLM_BASE_URL). Revisa ./cwp-mac.sh status."
  fi
}

ensure_datos() { mkdir -p datos/google datos/contaplus/empresas datos/contaplus/enlace; }

cmd_up() {
  check_host; ensure_env; sync_llm_url; ensure_datos
  ensure_ollama
  say "Construyendo y arrancando CWP…"
  dc up --build -d
  wait_api || die "La API no arranca. Mira ./cwp-mac.sh logs"
  check_llm_from_backend
  warm_model
  say "Consola: http://127.0.0.1:$(get FRONTEND_PORT)   (usuario $(get CWP_ADMIN_EMAIL))"
}

cmd_status() {
  ensure_env
  dc ps
  curl -fsS -m 5 "http://127.0.0.1:$(get BACKEND_PORT)/health" && echo || warn "API sin respuesta"
  if [ "$(get OLLAMA_MODO)" != "docker" ]; then
    ollama_up && say "Ollama nativo OK ($(curl -fsS "$OLLAMA_API/api/version"))" || warn "Ollama nativo no responde"
    curl -fsS "$OLLAMA_API/api/ps" 2>/dev/null | grep -o '"name":"[^"]*"' | sed 's/"name":/· en memoria: /' || true
  fi
  check_llm_from_backend
}

cmd_modelo() {
  local tag="${1:-}"; [ -n "$tag" ] || die "Uso: ./cwp-mac.sh modelo gpt-oss:120b"
  ensure_env; set_kv LLM_MODEL "$tag"
  ensure_ollama
  dc up -d --build backend   # el backend pone este modelo como predeterminado del proveedor local
  wait_api && check_llm_from_backend
  warm_model
  say "Modelo activo: $tag. Descargar el anterior liberaría disco: ollama rm <modelo>"
}

cmd_import() {  # ./cwp-mac.sh import backups/cwp-export-AAAAMMDD-HHMMSS
  local base="${1:-}"
  case "$base" in
    *-ficheros.tgz) base="${base%-ficheros.tgz}" ;;
    *.tgz)  # paquete único de ./cwp.sh export
      [ -f "$base" ] || die "No encuentro $base"
      mkdir -p backups && tar xzf "$base" -C backups
      base="backups/$(basename "${base%.tgz}")" ;;
    *) base="${base%.sql}" ;;
  esac
  [ -f "$base.sql" ] || die "No encuentro $base.sql (genéralo en el ZGX con ./cwp.sh export)"
  check_host; ensure_env; sync_llm_url
  printf 'Esto SUSTITUYE la base de datos y los ficheros de CWP en este Mac por %s.\nEscribe IMPORTAR: ' "$base"
  local r; read -r r; [ "$r" = "IMPORTAR" ] || die "Cancelado."
  if [ -f "$base.meta" ]; then
    local org; org=$(grep -E '^CWP_ORG_NAME=' "$base.meta" | cut -d= -f2- || true)
    [ -n "$org" ] && set_kv CWP_ORG_NAME "$org"
  fi
  set_kv CWP_SEED_ORG_DEMO 0
  # Backend parado durante la restauración: nadie toca la base mientras se sustituye.
  dc stop backend frontend >/dev/null 2>&1 || true
  dc up -d --wait postgres redis
  say "Restaurando base de datos…"
  dc exec -T postgres sh -c 'psql -q -v ON_ERROR_STOP=0 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$base.sql" >/dev/null
  dc up -d --build
  wait_api || die "La API no arranca tras importar."
  if [ -f "$base-ficheros.tgz" ]; then
    say "Restaurando ficheros (ciclos y conocimiento)…"
    dc exec -T backend sh -c 'rm -rf /data/cwp/* && tar xzf - -C /data' < "$base-ficheros.tgz"
    dc restart backend >/dev/null
    wait_api || die "La API no arranca tras importar."
  fi
  say "Importado. Organización: $(get CWP_ORG_NAME). Los usuarios y contraseñas son los del ZGX."
}

compose_cmd() {  # la misma invocación que dc(), como texto para cargar_organizacion.sh
  local c="docker compose --env-file $ENV_FILE -f docker-compose.yml -f docker-compose.mac.yml"
  [ "$(get OLLAMA_MODO)" = "docker" ] && c="$c --profile ollama"
  echo "$c"
}

cmd_cargar() {  # ./cwp-mac.sh cargar [kit] [plan|ensayo|apply]
  local kit="${1:-paquetes/fincas}" modo="${2:-apply}"
  ensure_env; ensure_datos
  [ -f "$kit/cwp_load.py" ] || die "No encuentro el kit $kit (carpeta con cwp_load.py y paquete/)"
  if [ "$modo" = "apply" ]; then
    say "Se SUSTITUYE la organización actual (organigrama, procesos, agentes con su historial, skills, MCP"
    say "y conocimiento). Antes se guarda una copia en backups/. Usuarios, roles y auditoría se conservan."
  fi
  local log="carga-$(date +%Y%m%d-%H%M%S).log" yes=0
  if [ "$modo" = "apply" ]; then
    local org; org=$(grep -h -m1 -A1 'tipo: paquete-organizacion' -B1 "$kit"/paquete/README.md 2>/dev/null | grep -m1 '^id:' | cut -d' ' -f2)
    org=${org:-$(grep -rh -B2 'tipo: paquete-organizacion' "$kit/paquete" | grep -m1 '^id:' | cut -d' ' -f2)}
    printf 'Escribe %s para confirmar: ' "$org"
    local r; read -r r; [ "$r" = "$org" ] || die "Cancelado."
    yes=1
  fi
  set +e
  CWP_YES=$yes CWP_COMPOSE="$(compose_cmd)" CWP_ENV_FILE="$ENV_FILE" ./cargar_organizacion.sh "$modo" "$kit" 2>&1 | tee "$log"
  local rc=${PIPESTATUS[0]}
  set -e
  say "Salida guardada en $log"
  [ "$rc" = "0" ] || die "La carga ha fallado (código $rc). Revisa $log"
}

cmd_contaplus_demo() {
  ensure_env; ensure_datos
  dc up -d mcp-contaplus >/dev/null
  dc exec -T mcp-contaplus python servers/contaplus_demo.py "$@"
}

cmd_google_autorizar() {
  ensure_env; ensure_datos
  if [ ! -f datos/google/credentials.json ]; then
    cat >&2 <<'TXT'
✖ Falta datos/google/credentials.json
  1. https://console.cloud.google.com → crea un proyecto (p. ej. «CWP Fincas»).
  2. APIs y servicios → habilita Gmail API, Google Sheets API, Google Docs API y Google Drive API.
  3. Pantalla de consentimiento OAuth → Externo → añade la cuenta del despacho como usuario de prueba
     (o publica la app: en modo «Prueba» Google caduca el token a los 7 días).
  4. Credenciales → Crear credenciales → ID de cliente OAuth → «Aplicación de escritorio» → Descargar JSON.
  5. Guárdalo como datos/google/credentials.json dentro de la carpeta de CWP y repite este comando.
TXT
    exit 1
  fi
  say "Abre en el navegador la URL que aparece, elige la cuenta del despacho y acepta los permisos."
  dc run --rm -p 127.0.0.1:8765:8765 mcp-gmail python servers/google_autorizar.py
  say "Siguiente paso: ./cwp-mac.sh google-preparar --demo"
}

cmd_google_preparar() {
  ensure_env
  dc up -d mcp-gmail >/dev/null
  dc exec -T mcp-gmail python servers/google_preparar.py --nombre "$(get CWP_ORG_NAME)" "$@"
}

cmd_admin_password() {  # ./cwp-mac.sh admin-password [email] [contraseña]
  ensure_env
  local email="${1:-$(get CWP_ADMIN_EMAIL)}" pwd="${2:-$(get CWP_ADMIN_PASSWORD)}"
  wait_api || die "La API no responde. Arranca CWP con ./cwp-mac.sh up y mira ./cwp-mac.sh logs"
  dc exec -T backend python scripts/seed_cwp_demo.py >/dev/null 2>&1 || true   # crea el admin si no existe
  dc exec -T -e CWP_E="$email" -e CWP_P="$pwd" backend python - <<'PY'
import os
from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.models.user import User
email, pwd = os.environ["CWP_E"].strip().lower(), os.environ["CWP_P"]
db = SessionLocal()
users = db.query(User).order_by(User.email).all()
print("Usuarios en CWP:")
for u in users:
    estado = "activo" if u.is_active and not u.disabled_at and not u.deleted_at else "DESACTIVADO"
    print(f"  {u.email:<40} {estado}{' · superadmin' if u.is_superadmin else ''}")
u = db.query(User).filter(User.email == email).first()
if u is None:
    print(f"\n✖ No existe {email}. Usa uno de los emails de la lista: ./cwp-mac.sh admin-password <email> <clave>")
    raise SystemExit(1)
u.hashed_password = get_password_hash(pwd)
u.is_active = True
u.is_verified = True
u.disabled_at = None
u.deleted_at = None
u.password_reset_required = False
db.commit()
print(f"\n✔ Contraseña de {email} restablecida")
PY
  dc exec -T redis sh -c 'redis-cli --scan --pattern "*login*" | xargs -r redis-cli del' >/dev/null 2>&1 || true
  say "Entra en http://127.0.0.1:$(get FRONTEND_PORT) con $email"
}

cmd_actualizar() {  # copia de seguridad + reconstruir (aplica migraciones, p. ej. multiempresa)
  check_host; ensure_env; sync_llm_url; ensure_datos
  mkdir -p backups
  local copia="backups/cwp-$(date +%Y%m%d-%H%M%S)"
  if dc ps --status running postgres 2>/dev/null | grep -q postgres; then
    say "Copia de seguridad en $copia.sql y $copia-ficheros.tgz…"
    dc exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' > "$copia.sql" \
      || die "No se pudo copiar la base de datos; no se actualiza."
    dc exec -T backend tar czf - -C /data cwp > "$copia-ficheros.tgz" 2>/dev/null || warn "Sin copia de ficheros (backend parado)."
  else
    warn "PostgreSQL no está arrancado: se actualiza sin copia previa."
  fi
  ensure_ollama
  say "Reconstruyendo y arrancando (las migraciones se aplican al arrancar)…"
  dc up --build -d
  wait_api || die "La API no arranca. Mira ./cwp-mac.sh logs  (volver atrás: restaura $copia.sql)"
  dc exec -T backend python -m alembic current 2>/dev/null | tail -1 | sed 's/^/  versión de la base de datos: /'
  check_llm_from_backend
  say "Listo. Consola: http://127.0.0.1:$(get FRONTEND_PORT)  · Empresa y suscripción / Plataforma en el menú."
}

cmd_diagnostico() {  # escribe diagnostico.txt para revisarlo
  local f=diagnostico.txt
  set +e +o pipefail   # el diagnóstico sigue aunque falle algún comando
  {
    echo "== $(date) · $(uname -sm) · RAM $(ram_gb) GB"
    echo "== docker"; docker version --format '{{.Server.Version}}' 2>&1; docker info 2>&1 | grep -iE "memory|cpus|error" | head -5
    echo "== .env.mac (sin secretos)"; grep -vE "SECRET|PASSWORD|KEY" "$ENV_FILE" 2>&1 | grep -vE "^#|^$"
    echo "== contenedores"; dc ps -a 2>&1
    echo "== volúmenes"; docker volume ls 2>&1 | grep -iE "cwp|DRIVER"
    echo "== compose"; dc config -q 2>&1 && echo "configuración OK"
    for l in actualizar.log arranque.log; do [ -f "$l" ] && { echo "== $l (final)"; tail -60 "$l"; }; done
    echo "== salud API"; curl -sS -m 5 "http://127.0.0.1:$(get BACKEND_PORT)/health" 2>&1; echo
    echo "== consola"; curl -sS -m 5 -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:$(get FRONTEND_PORT)/" 2>&1
    echo "== login admin"; curl -sS -m 10 -X POST -H 'Content-Type: application/json' \
      -d "{\"email\":\"$(get CWP_ADMIN_EMAIL)\",\"password\":\"$(get CWP_ADMIN_PASSWORD)\"}" \
      "http://127.0.0.1:$(get BACKEND_PORT)/api/auth/login" 2>&1 | head -c 400; echo
    echo "== ollama"; curl -sS -m 5 "$OLLAMA_API/api/version" 2>&1; echo; curl -sS -m 5 "$OLLAMA_API/api/tags" 2>&1 | head -c 400; echo
    for s in backend frontend postgres redis mcp-utils mcp-gmail mcp-sheets mcp-docs mcp-contaplus; do
      echo "== logs $s"; dc logs --tail 60 "$s" 2>&1
    done
    echo "== imágenes"; docker images 2>&1 | grep -iE "cwp|REPOSITORY"
  } > "$f" 2>&1
  say "Escrito $f"
}

cmd_borrar() {
  ensure_env
  printf 'Se borrarán contenedores y datos de CWP (no el modelo de Ollama nativo). Escribe BORRAR: '
  local r; read -r r; [ "$r" = "BORRAR" ] || die "Cancelado."
  dc down -v
}

case "${1:-up}" in
  up)     cmd_up ;;
  down)   ensure_env; dc down ;;
  status) cmd_status ;;
  logs)   ensure_env; dc logs -f backend ;;
  modelo) shift; cmd_modelo "${1:-}" ;;
  import) shift; cmd_import "${1:-}" ;;
  cargar) shift; cmd_cargar "$@" ;;
  admin-password) shift; cmd_admin_password "$@" ;;
  diagnostico) cmd_diagnostico ;;
  actualizar) cmd_actualizar ;;
  contaplus-demo) shift; cmd_contaplus_demo "$@" ;;
  google-autorizar) cmd_google_autorizar ;;
  google-preparar) shift; cmd_google_preparar "$@" ;;
  borrar) cmd_borrar ;;
  *)      sed -n '2,19p' "$0"; exit 1 ;;
esac
