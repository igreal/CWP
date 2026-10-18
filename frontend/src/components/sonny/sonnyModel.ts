/**
 * Kiril · Sonny: avatar de matriz de puntos (cabeza, orejas, cuello, cuerpo con corazón).
 *
 * Modelo puro (sin React), portado de la demo «Sonny · Kiril»:
 * - la variante (accesorio, estampado, color) sale de forma determinista de la semilla
 *   (`slug` o `slug#variante`), así el mismo agente es el mismo Sonny en toda la consola;
 * - el «mood» es lo que pasa de verdad (panel de agentes, chat, ciclos, pasos del proceso) y
 *   decide la expresión de la cara y la actividad (animación CSS);
 * - `sonnyPoints` devuelve los puntos de un fotograma.
 */

export const GEO = { w: 32, h: 34, cx: 15.5, headCy: 12.5, eyeY: 12, eyeLX: 10, mouthY: 18, heart: { x: 15.5, y: 30 }, viewBox: '-5 -7 42 46' };
const mirror = (x: number) => GEO.w - 1 - x;

export type Tone = 'ink' | 'soft' | 'red' | 'pink' | 'grey' | 'light' | 'gold';
export type Part = 'head' | 'ear' | 'neck' | 'body' | 'heart' | 'acc' | 'eye' | 'mouth' | 'cheek' | 'fx';
export interface Dot {
  x: number;
  y: number;
  part: Part;
  tone: Tone;
  fx?: Fx;
  /** desfase de la animación (0–1) */
  d?: number;
}

type Glyph = readonly string[];

function parse(rows: Glyph): { w: number; h: number; cells: Array<{ c: number; r: number; tone: Tone }> } {
  const w = Math.max(...rows.map((r) => r.length));
  const cells: Array<{ c: number; r: number; tone: Tone }> = [];
  rows.forEach((row, r) => {
    for (let c = 0; c < row.length; c += 1) {
      const ch = row[c];
      const tone: Tone | null =
        ch === '#' ? 'ink' : ch === 'r' ? 'red' : ch === 'p' ? 'pink' : ch === 'g' ? 'grey' : ch === 'l' ? 'light' : null;
      if (tone) cells.push({ c, r, tone });
    }
  });
  return { w, h: rows.length, cells };
}

function place(rows: Glyph, x: number, y: number, part: Part): Dot[] {
  return parse(rows).cells.map(({ c, r, tone }) => ({ x: x + c, y: y + r, part, tone }));
}

// ───────────── ojos y expresiones ─────────────

const EYES = {
  open: [' ### ', '#####', '#####', '#####', ' ### '],
  small: [' ## ', '####', '####', ' ## '],
  closed: ['#####'],
  happy: ['  #  ', ' # # ', '#   #'],
  big: [' ##### ', '#..####', '#..####', '#######', '#####.#', '#######', ' ##### '],
  ring: [' ### ', '#   #', '# # #', '#   #', ' ### '],
  ringBig: ['  ###  ', ' #   # ', '#     #', '#  #  #', '#     #', ' #   # ', '  ###  '],
  squint: ['##   ', '  ## ', '    #', '  ## ', '##   '],
  calm: ['  ###  ', ' #   # ', '       ', '       ', '#     #', ' ##### '],
  crying: ['   ## ', ' ##   ', '#     ', '      ', '######'],
  nervous: ['   ## ', ' ##   ', '      ', ' ###  ', '##### ', ' ###  '],
  angry: ['#     ', ' ##   ', '   ## ', '  ### ', ' #####', '  ### '],
  focused: ['#### ', '     ', ' ### ', '#   #', '# # #', '#   #', ' ### '],
  sleepy: ['######', '      ', ' #### '],
  flat: ['######', '      ', '   ###'],
  sparkly: [' ### ', '#.###', '#####', '###.#', ' ### '],
  browHappy: [' ### ', '     ', '  #  ', ' # # ', '#   #'],
  winkOpen: [' ###  ', '      ', ' ###  ', '##### ', '##### ', ' ###  '],
  spiral: [' #####', '#     ', '# ### ', '# #  #', '#  ## ', ' #    '],
  off: ['#####'],
  sad: ['   ##', ' ##  ', '     ', '#####', ' ### '],
} as const;

