# Design system Kiril · Aliseda Inmobiliaria

Identidad visual según **Manual de Identidad Visual Corporativa v1.2** (Brickee DS).

## Fuente de verdad

| Archivo | Contenido |
|---------|-----------|
| `designTokens.ts` | Colores, tipografía, espaciado, logos |
| `theme.ts` | Tema MUI + overrides |

## Paleta principal

| Token | HEX | Uso |
|-------|-----|-----|
| Naranja | `#E58C00` | CTAs, enlaces, acentos, cabeceras tabla |
| Ink | `#20242D` | Texto principal, wordmark |
| Pizarra | `#5F6C87` | Texto secundario |
| Crema UI | `#FFF8F1` | Sidebar, fondos de sección |
| Amarillo | `#FFE153` | Selección de texto |

## Tipografía

- **Roboto** — cuerpo y Material UI
- **Plus Jakarta Sans** — UI/títulos (fallback de ES Rebond Grotesque)
- **Fraunces** — display hero login (fallback de New Spirit)

Cuando estén disponibles los WOFF2 oficiales, copiarlos a `public/assets/fonts/` y actualizar `@font-face` en `index.css`.

## Assets

- Logos: `public/assets/logos/`
- Hero login: `public/assets/images/aliseda-login-hero.jpg`

## Variables de entorno

| Variable | Uso |
|----------|-----|
| `VITE_DEMO_MODE=true` | Credenciales demo en login |
| `VITE_APP_VERSION=0.2` | Versión en sidebar |
