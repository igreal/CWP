export type ActivityStatus = 'running' | 'done' | 'error';

export type ActivityStep = {
  id: string;
  label: string;
  status: ActivityStatus;
};

export type ActivityStreamEvent =
  | { type: 'status'; message: string }
  | { type: 'llm_start'; round: number; message: string }
  | { type: 'tools_planned'; tools: string[]; count: number }
  | { type: 'tool_start'; tool: string; label: string }
  | { type: 'tool_done'; tool: string; ok: boolean };

function isActivityEvent(event: { type: string }): event is ActivityStreamEvent {
  return (
    event.type === 'status' ||
    event.type === 'llm_start' ||
    event.type === 'tools_planned' ||
    event.type === 'tool_start' ||
    event.type === 'tool_done'
  );
}

/** Aplica un evento SSE de progreso (chat o ciclo) a la lista de pasos en vivo. */
export function applyActivityStreamEvent(
  prev: ActivityStep[],
  event: { type: string } & Record<string, unknown>,
): ActivityStep[] {
  if (!isActivityEvent(event)) return prev;

  if (event.type === 'status') {
    const id = 'status-current';
    const existing = prev.find((s) => s.id === id);
    if (existing) {
      return prev.map((s) => (s.id === id ? { ...s, label: event.message, status: 'running' } : s));
    }
    return [...prev, { id, label: event.message, status: 'running' }];
  }

  if (event.type === 'llm_start') {
    const id = `llm-${event.round}`;
    const withoutOldLlm = prev
      .filter((s) => !s.id.startsWith('llm-') || s.status !== 'running')
      .map((s) => (s.id === 'status-current' ? { ...s, status: 'done' as ActivityStatus } : s));
    return [...withoutOldLlm, { id, label: event.message, status: 'running' }];
  }

  if (event.type === 'tools_planned') {
    const withLlmDone = prev.map((s) =>
      s.id.startsWith('llm-') && s.status === 'running' ? { ...s, status: 'done' as ActivityStatus } : s,
    );
    const label = event.count > 1 ? `Consultando ${event.count} fuentes…` : 'Consultando fuentes de datos…';
    const withoutOld = withLlmDone.filter((s) => s.id !== 'tools-planned');
    return [...withoutOld, { id: 'tools-planned', label, status: 'running' }];
  }

  if (event.type === 'tool_start') {
    const withLlmDone = prev.map((s) =>
      (s.id.startsWith('llm-') || s.id === 'tools-planned') && s.status === 'running'
        ? { ...s, status: 'done' as ActivityStatus }
        : s,
    );
    const toolId = `tool-${event.tool}`;
    if (withLlmDone.some((s) => s.id === toolId)) {
      return withLlmDone.map((s) =>
        s.id === toolId ? { ...s, label: event.label, status: 'running' as ActivityStatus } : s,
      );
    }
    return [...withLlmDone, { id: toolId, label: event.label, status: 'running' }];
  }

  return prev.map((s) =>
    s.id === `tool-${event.tool}` ? { ...s, status: (event.ok ? 'done' : 'error') as ActivityStatus } : s,
  );
}