export type Fx = 'sparkle' | 'glint' | 'tear' | 'zzz' | 'think' | 'queue' | 'sweat' | 'question' | 'euro';

interface ExpressionDef {
  label: string;
  eyes: Glyph;
  rightEye?: Glyph;
  blink?: boolean;
  fx?: Fx[];
  cheeks?: boolean;
  heart?: 'big' | 'small';
  mouth?: Glyph;
  dx?: number;
  dy?: number;
  dim?: boolean;
}

export const EXPRESSIONS = {
  neutral: { label: 'Neutral', eyes: EYES.open, blink: true },
  feliz: { label: 'Feliz', eyes: EYES.happy, fx: ['glint'] },
  asombro: { label: 'Asombro', eyes: EYES.big, fx: ['glint'], blink: true },
  amor: { label: 'Amor', eyes: EYES.open, cheeks: true, heart: 'big', mouth: ['# #', ' # '], blink: true },
  calma: { label: 'Calma', eyes: EYES.calm },
  risa: { label: 'Risa', eyes: EYES.squint },
  llanto: { label: 'Llanto', eyes: EYES.crying, fx: ['tear'] },
  nervios: { label: 'Nervios', eyes: EYES.nervous, fx: ['sweat'], blink: true },
  enfado: { label: 'Enfado', eyes: EYES.angry },
  concentrado: { label: 'Concentrado', eyes: EYES.focused, dy: -1 },
  duda: { label: 'Duda', eyes: EYES.open, rightEye: EYES.ring, fx: ['question'], blink: true },
  sorpresa: { label: 'Sorpresa', eyes: EYES.ringBig, rightEye: EYES.small, blink: true },
  sueno: { label: 'Sueño', eyes: EYES.sleepy, fx: ['zzz'] },
  timido: { label: 'Tímido', eyes: EYES.sparkly, cheeks: true, heart: 'big', blink: true },
  gratitud: { label: 'Gratitud', eyes: EYES.browHappy, heart: 'big' },
  guino: { label: 'Guiño', eyes: EYES.winkOpen, rightEye: EYES.browHappy, blink: false },
  mareo: { label: 'Mareo', eyes: EYES.spiral },
  plano: { label: 'Plano', eyes: EYES.flat },
  apagado: { label: 'Apagado', eyes: EYES.off, dim: true },
  celebra: { label: 'Celebra', eyes: EYES.happy, heart: 'big', fx: ['sparkle'] },
  pensando: { label: 'Pensando', eyes: EYES.open, dx: 1, dy: -1, fx: ['think'], blink: true },
  // Estados del panel: trabajando sonríe, disponible en blanco, bloqueado triste.
  sonrie: { label: 'Sonríe', eyes: EYES.happy, mouth: ['#    #', ' #### '] },
  blanco: { label: 'En blanco', eyes: EYES.open },
  triste: { label: 'Triste', eyes: EYES.sad, mouth: [' #### ', '#    #'] },
} satisfies Record<string, ExpressionDef>;

export type SonnyExpression = keyof typeof EXPRESSIONS;
export const SONNY_EXPRESSIONS = Object.keys(EXPRESSIONS) as SonnyExpression[];

// ───────────── variante: accesorio, estampado y color ─────────────

export const ACCESSORIES = ['ninguno', 'antena', 'cascos', 'gafas', 'corona', 'lazo', 'gorra'] as const;
export const PATTERNS = ['liso', 'damero', 'rayas'] as const;
/** Colores de la demo (uno por unidad); `null` = tinta del tema. */
export const TINTS = [null, '#2f5d9e', '#8a4fbf', '#5b6470', '#0f7c86', '#2e7d5b', '#b5651d'] as const;

