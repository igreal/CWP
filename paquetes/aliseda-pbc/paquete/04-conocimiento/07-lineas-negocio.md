---
id: KB-LINEAS-NEGOCIO
tipo: conocimiento-global
nombre: Líneas de negocio y perímetro PBC
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Líneas de negocio y perímetro PBC

## Líneas analizadas (registro `linea=`)

| Línea | Qué cubre | Particularidades PBC |
|---|---|---|
| `reos` | Compraventa de inmuebles (REOs) | Mayor volumen; tramos de importe (<15.000 / 15.000–300.000 / ≥300.000 €); resultado aceptada / pendiente_documentacion / rechazada |
| `npl` | Amortización/venta de préstamos no promotores | Deudores, adquirentes de cartera y pagadores terceros |
| `npl_promotor` | Venta/amortización de préstamos promotores | Idem, vinculado a promoción |
| `alquileres` | Arrendamientos | Perímetro: renta anual ≥120.000 € o mensual ≥10.000 € |
| `excent` | Venta a particulares (canal Excent) | Particulares no profesionales; reserva/arras de terceros |
| `incentivos` | Entrega de incentivos a comerciales/agentes | Beneficiario, medio de pago, trazabilidad de la gestión |
| `posesiones` | Recuperación de posesiones | Toma de conocimiento de ocupación, resolución, screening especial |
| `homologaciones` | APIs, GCIs, proveedores, empleados | Homologación previa y revisión periódica |
| `carteras` | Adquisición de carteras (inmuebles o préstamos) | Screening completo de la cartera al adquirirla |

## Resultados del registro

- `aceptada` · `pendiente_documentacion` · `rechazada`
- Pendiente = bloqueada hasta completar la documentación exigible; no equivale a aceptada.

## Intervinientes habituales

Compradores (PF/PJ), vendedores, deudores, adquirentes de préstamos, inquilinos, agentes e intermediarios inmobiliarios, comerciales, APIs, GCIs, proveedores, empleados en contratación.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/01-empresa|01-empresa]]
- [[SK-ANALIZAR-PROPUESTA]]
- [[SK-HOMOLOGACION-TERCEROS]]
- [[04-tipologias]]
