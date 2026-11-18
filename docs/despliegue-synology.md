# CWP 4.0 en Synology · nostromo2122.synology.me

DS724+ (x86_64, 16 GB) · DSM 7.2 · Container Manager. IA en la nube (Gemini), sin Ollama.
URL: https://kiril.nostromo2122.synology.me → proxy inverso DSM → 127.0.0.1:5179 (nginx de la consola → backend).
Mismo proyecto Docker (`name: cwp`); en el NAS no hay override del ZGX: siempre `./cwp-nas.sh`.

## 1 · Mac: código a GitHub (rama cwp-4.0)
    cd ~/Documents/CWP_4.0
    git switch -c cwp-4.0 && git add -A && git commit -m "CWP 4.0 + despliegue Synology"
    git push -u origin cwp-4.0

## 2 · Mac: paquete de traspaso
Docker Desktop abierto. Doble clic en `preparar-nas.command` → `backups/nas-traspaso-*.tgz`
(BD, ficheros de ciclos/KB, `datos/`, `.env.nas` derivado de `.env.mac`). Contiene secretos: no lo subas a ningún sitio.

## 3 · DSM: preparación
- Centro de paquetes: **Container Manager** y **Git Server** (o `git` vía SynoCommunity).
- Panel de control › Terminal y SNMP: activar **SSH**.
- Carpeta compartida `docker` (si no existe).

## 4 · NAS: clonar e importar
    ssh <usuario>@<IP-NAS>
    sudo -i
    cd /volume1/docker && git clone -b cwp-4.0 https://github.com/igreal/CWP.git cwp
    # (repo privado: usa un token de GitHub como contraseña)
Desde el Mac:  `scp -O backups/nas-traspaso-*.tgz <usuario>@<IP-NAS>:/volume1/docker/cwp/`
En el NAS:

    cd /volume1/docker/cwp && ./cwp-nas.sh importar nas-traspaso-*.tgz
    ./cwp-nas.sh status

Primera build: 10-20 min (frontend + backend + 14 imágenes MCP).

## 5 · DSM: HTTPS
1. Panel de control › Acceso externo › DDNS: `nostromo2122.synology.me` activo.
2. Seguridad › Certificado › Añadir › Let's Encrypt: dominio `nostromo2122.synology.me`, marcar **incluir certificado comodín** (o SAN `kiril.nostromo2122.synology.me`).
3. Portal de inicio de sesión › Avanzado › Proxy inverso › Crear:
   - Origen: HTTPS · `kiril.nostromo2122.synology.me` · 443 · HSTS
   - Destino: HTTP · `localhost` · 5179
   - Encabezado personalizado › Crear › **WebSocket**
   - Configuración avanzada: tiempos de espera de conexión/envío/lectura **330 s**; tamaño máx. de cuerpo ≥ 210 MB si DSM lo ofrece.
4. Certificado › Configuración: asignar el certificado al servicio del proxy `kiril…`.
5. Router: reenviar **443** (TCP) al NAS. No abrir 5179/8003/5433.

## 6 · Operación
    sudo ./cwp-nas.sh status | logs [svc] | backup | actualizar | down
    sudo ./cwp-nas.sh admin-password [email] [clave]
Tarea programada DSM (diaria, root): `/volume1/docker/cwp/cwp-nas.sh backup` + Hyper Backup de `/volume1/docker/cwp/backups`.

## Notas
- `ENVIRONMENT=development` a propósito: `production` exige Redis con TLS y config de Azure/Entra.
  `APP_SECURITY_MODE=production` oculta /docs. Cookies sin `Secure` (HTTPS lo pone DSM).
- Mac y NAS no comparten BD: tras migrar, trabaja en una sola instancia o vuelve a migrar.
- Google OAuth (`google-autorizar`) abre el puerto 8765 local: re-autoriza en el Mac y vuelve a copiar `datos/google`.
- Pendiente: recargar paquetes para que misiones/KB en BD digan CWP.

## Ciclo de cambios (Mac → GitHub → NAS)
1. Mac: desarrollar y probar en local (`./cwp-mac.sh up` / `reconstruir-cwp.command`). La BD del Mac es de pruebas; la buena es la del NAS.
2. Mac: `git add -A && git commit -m "…" && git push` (rama cwp-4.0).
3. NAS: `ssh … ; sudo -i ; cd /volume1/docker/cwp ; nohup ./cwp-nas.sh actualizar > actualizar.log 2>&1 & tail -f actualizar.log`
   (backup → git pull → build en serie con caché → up; las migraciones Alembic se aplican al arrancar el backend).
4. Si algo va mal: `git reset --hard <commit anterior>` + `./cwp-nas.sh up`; si la migración tocó datos, restaurar `backups/cwp-*.sql`.
- Nunca editar código en el NAS (rompe el `git pull --ff-only`). Config solo en `.env.nas` (no versionado).
- Cambios en `.env.nas`: `./cwp-nas.sh up` (recrea contenedores). Cambios en `paquetes/`: son de solo lectura en el backend, basta `up` + recarga del paquete.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[cwp-5.0]]
- [[mac-nube]]
- [[plataforma-saas]]
