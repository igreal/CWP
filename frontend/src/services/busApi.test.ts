import { describe, expect, it } from 'vitest';
import { noticeHref, sinceLabel } from './busApi';

describe('busApi · utilidades de la bandeja', () => {
  it('enlaza cada aviso con su pantalla', () => {
    expect(noticeHref({ tipo: 'ciclo', id: 'r1' })).toBe('/app/inbox/runs/r1');
    expect(noticeHref({ tipo: 'consulta', id: 's1' })).toBe('/app/inbox/chats/s1');
    expect(noticeHref({ tipo: 'expediente', id: 'c1' })).toBe('/app/expedientes/c1');
    expect(noticeHref({ tipo: 'mensaje', id: 'm1' })).toBe('/app/mensajeria?m=m1');
    expect(noticeHref(null)).toBeNull();
  });

  it('muestra tiempos pasados y futuros', () => {
    const now = Date.now();
    expect(sinceLabel(new Date(now - 30_000).toISOString())).toBe('ahora');
    expect(sinceLabel(new Date(now - 10 * 60_000).toISOString())).toBe('hace 10 min');
    expect(sinceLabel(new Date(now + 3 * 3600_000).toISOString())).toBe('en 3 h');
    expect(sinceLabel(null)).toBe('—');
  });
});
