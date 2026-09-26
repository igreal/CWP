import { describe, expect, it } from 'vitest';
import { hydrateChatHtml, repairMarkdownTablesInHtml } from './chatMarkdown';

const leftoverTableHtml =
  '<p><strong>Usuarios y actividad</strong><br>\n' +
  '| Métrica | Actual | Anterior | Variación |<br>\n' +
  '|---|---|---|---|<br>\n' +
  '| Shares de captura | 235 | 66 | +256.1% |<br>\n' +
  '| Feed (impresiones) | 146,647 | 95,319 | +53.8% |</p>';

describe('repairMarkdownTablesInHtml', () => {
  it('convierte pipes pegados a un título en negrita en una tabla', () => {
    const html = repairMarkdownTablesInHtml(leftoverTableHtml);
    expect(html).toContain('<table>');
    expect(html).toContain('<th>Métrica</th>');
    expect(html).toContain('<td>Shares de captura</td>');
    expect(html).toContain('+256.1%');
    expect(html).not.toContain('|---|');
    expect(html).toContain('<strong>Usuarios y actividad</strong>');
  });

  it('deja HTML sin pipes igual', () => {
    const src = '<p><strong>Hola</strong></p>';
    expect(repairMarkdownTablesInHtml(src)).toBe(src);
  });
});

describe('hydrateChatHtml', () => {
  it('envuelve tablas ya convertidas para scroll horizontal', () => {
    const html = hydrateChatHtml('<p>x</p><table><tr><td>1</td></tr></table>');
    expect(html).toContain('class="chat-md-table"');
    expect(html).toContain('<table>');
  });

  it('no duplica el wrapper', () => {
    const once = hydrateChatHtml('<table><tr><td>1</td></tr></table>');
    const twice = hydrateChatHtml(once);
    expect(twice.match(/chat-md-table/g)).toHaveLength(1);
  });
});
