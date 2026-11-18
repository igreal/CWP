---
id: IMP-01
tipo: documentacion-proyecto
nombre: Puesta en marcha del despacho en CWP
version: 1.0.0
estado: vigente
ambito: HUM-06
---

# Puesta en marcha

## 1. Infraestructura (una vez)

| Paso | Comando (Mac) | Resultado |
|---|---|---|
| Arrancar CWP, Ollama y los MCP | `./cwp-mac.sh up` | Consola en http://127.0.0.1:5179 |
| Contabilidad de demostración | `./cwp-mac.sh contaplus-demo` | 3 empresas (CP-001, CP-002, CP-003) |
| Cargar la organización (borra la anterior) | `./cwp-mac.sh cargar paquetes/fincas` | Organigrama, agentes, skills, MCP, conocimiento, procesos |
| Autorizar Google | `./cwp-mac.sh google-autorizar` | `datos/google/token.json` |
| Crear registro, carpetas y plantillas | `./cwp-mac.sh google-preparar --demo` | `datos/google/recursos.json` |

## 2. Credenciales de Google (una vez)

1. Google Cloud Console → proyecto nuevo «CWP Fincas».
2. APIs y servicios → habilitar **Gmail API, Google Sheets API, Google Docs API, Google Drive API**.
3. Pantalla de consentimiento OAuth → Externo → añadir la cuenta del despacho como usuario de prueba. Mientras la app esté en modo «Prueba», Google caduca el token a los **7 días**: publícala («En producción») para evitarlo (sin verificación basta para uso interno con aviso).
4. Credenciales → ID de cliente OAuth → **Aplicación de escritorio** → descargar JSON → guardar como `datos/google/credentials.json` en la carpeta de CWP.

## 3. ContaPlus real

1. Copia o monta la carpeta de datos de ContaPlus (una subcarpeta por empresa con `SUBCTA.DBF` y `DIARIO.DBF`) en `datos/contaplus/empresas/`.
2. Edita `datos/contaplus/empresas.json`: `{"<código>": {"nombre": "C.P. …", "comunidad": "CP-nnn"}}`.
3. Haz una **importación de prueba** de un lote (`enlace/<empresa>/pendientes/…/SUENLACE.DAT`) en una empresa de pruebas de ContaPlus y comprueba el diario antes del uso real. Si tu versión espera importes en los campos de pesetas, pon `CONTAPLUS_ENLACE_PTA=1` en `.env.mac`.

## 4. Primeros días

- Semana 1: ejecutar a mano DW-01 (clasificar correo) y DW-00 (parte diario) y revisar cada salida.
- Semana 2: DW-02, DW-03 y DW-06 con correos reales; medir borradores aceptados sin cambios.
- Semana 3-4: juntas (DW-04) y contabilidad (DW-05) con doble revisión.
- Activar tareas programadas (`triggers.yaml`) cuando la tasa de aceptación supere el 85 %.

## Notas relacionadas
- [[plataforma-saas]]
- [[paquetes/fincas/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[MCP-CONTAPLUS]]
- [[paquetes/subacuatico-afiliados/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