export type SonnyAccessory = (typeof ACCESSORIES)[number];
export type SonnyPattern = (typeof PATTERNS)[number];
export interface SonnyVariant {
  accessory: SonnyAccessory;
  pattern: SonnyPattern;
  tint?: string | null;
}

/** Semilla de la plataforma (login, cabecera). */
export const PLATFORM_SEED = 'kiril';

export function hash32(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function sonnyVariant(seed: string | null | undefined, override: Partial<SonnyVariant> = {}): SonnyVariant {
  const key = (seed || PLATFORM_SEED).toLowerCase();
  if (key === PLATFORM_SEED) {
    // El Sonny de Kiril: antena con la punta roja, liso, tinta del tema.
    return { accessory: 'antena', pattern: 'liso', tint: null, ...override };
  }
  const h = hash32(key);
  return {
    accessory: ACCESSORIES[h % ACCESSORIES.length],
    pattern: PATTERNS[(h >>> 8) % PATTERNS.length],
    tint: TINTS[(h >>> 16) % TINTS.length],
    ...override,
  };
}

// ───────────── piezas ─────────────

function headDots(): Dot[] {
  const out: Dot[] = [];
  const { cx, headCy } = GEO;
  const [ax, ay, bx, by] = [13.6, 12.2, 11.1, 9.8];
  for (let y = 0; y <= 25; y += 1) {
    for (let x = 0; x < GEO.w; x += 1) {
      const outer = ((x - cx) / ax) ** 2 + ((y - headCy) / ay) ** 2;
      const inner = ((x - cx) / bx) ** 2 + ((y - headCy) / by) ** 2;
      if (outer <= 1 && inner > 1) {
        const d = (Math.atan2(y - headCy, x - cx) + Math.PI) / (2 * Math.PI);
        out.push({ x, y, part: 'head', tone: 'ink', d });
      }
    }
  }
  for (let y = 10; y <= 15; y += 1) {
    for (const x of [0, 1]) out.push({ x, y, part: 'ear', tone: 'ink' }, { x: mirror(x), y, part: 'ear', tone: 'ink' });
  }
  return out;
}

const HEART_SMALL = ['r  r', 'rrrr', ' rr '];
const HEART_BIG = ['rr  rr', 'rrrrrr', 'rrrrrr', ' rrrr ', '  rr  '];

function bodyDots(pattern: SonnyPattern, heart: 'big' | 'small'): Dot[] {
  const glyph = heart === 'big' ? HEART_BIG : HEART_SMALL;
  const { w } = parse(glyph);
  const hearts = place(glyph, 16 - w / 2, heart === 'big' ? 28 : 29, 'heart');
  const taken = new Set(hearts.map((p) => `${p.x},${p.y}`));
  const out: Dot[] = [];
  const add = (x: number, y: number, part: Part) => {
    if (taken.has(`${x},${y}`)) return;
    const soft =
      (pattern === 'damero' && part === 'body' && (x + y) % 2 === 0) || (pattern === 'rayas' && part === 'body' && y % 2 === 1);
    out.push({ x, y, part, tone: soft ? 'soft' : 'ink' });
  };
  for (let y = 25; y <= 26; y += 1) for (let x = 11; x <= 20; x += 1) add(x, y, 'neck');
  for (let x = 8; x <= 23; x += 1) add(x, 27, 'body');
  for (let y = 28; y <= 33; y += 1) for (let x = 7; x <= 24; x += 1) add(x, y, 'body');
  return [...out, ...hearts];
}

function accessoryDots(acc: SonnyAccessory): Dot[] {
  const p = (rows: Glyph, x: number, y: number) => place(rows, x, y, 'acc');
  switch (acc) {
    case 'antena':
      return p([' ## ', '####', ' ## ', '  # ', '  # ', ' #  ', ' #  '], 14, -7).map((d) => (d.y <= -6 ? { ...d, tone: 'red' as Tone } : d));
    case 'cascos': {
      const cups = [...p(['###', '###', '###', '###', '###', '###'], -2, 9), ...p(['###', '###', '###', '###', '###', '###'], 31, 9)];
      const band: Dot[] = [];
      for (let x = 0; x < GEO.w; x += 1) {
        const t = (x - GEO.cx) / 16.5;
        const y = Math.round(12.5 - 13.4 * Math.sqrt(Math.max(0, 1 - t * t)));
        if (y <= 0) band.push({ x, y, part: 'acc', tone: 'ink' });
      }
      const mic = p(['#    ', '#    ', ' #   ', '  ## ', '    r'], -1, 15);
      return [...cups, ...band, ...mic];
    }
    case 'gafas': {
      const lens = ['#########', '#       #', '#       #', '#       #', '#       #', '#       #', '#########'];
      return [...p(lens, 6, 9), ...p(lens, mirror(6) - 8, 9), ...p(['###'], 14, 10).filter((d) => d.x >= 15 && d.x <= 16)];
    }
    case 'corona':
      return p(['#  ##  #', '## ## ##', '########', '#r####r#'], 12, -4);
    case 'lazo':
      return p(['rr   rr', 'rrr rrr', ' rrrrr ', 'rrr rrr', 'rr   rr'], 21, -3);
    case 'gorra':
      return p(['   ###rr###   ', '  ##########  ', ' ############ ', '####################'], 9, -3);
    default:
      return [];
  }
}

function fxDots(fx: Fx): Dot[] {
  const mk = (pts: Array<[number, number]>, tone: Tone = 'ink'): Dot[] =>
    pts.map(([x, y], i) => ({ x, y, part: 'fx', tone, fx, d: i / pts.length }));
  switch (fx) {
    case 'sparkle':
      return mk([[-3, 3], [-1, 1], [34, 2], [32, 0], [35, 5], [-2, 22], [-4, 25], [33, 24], [35, 21], [30, -3], [1, -3]]);
    case 'glint':
      return mk([[29, -2], [31, -3], [32, 1], [0, 24], [-2, 21], [33, 22]]);
    case 'tear':
      return mk([[9, 17], [9, 18], [9, 19], [9, 20], [9, 21], [22, 17], [22, 18], [22, 19], [22, 20], [22, 21]], 'light');
    case 'zzz':
      return mk([[26, -1], [27, -1], [28, -2], [29, -3], [30, -3], [31, -5], [32, -5]], 'grey');
    case 'think':
      return mk([[27, -1], [30, -3], [33, -5]]);
    case 'queue':
      return mk([[29, 31], [29, 28], [29, 25]]);
    case 'sweat':
      return mk([[30, 5], [30, 6], [31, 7], [30, 8]], 'light');
    case 'question':
      return mk([[29, -5], [30, -6], [31, -5], [31, -4], [30, -3], [30, -1]]);
    case 'euro':
      // «€» arriba a la derecha, en amarillo.
      return mk([
        [31, -6], [32, -6], [33, -6], [30, -5], [29, -4], [30, -4], [31, -4], [32, -4],
        [30, -3], [29, -2], [30, -2], [31, -2], [32, -2], [30, -1], [31, 0], [32, 0], [33, 0],
      ], 'gold');
  }
}

function eyeDots(e: ExpressionDef, blinkClosed: boolean): Dot[] {
  const left = blinkClosed && e.blink ? EYES.closed : e.eyes;
  const right = blinkClosed && e.blink ? EYES.closed : e.rightEye;
  const top = (g: Glyph) => GEO.eyeY - Math.floor((g.length - 1) / 2) + (e.dy ?? 0);
  const lx = (g: Glyph) => GEO.eyeLX - Math.floor((parse(g).w - 1) / 2);
  const l = place(left, lx(left), top(left), 'eye');
  let r: Dot[];
  if (right) {
    const w = parse(right).w;
    r = place(right, mirror(lx(right)) - (w - 1), top(right), 'eye');
  } else {
    r = l.map((d) => ({ ...d, x: mirror(d.x) }));
  }
  const dx = e.dx ?? 0;
  return [...l, ...r].map((d) => ({ ...d, x: d.x + dx }));
}

function mouthDots(e: ExpressionDef, talk?: number[]): Dot[] {
  if (talk && talk.length) {
    const out: Dot[] = [];
    const x0 = 16 - Math.floor(talk.length / 2);
    talk.forEach((lv, i) => {
      const h = 1 + Math.max(0, Math.min(3, Math.round(lv)));
      const y0 = GEO.mouthY - Math.floor((h - 1) / 2);
      for (let k = 0; k < h; k += 1) out.push({ x: x0 + i, y: y0 + k, part: 'mouth', tone: 'ink' });
    });
    return out;
  }
  if (!e.mouth) return [];
  const { w } = parse(e.mouth);
  return place(e.mouth, 16 - Math.ceil(w / 2), GEO.mouthY - 1, 'mouth');
}

function cheekDots(): Dot[] {
  return [[6, 16], [7, 16]].flatMap(([x, y]) => [
    { x, y, part: 'cheek' as Part, tone: 'pink' as Tone },
    { x: mirror(x), y, part: 'cheek' as Part, tone: 'pink' as Tone },
  ]);
}

export function sonnyPoints(opts: {
  expression: SonnyExpression;
  variant: SonnyVariant;
  blinkClosed?: boolean;
  talk?: number[];
  extraFx?: Fx[];
}): Dot[] {
  const e: ExpressionDef = EXPRESSIONS[opts.expression];
  const fx = Array.from(new Set([...(e.fx ?? []), ...(opts.extraFx ?? [])]));
  let dots = [
    ...headDots(),
    ...bodyDots(opts.variant.pattern, e.heart ?? 'small'),
    ...accessoryDots(opts.variant.accessory),
    ...eyeDots(e, !!opts.blinkClosed),
    ...mouthDots(e, opts.talk),
    ...(e.cheeks ? cheekDots() : []),
    ...fx.flatMap(fxDots),
  ];
  if (e.dim) dots = dots.map((d) => (d.tone === 'red' ? d : { ...d, tone: 'grey' as Tone }));
  return dots;
}

// ───────────── moods: lo que pasa de verdad ─────────────

export type SonnyActivity = 'idle' | 'working' | 'waiting' | 'queued' | 'off' | 'thinking' | 'talking' | 'celebrate' | 'alert';

interface MoodDef {
  expression: SonnyExpression;
  activity: SonnyActivity;
  label: string;
  interrupts?: boolean;
  fx?: Fx[];
}

export const MOODS = {
  disponible: { expression: 'blanco', activity: 'idle', label: 'Disponible' },
  trabajando: { expression: 'sonrie', activity: 'working', label: 'Trabajando' },
  te_espera: { expression: 'asombro', activity: 'waiting', label: 'Te espera', interrupts: true },
  en_cola: { expression: 'plano', activity: 'queued', label: 'Con trabajo en cola', fx: ['queue'] },
  pausado: { expression: 'apagado', activity: 'off', label: 'Pausado' },
  pensando: { expression: 'pensando', activity: 'thinking', label: 'Pensando' },
  hablando: { expression: 'neutral', activity: 'talking', label: 'Respondiendo' },
  herramienta: { expression: 'sonrie', activity: 'working', label: 'Usando una herramienta' },
  aprobacion: { expression: 'asombro', activity: 'waiting', label: 'Necesita tu aprobación', interrupts: true },
  duda: { expression: 'duda', activity: 'waiting', label: 'Tiene una duda', interrupts: true },
  hecho: { expression: 'feliz', activity: 'idle', label: 'Hecho' },
  terminado: { expression: 'celebra', activity: 'celebrate', label: 'Terminado' },
  aprobado: { expression: 'gratitud', activity: 'idle', label: 'Aprobado' },
  valorado: { expression: 'amor', activity: 'idle', label: 'Valorado' },
  corregido: { expression: 'timido', activity: 'idle', label: 'Corregido por una persona' },
  sin_saldo: { expression: 'plano', activity: 'waiting', label: 'Sin saldo de IA', fx: ['euro'] },
  bloqueado: { expression: 'triste', activity: 'alert', label: 'Bloqueado', interrupts: true },
  retenido: { expression: 'enfado', activity: 'alert', label: 'Retenido por un guardarraíl', interrupts: true },
  fallo: { expression: 'mareo', activity: 'alert', label: 'Ha fallado', interrupts: true },
  caducado: { expression: 'llanto', activity: 'alert', label: 'Caducado sin entregar' },
  sombra: { expression: 'guino', activity: 'idle', label: 'En sombra (revisión humana)' },
  inactivo: { expression: 'sueno', activity: 'off', label: 'Sin actividad' },
  sorpresa: { expression: 'sorpresa', activity: 'idle', label: 'Evento inesperado' },
  // Kiril: consola
  escuchando: { expression: 'feliz', activity: 'idle', label: 'Escuchando' },
  no_mira: { expression: 'calma', activity: 'idle', label: 'No mira' },
} satisfies Record<string, MoodDef>;

export type SonnyMood = keyof typeof MOODS;
export const SONNY_MOODS = Object.keys(MOODS) as SonnyMood[];
export const moodDef = (m: SonnyMood): MoodDef => MOODS[m];

/** Moods de los agentes que se enseñan en la ficha (los de la demo). */
export const AGENT_MOODS: SonnyMood[] = [
  'disponible', 'pensando', 'trabajando', 'hablando', 'te_espera', 'duda', 'en_cola', 'pausado',
  'bloqueado', 'sin_saldo', 'retenido', 'fallo', 'terminado', 'aprobado', 'sombra',
];

/** Estado de un paso en vivo → mood de su agente. */
export function moodForStep(estado: string | null | undefined): SonnyMood {
  return ({ bloqueado: 'bloqueado', en_ejecucion: 'trabajando', pendiente: 'en_cola', hecho: 'hecho' } as Record<string, SonnyMood>)[estado ?? ''] ?? 'disponible';
}

/** Estado del agente (panel de Mi inbox) → mood. */
export function moodForAgent(estado: string | null | undefined): SonnyMood {
  return ({ trabajando: 'trabajando', bloqueado: 'bloqueado', sin_saldo: 'sin_saldo', terminado: 'terminado', esperando_persona: 'te_espera', en_cola: 'en_cola', pausado: 'pausado', disponible: 'disponible' } as Record<string, SonnyMood>)[estado ?? ''] ?? 'disponible';
}

// ───────────── eventos de una conversación → mood ─────────────

export interface MoodState {
  mood: SonnyMood;
  tool?: string;
  until?: number;
}

export type MoodEvent =
  | { type: 'enviado' }
  | { type: 'token' }
  | { type: 'tool_call'; name?: string }
  | { type: 'tool_result'; ok: boolean }
  | { type: 'aprobacion_requerida' }
  | { type: 'aprobacion_resuelta'; aprobada: boolean }
  | { type: 'pregunta' }
  | { type: 'fin' }
  | { type: 'error' }
  | { type: 'reposo' };

export const REST: MoodState = { mood: 'disponible' };

export function moodReducer(state: MoodState, ev: MoodEvent, now = Date.now()): MoodState {
  switch (ev.type) {
    case 'enviado':
      return { mood: 'pensando' };
    case 'token':
      return state.mood === 'hablando' ? state : { mood: 'hablando' };
    case 'tool_call':
      return { mood: 'herramienta', tool: ev.name };
    case 'tool_result':
      return ev.ok ? { mood: 'pensando' } : { mood: 'bloqueado', until: now + 2500 };
    case 'aprobacion_requerida':
      return { mood: 'aprobacion' };
    case 'aprobacion_resuelta':
      return ev.aprobada ? { mood: 'aprobado', until: now + 1800 } : { mood: 'corregido', until: now + 1800 };
    case 'pregunta':
      return { mood: 'duda' };
    case 'fin':
      return { mood: 'hecho', until: now + 2200 };
    case 'error':
      return { mood: 'fallo', until: now + 4000 };
    case 'reposo':
      return state.until && state.until > now ? state : REST;
    default:
      return state;
  }
}
