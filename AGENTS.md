# Notas del proyecto

## Entornos

- **Entorno de PRE**: despliegue local del MacBook (Docker Desktop / `./cwp-mac.sh`).
- **Entorno de PRO**: NAS. Tratar con máximo cuidado: antes de reiniciar, reconstruir o borrar recursos, confirmar la acción y preservar datos/volúmenes. Nada de comandos destructivos ni cambios no solicitados en PRO.

## Versionado

- Antes de **cada compilación/build**, incrementar el parche del fichero `VERSION` (raíz). El backend lo copia a `/app/VERSION` y lo sirve en `/health`; el label de la home (`vX.Y.Z`) lo lee de ahí.
- `./cwp-mac.sh up|update` ya hace el bump automáticamente (`bump_version`); si se compila con `docker compose build` directo, subir `VERSION` a mano primero.
- Sufijos tipo `-dev` se conservan: `10.1.0-dev` → `10.1.1-dev`.

## Flujo de trabajo PRE → PRO

- Trabajar siempre en PRE salvo que el usuario pida explícitamente desplegar en PRO.
- PRE y PRO deben estar alineados: al desplegar, llevar el mismo código (misma rama/commit) y la misma configuración funcional.
- En PRO nunca se pierden datos en un despliegue: preservar volúmenes, base de datos, integraciones y datos de empresa. Antes de cualquier despliegue en PRO, hacer backup de BD/datos cuando proceda y no ejecutar `down -v` ni borrados.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[plan-2bajocero]]
- [[despliegue-synology]]
- [[mac-nube]]
