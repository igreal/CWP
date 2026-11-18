import { describe, expect, it } from 'vitest';
import { McpServer } from '../../types/platform';
import { serverMatchesSearch, serverToolCount, serverUnclassifiedCount } from './McpServerSection';

function server(partial: Partial<McpServer> = {}): McpServer {
  return {
    slug: 'sql-core',
    name: 'SQL Core',
    domain: 'Datos',
    host: 'localhost',
    port: 8101,
    path: '/sse',
    tls: false,
    status: 'ok',
    enabled: true,
    simulated: false,
    tools: [
      { id: '1', slug: 'listar', name: 'listar_activos', description: 'Consulta activos', governance: 'read' },
      { id: '2', slug: 'enviar', name: 'enviar_correo', description: 'Manda un email', governance: '' },
    ],
    ...partial,
  };
}

describe('serverMatchesSearch', () => {
  it('acepta vacío y coincide por nombre, host o tool', () => {
    expect(serverMatchesSearch(server(), '')).toBe(true);
    expect(serverMatchesSearch(server(), 'sql')).toBe(true);
    expect(serverMatchesSearch(server(), 'localhost')).toBe(true);
    expect(serverMatchesSearch(server(), 'activos')).toBe(true);
    expect(serverMatchesSearch(server(), 'inexistente')).toBe(false);
  });
});

describe('conteos MCP', () => {
  it('cuenta tools y las sin clasificar', () => {
    const s = server();
    expect(serverToolCount(s)).toBe(2);
    expect(serverUnclassifiedCount(s)).toBe(1);
  });
});
