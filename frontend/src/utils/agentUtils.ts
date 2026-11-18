/** Etiqueta de disparo del agente (sin referencias legacy a Teams). */
export function formatAgentTrigger(config?: Record<string, unknown> | null): string {
  const raw = (config?.schedule as string | undefined)?.trim();
  if (!raw) return 'Bandeja · mensaje entrante';
  return raw
    .replace(/teams\s*\/\s*chat/gi, 'Bandeja · chat')
    .replace(/teams\s*·/gi, 'Bandeja ·')
    .replace(/\bteams\b/gi, 'Bandeja')
    .trim();
}
