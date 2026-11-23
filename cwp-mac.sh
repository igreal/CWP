#!/usr/bin/env bash
# CWP 3.1 Spider · despliegue en macOS con modelos en la nube (Gemini / Qwen). Sin Ollama.
#
#   ./cwp-mac.sh up                 arranca CWP (la primera vez crea .env.mac y pide la clave de IA)
#   ./cwp-mac.sh down               para CWP (los datos se conservan)
#   ./cwp-mac.sh status             contenedores, API y modelo de IA en uso
#   ./cwp-mac.sh logs               sigue los logs del backend
#   ./cwp-mac.sh clave <gemini|qwen|openrouter> [CLAVE]   guarda la clave y reinicia el backend
#   ./cwp-mac.sh modelo <proveedor:modelo> [reserva]       cambia el modelo por defecto (y el de reserva)
#   ./cwp-mac.sh ia                 modelos disponibles, precios y prueba de conexión
#   ./cwp-mac.sh test-spider        tests de Spider y del conector en la nube, dentro del contenedor
#   ./cwp-mac.sh spider-demo        vuelve a sembrar la campaña de demostración de Spider
#   ./cwp-mac.sh import <copia.tgz> carga una exportación del ZGX (./cwp.sh export)
#   ./cwp-mac.sh cargar [kit] [modo]  sustituye la organización por un paquete (por defecto paquetes/fincas;
#                                   modo plan | ensayo | apply, por defecto apply con copia de seguridad)
#   ./cwp-mac.sh contaplus-demo     genera la contabilidad de demostración (3 comunidades) en datos/contaplus
#   ./cwp-mac.sh google-autorizar   autoriza Gmail, Sheets, Docs y Drive (necesita datos/google/credentials.json)
#   ./cwp-mac.sh google-preparar [--demo]  crea carpetas, registro maestro y plantillas en Google Drive
#   ./cwp-mac.sh subacuatico-preparar [--demo]  hoja BacklogSubacuatico, carpetas y programas de afiliación
#   ./cwp-mac.sh google-autorizar-medios   autoriza YouTube, YouTube Analytics, GA4 y Search Console (Subacuático)
#   ./cwp-mac.sh instagram-autorizar <TOKEN>  guarda el token de Instagram (cuenta profesional)
#   ./cwp-mac.sh instagram-autorizar-fb <TOKEN>  ídem con inicio de sesión unificado (Facebook, apps nuevas)
#   ./cwp-mac.sh tiktok-autorizar   autoriza la cuenta de TikTok (Content Posting API)
#   ./cwp-mac.sh x-autorizar        autoriza la cuenta de X (API v2, OAuth2 + PKCE)
#   ./cwp-mac.sh linkedin-autorizar autoriza el perfil de LinkedIn (OpenID + w_member_social)
#   ./cwp-mac.sh pinterest-autorizar autoriza la cuenta de Pinterest (API v5)
#   ./cwp-mac.sh subacuatico-estado conectores de Subacuático: credenciales y modo de publicación
#   ./cwp-mac.sh admin-password [email] [clave]  restablece la contraseña del admin (por defecto la de .env.mac)
#   ./cwp-mac.sh diagnostico        escribe diagnostico.txt (sin secretos)
#   ./cwp-mac.sh borrar             elimina contenedores Y datos de CWP (pide confirmación)
#   ./cwp-mac.sh actualizar         copia de seguridad y reconstrucción (aplica las migraciones nuevas)
#
# Requisitos: Docker Desktop (o OrbStack) arrancado y una clave de Gemini o de Qwen.
set -euo pipefail
cd "$(dirname "$0")"

ENV_FILE=.env.mac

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

rand() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$1"; }

ensure_env() {
  [ -f "$ENV_FILE" ] || {
    cp .env.mac.example "$ENV_FILE"
    set_kv JWT_SECRET "$(rand 48)"
    set_kv CWP_INTERNAL_TOKEN "$(rand 48)"
    set_kv CWP_SECRETS_KEY "$(rand 48)"
    say ".env.mac creado."
  }
  # .env.mac de versiones anteriores (Ollama): pasa a la nube sin perder el resto.
  if [ "$(get LLM_PROVIDER)" != "cloud" ]; then
    set_kv LLM_PROVIDER cloud
    [ -n "$(get LLM_DEFAULT_REF)" ] || set_kv LLM_DEFAULT_REF gemini:gemini-3.1-flash-lite
    say ".env.mac actualizado a CWP 3.1: IA en la nube (LLM_PROVIDER=cloud)."
  fi
  [ -n "$(get CWP_SECRETS_KEY)" ] || set_kv CWP_SECRETS_KEY "$(rand 48)"
  return 0
}

