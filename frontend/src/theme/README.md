# Design system CWP · línea «Instrumento»

Oscuro OLED, inspirado en el lenguaje de Nothing / Teenage Engineering: la tipografía hace la jerarquía, el color solo codifica estado y el rojo es la única interrupción.

## Fuente de verdad

| Archivo | Contenido |
|---------|-----------|
| `designTokens.ts` | Colores, tipografía, espaciado, logos |
| `theme.ts` | Tema MUI (modo oscuro) + overrides |
| `src/index.css` | Tipografías autoalojadas (@fontsource) y base |

## Paleta

| Token | HEX | Uso |
|-------|-----|-----|
| Fondo | `#000000` | Lienzo, sidebar, cabecera |
| Superficie | `#0B0B0B` / `#111111` | Tarjetas, diálogos |
| Borde | `#1F1F1F` / `#3A3A3A` | Separación (sin sombras) |
| Texto | `#E8E8E8` · `#9A9A9A` · `#6E6E6E` | Primario · secundario · terciario |
| Acción | `#FFFFFF` sobre negro | Botón principal (pill) |
| Rojo | `#D71921` | Interrupción: «te espera», error. Nunca decorativo |
| Estado | `#4FBF72` · `#E3A93B` · `#FF5A5F` | OK · espera · fallo, aplicado al valor |

## Tipografía

- **Space Grotesk** (300/400/500) — cuerpo, títulos.
- **Space Mono** — etiquetas en MAYÚSCULAS, cifras, botones, metadatos.
- **Doto** — matriz de puntos, solo marca y cifras hero.

Pesos: solo Regular y Medium. La jerarquía se expresa con tamaño y espacio.

## Reglas

- Sin degradados, sin sombras, sin cebra en tablas.
- Botones: pill (999px). Tarjetas: radio ≤ 16px.
- Una sola ruptura por pantalla (una cifra grande, un punto rojo).

## Assets

- Logos (SVG de matriz de puntos): `public/assets/logos/cwp-logo.svg`, `cwp-logo-dark.svg`, `cwp-mark.svg`, `favicon.svg`.

## Variables de entorno

| Variable | Uso |
|----------|-----|
| `VITE_DEMO_MODE=true` | Credenciales del superadmin pre-rellenadas en el login |
| `VITE_APP_VERSION` | Versión en la barra lateral |

## Notas relacionadas
- [[cwp-5.0]]
- [[DW-16-control-calidad-visual]]
- [[SK-QA-MARCA]]
- [[04-guia-visual-sintetica]]
