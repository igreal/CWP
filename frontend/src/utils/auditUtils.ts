import type { AuditEvent } from '../types/inbox';

export type AuditViewFilter = 'all' | 'chat_errors';

const CHAT_ERROR_CODES = ['CHAT_001', 'CHAT_002', 'CHAT_003', 'CHAT_004'] as const;

/** Fallo del motor conversacional (alineado con backend audit_helpers). */
export function isChatAuditError(event: AuditEvent): boolean {
  if (event.result !== 'Error') return false;
  const action = (event.action || '').toLowerCase();
  const detail = (event.detail || '').toUpperCase();
  if (CHAT_ERROR_CODES.some((code) => detail.includes(code))) return true;
  if (action.includes('motor no disponible')) return true;
  return action.startsWith('consulta');
}

export function countChatAuditErrors(events: AuditEvent[]): number {
  return events.filter(isChatAuditError).length;
}

export function extractChatErrorCode(detail?: string | null): string | null {
  if (!detail) return null;
  const match = detail.match(/CHAT_\d{3}/);
  return match ? match[0] : null;
}