has_key() { [ -n "$(get GEMINI_API_KEY)$(get QWEN_API_KEY)$(get OPENROUTER_API_KEY)" ]; }

read_secret() {  # read_secret "texto" → variable REPLY sin eco
  printf '%s' "$1"; stty -echo 2>/dev/null || true; read -r REPLY; stty echo 2>/dev/null || true; echo
}

ensure_key() {  # pide una clave la primera vez
  has_key && return 0
  [ -t 0 ] || die "Falta la clave de IA. Usa: ./cwp-mac.sh clave gemini <CLAVE>  (o qwen)"
  say "CWP 3.1 usa modelos en la nube. Necesitas una clave de Gemini o de Qwen:"
  say "  Gemini: https://aistudio.google.com/apikey"
  say "  Qwen:   https://modelstudio.console.alibabacloud.com  (región Singapur → API Key)"
  local prov
  printf '¿Proveedor? [gemini/qwen] (gemini): '; read -r prov; prov=${prov:-gemini}
  read_secret "Clave de $prov: "
  [ -n "$REPLY" ] || die "Sin clave no hay IA. Repite con ./cwp-mac.sh clave $prov"
  save_key "$prov" "$REPLY"
}

key_var() {
  case "$1" in
    gemini) echo GEMINI_API_KEY ;;
    qwen) echo QWEN_API_KEY ;;
    openrouter) echo OPENROUTER_API_KEY ;;
    *) return 1 ;;
  esac
}

ref_has_key() {  # ref_has_key gemini:modelo → 0 si su proveedor tiene clave
  local v; v=$(key_var "${1%%:*}") || return 1
  [ -n "$(get "$v")" ]
}

save_key() {  # save_key gemini|qwen|openrouter CLAVE
  local prov="$1" k="$2" var
  var=$(key_var "$prov") || die "Proveedor desconocido: $prov (gemini, qwen u openrouter)"
  set_kv "$var" "$k"
  # Modelo por defecto de un proveedor sin clave → el barato de este.
  if ! ref_has_key "$(get LLM_DEFAULT_REF)"; then
    case "$prov" in
      gemini) set_kv LLM_DEFAULT_REF gemini:gemini-3.1-flash-lite ;;
      qwen) set_kv LLM_DEFAULT_REF qwen:qwen3.8-flash ;;
    esac
  fi
  # Reserva: otro proveedor con clave (sin otro proveedor no hay reserva útil).
  local def fb; def=$(get LLM_DEFAULT_REF); fb=$(get LLM_FALLBACK_REF)
  if [ -z "$fb" ] || [ "${fb%%:*}" = "${def%%:*}" ] || ! ref_has_key "$fb"; then
    fb=""
    case "${def%%:*}" in
      gemini) ref_has_key qwen:x && fb=qwen:qwen3.8-flash ;;
      *) ref_has_key gemini:x && fb=gemini:gemini-3.1-flash-lite ;;
    esac
    set_kv LLM_FALLBACK_REF "$fb"
  fi
  say "Clave de $prov guardada en .env.mac · modelo $def · reserva ${fb:-ninguna}"
}

dc() {
  docker compose --env-file "$ENV_FILE" -f docker-compose.yml -f docker-compose.mac.yml "$@"
}

# ─── Comprobaciones ──────────────────────────────────────────────────────────
check_host() {
  [ "$(uname -s)" = "Darwin" ] || warn "Este script está pensado para macOS (detectado $(uname -s))."
  command -v docker >/dev/null || die "Falta Docker. Instala Docker Desktop: https://www.docker.com/products/docker-desktop/"
  docker info >/dev/null 2>&1 || die "Docker no responde. Abre Docker Desktop y espera a que arranque."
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

check_llm_from_backend() {  # prueba real contra el modelo por defecto (unos pocos tokens)
  local out
  out=$(dc exec -T backend python - <<'PY' 2>/dev/null
from app.services.llm.foundry_client import ping_llm
r = ping_llm()
print(("OK " if r.get("ok") else "FALLO ") + str(r.get("model")) + " · " + str(r.get("reply") or r.get("error"))[:300])
PY
)
  case "$out" in
    OK*) say "IA en la nube: ${out#OK }" ;;
    *) warn "IA en la nube: ${out:-sin respuesta del backend}. Revisa la clave: ./cwp-mac.sh clave gemini" ;;
  esac
}

