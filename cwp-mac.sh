#!/usr/bin/env bash
# CWP · despliegue local en macOS (Apple Silicon) con Ollama y gpt-oss.
#
#   ./cwp-mac.sh up                 prepara Ollama + modelo y arranca CWP
#   ./cwp-mac.sh down               para CWP (datos y modelo se conservan)
#   ./cwp-mac.sh status             contenedores, API, Ollama y modelo
#   ./cwp-mac.sh logs               sigue los logs del backend
#   ./cwp-mac.sh modelo <tag>       cambia de modelo (p. ej. gpt-oss:120b) y lo descarga
#   ./cwp-mac.sh import <copia.tgz> carga una exportación del ZGX (./cwp.sh export)
#   ./cwp-mac.sh borrar             elimina contenedores Y datos de CWP (pide confirmación)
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
      nohup ollama serve >"$HOME/.cwp-ollama.log" 2>&1 &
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

cmd_up() {
  check_host; ensure_env; sync_llm_url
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
  dc up -d backend
  wait_api && check_llm_from_backend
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
  borrar) cmd_borrar ;;
  *)      sed -n '2,12p' "$0"; exit 1 ;;
esac
