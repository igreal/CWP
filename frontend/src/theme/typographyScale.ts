/**
 * Escala tipográfica Kiril — única fuente de tamaños de texto.
 *
 * Base 14px, razón ~1.125–1.25 (pasos enteros, sin medios píxeles).
 * Los componentes deben usar `typeScale.*` o variantes MUI; no inventar px.
 *
 *   micro    11  overline, chips densos, timestamps
 *   caption  12  meta, ayudas, cabeceras de tabla, controles
 *   body     14  texto por defecto
 *   subtitle 16  título de sección / tarjeta
 *   title    18  drawer, diálogo
 *   page     22  título de página
 *   heading  28  KPI / h1 puntual
 *   display  32  auth / hero
 */

export const typeScale = {
  micro: 11,
  caption: 12,
  body: 14,
  subtitle: 16,
  title: 18,
  page: 22,
  heading: 28,
  display: 32,
} as const;

export type TypeScaleToken = keyof typeof typeScale;

export const typeLineHeight = {
  micro: 1.35,
  caption: 1.45,
  body: 1.62,
  subtitle: 1.4,
  title: 1.35,
  page: 1.3,
  heading: 1.25,
  display: 1.2,
  tight: 1.25,
} as const;

/** Estilos listos para `sx` / Typography. */
export const typeRole = {
  micro: { fontSize: typeScale.micro, lineHeight: typeLineHeight.micro },
  caption: { fontSize: typeScale.caption, lineHeight: typeLineHeight.caption },
  body: { fontSize: typeScale.body, lineHeight: typeLineHeight.body },
  subtitle: { fontSize: typeScale.subtitle, lineHeight: typeLineHeight.subtitle },
  title: { fontSize: typeScale.title, lineHeight: typeLineHeight.title },
  page: { fontSize: typeScale.page, lineHeight: typeLineHeight.page },
  heading: { fontSize: typeScale.heading, lineHeight: typeLineHeight.heading },
  display: { fontSize: typeScale.display, lineHeight: typeLineHeight.display },
} as const;

const SCALE_STEPS = Object.values(typeScale);

/** Acerca un px suelto al peldaño más cercano. En empate, elige el mayor. */
export function snapToTypeScale(px: number): TypeScaleToken {
  let best: TypeScaleToken = 'body';
  let bestDist = Number.POSITIVE_INFINITY;
  (Object.keys(typeScale) as TypeScaleToken[]).forEach((token) => {
    const dist = Math.abs(typeScale[token] - px);
    if (dist < bestDist || (dist === bestDist && typeScale[token] > typeScale[best])) {
      best = token;
      bestDist = dist;
    }
  });
  return best;
}

export function typeScalePx(token: TypeScaleToken): number {
  return typeScale[token];
}

export function typeScaleCss(token: TypeScaleToken): `${number}px` {
  return `${typeScale[token]}px`;
}

/** Variables CSS de la escala — inyectar en `:root` vía CssBaseline. */
export const typeScaleCssVars: Record<string, string> = {
  '--kiril-fs-micro': typeScaleCss('micro'),
  '--kiril-fs-caption': typeScaleCss('caption'),
  '--kiril-fs-body': typeScaleCss('body'),
  '--kiril-fs-subtitle': typeScaleCss('subtitle'),
  '--kiril-fs-title': typeScaleCss('title'),
  '--kiril-fs-page': typeScaleCss('page'),
  '--kiril-fs-heading': typeScaleCss('heading'),
  '--kiril-fs-display': typeScaleCss('display'),
  '--kiril-lh-micro': String(typeLineHeight.micro),
  '--kiril-lh-caption': String(typeLineHeight.caption),
  '--kiril-lh-body': String(typeLineHeight.body),
  '--kiril-lh-subtitle': String(typeLineHeight.subtitle),
  '--kiril-lh-title': String(typeLineHeight.title),
  '--kiril-lh-page': String(typeLineHeight.page),
  '--kiril-lh-heading': String(typeLineHeight.heading),
  '--kiril-lh-display': String(typeLineHeight.display),
};

export const TYPE_SCALE_STEPS = SCALE_STEPS;