ensure_datos() {
  mkdir -p datos/google datos/contaplus/empresas datos/contaplus/enlace datos/spider \
           datos/contenidos datos/pbc datos/imagenes datos/fuentes
  mkdir -p datos/subacuatico/piezas datos/subacuatico/credenciales datos/subacuatico/afiliados/informes \
           datos/subacuatico/marca datos/subacuatico/musica
}

bump_version() {  # incrementa el parche de VERSION antes de compilar: la consola muestra el build
  local f=VERSION v suffix=""
  v=$(cat "$f" 2>/dev/null || echo "10.1.0")
  [[ "$v" == *-* ]] && { suffix="-${v##*-}"; v="${v%%-*}"; }
  local base="${v%.*}" par="${v##*.}"
  [[ "$par" =~ ^[0-9]+$ ]] || { echo "${v}${suffix}" > "$f"; return; }
  echo "${base}.$((par + 1))${suffix}" > "$f"
  say "Versión de build: $(cat "$f")"
}

cmd_up() {
  check_host; ensure_env; ensure_key; ensure_datos
  bump_version
  say "Construyendo y arrancando CWP 6.0…"
  dc up --build -d
  wait_api || die "La API no arranca. Mira ./cwp-mac.sh logs"
  check_llm_from_backend
  say "Consola: http://127.0.0.1:$(get FRONTEND_PORT)   (usuario $(get CWP_ADMIN_EMAIL))"
  [ "$(get CWP_SEED_SPIDER_DEMO)" = "1" ] && say "Spider: Transformación → Descubrimiento (campaña de demostración)"
  return 0
}

cmd_status() {
  ensure_env
  dc ps
  curl -fsS -m 5 "http://127.0.0.1:$(get BACKEND_PORT)/health" && echo || warn "API sin respuesta"
  say "Modelo por defecto: $(get LLM_DEFAULT_REF) · reserva: $(get LLM_FALLBACK_REF)"
  check_llm_from_backend
}

backend_running() { dc ps --status running backend 2>/dev/null | grep -q backend; }

restart_backend() {
  dc up -d backend >/dev/null   # recrea el contenedor con el .env.mac nuevo
  wait_api || die "La API no responde. Mira ./cwp-mac.sh logs"
}

cmd_clave() {  # ./cwp-mac.sh clave gemini [CLAVE]   (sin clave la pide sin mostrarla)
  local prov="${1:-}" k="${2:-}"
  [ -n "$prov" ] || die "Uso: ./cwp-mac.sh clave <gemini|qwen|openrouter> [CLAVE]"
  ensure_env
  if [ -z "$k" ]; then read_secret "Clave de $prov: "; k="$REPLY"; fi
  [ -n "$k" ] || die "Clave vacía."
  save_key "$prov" "$k"
  if backend_running; then restart_backend; check_llm_from_backend; fi
}

cmd_modelo() {  # ./cwp-mac.sh modelo qwen:qwen3.8-flash [gemini:gemini-3.1-flash-lite]
  local ref="${1:-}" fb="${2:-}"
  case "$ref" in *:*) ;; *) die "Uso: ./cwp-mac.sh modelo <proveedor:modelo> [reserva]   (p. ej. gemini:gemini-3.8-flash)" ;; esac
  ensure_env
  ref_has_key "$ref" || die "No hay clave para ${ref%%:*}. Antes: ./cwp-mac.sh clave ${ref%%:*}"
  set_kv LLM_DEFAULT_REF "$ref"
  [ -n "$fb" ] && set_kv LLM_FALLBACK_REF "$fb"
  if backend_running; then restart_backend; check_llm_from_backend; fi   # el backend lo aplica al arrancar
  say "Modelo por defecto: $ref"
}

cmd_ia() {
  ensure_env
  wait_api || die "La API no responde. Arranca CWP con ./cwp-mac.sh up"
  dc exec -T backend python - <<'PY'
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.tenancy import system_scope
from app.services.llm.llm_router import list_providers
print(f"Modo: {settings.llm_provider} · por defecto {settings.LLM_DEFAULT_REF} · reserva {settings.LLM_FALLBACK_REF or '—'}")
with system_scope():
    db = SessionLocal()
    for p in list_providers(db, enabled_only=False):
        estado = "activo" if p.enabled else "desactivado"
        print(f"\n{p.slug:<11} {p.name} · {estado}{' · PREDETERMINADO' if p.is_default else ''}")
        for m in p.models or []:
            pr = (f"{m['input_per_1m']} / {m['output_per_1m']} USD por 1M tokens"
                  if m.get("input_per_1m") is not None else "")
            print(f"    {(p.slug + ':' + m['id']):<36} {pr}")
    db.close()
PY
  check_llm_from_backend
  say "Cambiar: ./cwp-mac.sh modelo <proveedor:modelo> · por agente: ficha del agente → Modelo de IA"
}

