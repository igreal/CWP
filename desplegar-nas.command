#!/bin/bash
# Kiril (CWP 5.0) · despliega en el Synology los cambios hechos en el Mac.
#
#   1. Comprueba que estás en la rama cwp-5.0 y enseña los cambios.
#   2. Hace commit (te pide el mensaje; Intro = «Despliegue AAAA-MM-DD HH:MM») y push a GitHub.
#   3. Por SSH, en el NAS: cambia a la rama cwp-5.0 si hace falta y sudo ./cwp-nas.sh actualizar
#      (backup + git pull + build + arranque de backend, worker 24/7 y frontend).
#      Se ejecuta con nohup: si se corta el SSH, la actualización sigue. El log queda en
#      /volume1/docker/cwp/actualizar.log
#   4. Comprueba https://<dominio>/health.
#
# Uso:  doble clic, o  ./desplegar-nas.command ["mensaje de commit"]
# Config (se pide la primera vez y se guarda en .env.despliegue, fuera de git):
#   NAS_SSH=usuario@ip-o-host   NAS_PUERTO=22   NAS_DIR=/volume1/docker/cwp
#   NAS_DOMINIO=kiril.nostromo2122.synology.me
#   GITHUB_TOKEN=github_pat_…   (opcional; para el git pull del NAS si el repo es privado)
# Los datos (datos/, .env.nas, BD) NO se tocan: solo viaja el código.
set -euo pipefail
cd "$(dirname "$0")"
RAMA=cwp-5.0
CONF=.env.despliegue

say()  { printf '\033[1;34m·\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m✔\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m✖\033[0m %s\n' "$*"; echo; read -r -p "Pulsa Intro para cerrar…" _ || true; exit 1; }

# ── Configuración ──────────────────────────────────────────────────────────────
[ -f "$CONF" ] && . "$CONF"
if [ -z "${NAS_SSH:-}" ]; then
  read -r -p "Usuario e IP/host SSH del NAS (p. ej. israel@192.168.1.50): " NAS_SSH
  read -r -p "Puerto SSH [22]: " NAS_PUERTO
  NAS_PUERTO=${NAS_PUERTO:-22}
  printf 'NAS_SSH=%s\nNAS_PUERTO=%s\nNAS_DIR=/volume1/docker/cwp\nNAS_DOMINIO=kiril.nostromo2122.synology.me\n' \
    "$NAS_SSH" "$NAS_PUERTO" > "$CONF"
  chmod 600 "$CONF"; ok "Guardado en $CONF"
fi
NAS_PUERTO=${NAS_PUERTO:-22}
NAS_DIR=${NAS_DIR:-/volume1/docker/cwp}
NAS_DOMINIO=${NAS_DOMINIO:-kiril.nostromo2122.synology.me}
SSH=(ssh -p "$NAS_PUERTO" -o ServerAliveInterval=30)

# ── 1. Git local ───────────────────────────────────────────────────────────────
command -v git >/dev/null || die "Falta git."
[ "$(git branch --show-current)" = "$RAMA" ] || die "Estás en la rama $(git branch --show-current); cambia a $RAMA."
# Restos de bloqueos de git (p. ej. de herramientas que no pueden borrar)
[ -f .git/index.lock ] && { say "Quitando .git/index.lock huérfano"; rm -f .git/index.lock; }

if [ -n "$(git status --porcelain)" ]; then
  say "Cambios a desplegar:"
  git status --short | sed 's/^/    /'
  # Nunca subir secretos ni datos aunque alguien toque el .gitignore
  if git status --porcelain | awk '{print $2}' | grep -Eq '^(\.env\.(mac|nas|despliegue)$|datos/|backups/)'; then
    die "Hay secretos o datos en los cambios (.env.*, datos/, backups/). Revisa el .gitignore."
  fi
  MSG="${1:-}"
  [ -z "$MSG" ] && read -r -p "Mensaje del commit [Despliegue $(date '+%Y-%m-%d %H:%M')]: " MSG
  MSG=${MSG:-"Despliegue $(date '+%Y-%m-%d %H:%M')"}
  git add -A
  git commit -q -m "$MSG"
  ok "Commit $(git rev-parse --short HEAD): $MSG"
else
  say "Sin cambios locales; se despliega $(git rev-parse --short HEAD)."
fi

say "Subiendo a GitHub ($RAMA)…"
git push -q origin "$RAMA" || die "git push falló."
ok "GitHub al día."

# ── 2. NAS ─────────────────────────────────────────────────────────────────────
say "Conectando con $NAS_SSH (te pedirá la contraseña de sudo del NAS)…"
# Token de GitHub (repo privado): se copia por stdin a un fichero 600 del usuario y root lo pasa a
# su ~/.git-credentials (credential.helper store). Nunca va en la línea de comandos ni en git.
CRED_PREP=""
if [ -n "${GITHUB_TOKEN:-}" ]; then
  say "Enviando el token de GitHub al NAS…"
  printf 'https://x-access-token:%s@github.com\n' "$GITHUB_TOKEN" \
    | "${SSH[@]}" "$NAS_SSH" 'umask 077; cat > "$HOME/.cwp-gh-cred"' || die "No se pudo copiar el token al NAS."
  NAS_HOME=$("${SSH[@]}" "$NAS_SSH" 'printf %s "$HOME"')
  CRED_PREP="git config --global credential.helper store && cat $NAS_HOME/.cwp-gh-cred > ~/.git-credentials && chmod 600 ~/.git-credentials && rm -f $NAS_HOME/.cwp-gh-cred && git config --global --add safe.directory $NAS_DIR && "
fi

# sudo -i: entorno de root completo (PATH con /usr/local/bin → docker), como en la guía de DSM.
# El propio root lanza la actualización en segundo plano (nohup): si se corta el SSH, sigue.
"${SSH[@]}" -t "$NAS_SSH" "cd '$NAS_DIR' || exit 1
  sudo -i sh -c '${CRED_PREP}cd $NAS_DIR && git fetch -q origin $RAMA && (git switch -q $RAMA 2>/dev/null || git switch -q -c $RAMA --track origin/$RAMA) && rm -f actualizar.log && (nohup sh -c \"./cwp-nas.sh actualizar; echo __FIN__ \\\$?\" > actualizar.log 2>&1 &)' || exit 1
  sleep 2
  tail -n +1 -F actualizar.log 2>/dev/null & TP=\$!
  while ! grep -q '^__FIN__' actualizar.log 2>/dev/null; do sleep 3; done
  sleep 1; kill \$TP 2>/dev/null
  grep -q '^__FIN__ 0' actualizar.log" \
  || {
    echo; say "Últimas líneas del log del NAS:"
    "${SSH[@]}" "$NAS_SSH" "tail -40 '$NAS_DIR/actualizar.log' 2>/dev/null" | sed 's/^/    /' || true
    die "La actualización en el NAS ha fallado. Log completo: $NAS_DIR/actualizar.log"
  }

# ── 3. Comprobación ────────────────────────────────────────────────────────────
say "Comprobando https://$NAS_DOMINIO/health …"
for _ in 1 2 3 4 5 6; do
  if curl -fsS -m 5 "https://$NAS_DOMINIO/health" >/dev/null 2>&1; then
    ok "Kiril en el NAS actualizado a $(git rev-parse --short HEAD) · https://$NAS_DOMINIO"
    echo; read -r -p "Pulsa Intro para cerrar…" _ || true; exit 0
  fi
  sleep 5
done
die "El NAS ha terminado, pero https://$NAS_DOMINIO/health no responde (¿proxy inverso de DSM?)."
