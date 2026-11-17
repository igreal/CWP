# Notas del proyecto

## Entornos

- **Entorno de PRE**: despliegue local del MacBook (Docker Desktop / `./cwp-mac.sh`).
- **Entorno de PRO**: NAS. Tratar con máximo cuidado: antes de reiniciar, reconstruir o borrar recursos, confirmar la acción y preservar datos/volúmenes. Nada de comandos destructivos ni cambios no solicitados en PRO.

## Flujo de trabajo PRE → PRO

- Trabajar siempre en PRE salvo que el usuario pida explícitamente desplegar en PRO.
- PRE y PRO deben estar alineados: al desplegar, llevar el mismo código (misma rama/commit) y la misma configuración funcional.
- En PRO nunca se pierden datos en un despliegue: preservar volúmenes, base de datos, integraciones y datos de empresa. Antes de cualquier despliegue en PRO, hacer backup de BD/datos cuando proceda y no ejecutar `down -v` ni borrados.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[plan-2bajocero]]
- [[despliegue-synology]]
- [[mac-nube]]