cmd_test_spider() {
  ensure_env
  dc exec -T backend pytest tests/test_spider.py tests/test_spider_api.py tests/test_db_types.py tests/test_llm_cloud.py -q
}

cmd_spider_demo() {
  ensure_env
  dc exec -T -e CWP_SEED_SPIDER_DEMO=1 backend python scripts/seed_spider_demo.py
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
  check_host; ensure_env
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
  echo "docker compose --env-file $ENV_FILE -f docker-compose.yml -f docker-compose.mac.yml"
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
  dc build -q mcp-gmail
  dc run --rm -p 127.0.0.1:8765:8765 mcp-gmail python servers/google_autorizar.py
  say "Siguiente paso: ./cwp-mac.sh google-preparar --demo"
}

cmd_google_preparar() {
  ensure_env
  dc up -d mcp-gmail >/dev/null
  dc exec -T mcp-gmail python servers/google_preparar.py --nombre "$(get CWP_ORG_NAME)" "$@"
}

cmd_subacuatico_preparar() {  # hoja BacklogSubacuatico (Sheets) + carpetas + programas de afiliación
  ensure_env; ensure_datos
  [ -f datos/google/token.json ] || die "Primero ./cwp-mac.sh google-autorizar (Sheets y Drive de la cuenta de Subacuático)"
  dc run --rm -v "$PWD/datos/subacuatico:/data/subacuatico" -e SUBACUATICO_DIR=/data/subacuatico \
    mcp-sheets python servers/subacuatico_preparar.py "$@"
}

cmd_google_autorizar_medios() {
  ensure_env; ensure_datos
  [ -f datos/google/credentials.json ] || die "Falta datos/google/credentials.json (ver ./cwp-mac.sh google-autorizar)"
  say "Habilita en Google Cloud: YouTube Data API v3, YouTube Analytics API, Google Analytics Data API y Search Console API."
  say "Abre la URL, elige la cuenta (o la cuenta de marca) del canal de YouTube de Subacuático y acepta."
  dc build -q mcp-youtube
  dc run --rm -p 127.0.0.1:8765:8765 -e GOOGLE_PERFIL=medios mcp-youtube python servers/google_autorizar.py
}

cmd_instagram_autorizar() {
  ensure_env; ensure_datos
  [ -n "${1:-}" ] || die "Uso: ./cwp-mac.sh instagram-autorizar <TOKEN> [--app-secret SECRETO]  (ver servers/meta_autorizar.py)"
  dc run --rm mcp-meta python servers/meta_autorizar.py "$@"
  dc restart mcp-meta >/dev/null
}

cmd_instagram_autorizar_fb() {
  ensure_env; ensure_datos
  [ -n "${1:-}" ] || die "Uso: ./cwp-mac.sh instagram-autorizar-fb <TOKEN> [--usuario subacuatico_web]  (ver servers/meta_autorizar_fb.py)"
  dc run --rm mcp-meta python servers/meta_autorizar_fb.py "$@"
  dc restart mcp-meta >/dev/null
}

cmd_tiktok_autorizar() {
  ensure_env; ensure_datos
  dc run --rm mcp-tiktok python servers/tiktok_autorizar.py
  dc restart mcp-tiktok >/dev/null
}

cmd_x_autorizar() {
  ensure_env; ensure_datos
  dc run --rm mcp-x python servers/x_autorizar.py
  dc restart mcp-x >/dev/null
}

cmd_linkedin_autorizar() {
  ensure_env; ensure_datos
  dc run --rm mcp-linkedin python servers/linkedin_autorizar.py
  dc restart mcp-linkedin >/dev/null
}

cmd_pinterest_autorizar() {
  ensure_env; ensure_datos
  dc run --rm mcp-pinterest python servers/pinterest_autorizar.py
  dc restart mcp-pinterest >/dev/null
}

cmd_subacuatico_estado() {
  ensure_env
  say "Modo de publicación: $(get SUBACUATICO_MODO_PUBLICACION) (vacío = privado)"
  for f in datos/google/token.json datos/google/token-medios.json datos/subacuatico/credenciales/instagram.json \
           datos/subacuatico/credenciales/tiktok.json datos/subacuatico/credenciales/x.json \
           datos/subacuatico/credenciales/linkedin.json datos/subacuatico/credenciales/pinterest.json \
           datos/subacuatico/afiliados/programas.yaml; do
    [ -f "$f" ] && say "✔ $f" || say "✖ falta $f"
  done
  for v in WP_URL WP_USER WP_APP_PASSWORD GA4_PROPERTY_ID GSC_SITE PEXELS_API_KEY TIKTOK_CLIENT_KEY \
           X_CLIENT_ID LINKEDIN_CLIENT_ID PINTEREST_APP_ID GEMINI_API_KEY; do
    [ -n "$(get "$v")" ] && say "✔ $v" || say "✖ $v vacío en $ENV_FILE"
  done
  dc ps mcp-wordpress mcp-youtube mcp-meta mcp-tiktok mcp-x mcp-linkedin mcp-pinterest mcp-analitica mcp-afiliados mcp-media mcp-investigacion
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
  check_host; ensure_env; ensure_datos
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
  say "Reconstruyendo y arrancando (las migraciones se aplican al arrancar)…"
  bump_version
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
    echo "== IA"; echo "por defecto $(get LLM_DEFAULT_REF) · reserva $(get LLM_FALLBACK_REF)"
    for v in GEMINI_API_KEY QWEN_API_KEY OPENROUTER_API_KEY; do [ -n "$(get $v)" ] && echo "$v definida" || echo "$v vacía"; done
    for s in backend frontend postgres redis mcp-utils mcp-gmail mcp-sheets mcp-docs mcp-contaplus mcp-m365 mcp-jira; do
      echo "== logs $s"; dc logs --tail 60 "$s" 2>&1
    done
    echo "== imágenes"; docker images 2>&1 | grep -iE "cwp|REPOSITORY"
  } > "$f" 2>&1
  say "Escrito $f"
}

cmd_borrar() {
  ensure_env
  printf 'Se borrarán contenedores y datos de CWP. Escribe BORRAR: '
  local r; read -r r; [ "$r" = "BORRAR" ] || die "Cancelado."
  dc down -v
}

case "${1:-up}" in
  up)     cmd_up ;;
  down)   ensure_env; dc down ;;
  status) cmd_status ;;
  logs)   ensure_env; dc logs -f backend ;;
  modelo) shift; cmd_modelo "$@" ;;
  clave)  shift; cmd_clave "$@" ;;
  ia)     cmd_ia ;;
  test-spider) cmd_test_spider ;;
  spider-demo) cmd_spider_demo ;;
  import) shift; cmd_import "${1:-}" ;;
  cargar) shift; cmd_cargar "$@" ;;
  indexar)
    shift; ensure_env
    # indexar [empresa] [directorio-del-mac] — con directorio se sube entero
    # a datos/fuentes/<empresa>/<nombre>/ antes de sincronizar.
    if [ -n "${2:-}" ]; then
      [ -d "$2" ] || { echo "No es un directorio: $2"; exit 1; }
      dc cp "$2" backend:/tmp/ || exit 1
      dc exec -T backend python scripts/indexar_fuentes.py --empresa "$1" --desde "/tmp/$(basename "$2")"
    else
      dc exec -T backend python scripts/indexar_fuentes.py ${1:+--empresa "$1"}
    fi ;;
  admin-password) shift; cmd_admin_password "$@" ;;
  diagnostico) cmd_diagnostico ;;
  actualizar) cmd_actualizar ;;
  contaplus-demo) shift; cmd_contaplus_demo "$@" ;;
  google-autorizar) cmd_google_autorizar ;;
  google-preparar) shift; cmd_google_preparar "$@" ;;
  subacuatico-preparar) shift; cmd_subacuatico_preparar "$@" ;;
  google-autorizar-medios) cmd_google_autorizar_medios ;;
  instagram-autorizar) shift; cmd_instagram_autorizar "$@" ;;
  instagram-autorizar-fb) shift; cmd_instagram_autorizar_fb "$@" ;;
  tiktok-autorizar) cmd_tiktok_autorizar ;;
  x-autorizar) cmd_x_autorizar ;;
  linkedin-autorizar) cmd_linkedin_autorizar ;;
  pinterest-autorizar) cmd_pinterest_autorizar ;;
  subacuatico-estado) cmd_subacuatico_estado ;;
  borrar) cmd_borrar ;;
  *)      sed -n '2,24p' "$0"; exit 1 ;;
esac
