import { describe, expect, it } from 'vitest';
import { parseInlines, parseKnowledgeMarkdown, safeMarkdownHref } from './knowledgeMdParse';

describe('parseInlines', () => {
  it('separa negrita, código y texto', () => {
    const parts = parseInlines('Lee `estado.md` y **no** copies L003.');
    expect(parts).toEqual([
      { kind: 'text', text: 'Lee ' },
      { kind: 'code', text: 'estado.md' },
      { kind: 'text', text: ' y ' },
      { kind: 'bold', text: 'no' },
      { kind: 'text', text: ' copies L003.' },
    ]);
  });

  it('solo deja http(s) o rutas relativas', () => {
    expect(safeMarkdownHref('https://cognitionworkers.com/doc')).toBe('https://cognitionworkers.com/doc');
    expect(safeMarkdownHref('./estado.md')).toBe('./estado.md');
    expect(safeMarkdownHref('javascript:alert(1)')).toBeNull();
    expect(safeMarkdownHref('data:text/html,x')).toBeNull();
    expect(safeMarkdownHref('//evil.example/x')).toBeNull();
  });

  it('separa cursiva sin romper la negrita', () => {
    const parts = parseInlines('*Fuente:* el **Excel de trabajo**');
    expect(parts).toEqual([
      { kind: 'italic', text: 'Fuente:' },
      { kind: 'text', text: ' el ' },
      { kind: 'bold', text: 'Excel de trabajo' },
    ]);
  });
});

describe('parseKnowledgeMarkdown', () => {
  it('parsea títulos, listas y tablas', () => {
    const blocks = parseKnowledgeMarkdown(
      [
        '# Título',
        '',
        '- uno',
        '- dos',
        '',
        '| A | B |',
        '|---|---|',
        '| 1 | 2 |',
      ].join('\n'),
    );
    expect(blocks[0]).toMatchObject({ type: 'h', level: 1 });
    expect(blocks[1]).toMatchObject({ type: 'ul' });
    expect(blocks[2]).toMatchObject({ type: 'table' });
    if (blocks[2].type === 'table') {
      expect(blocks[2].headers).toHaveLength(2);
      expect(blocks[2].rows).toHaveLength(1);
    }
  });

  it('parsea una tabla pegada a un título en negrita', () => {
    const blocks = parseKnowledgeMarkdown(
      ['**Usuarios y actividad**', '| A | B |', '|---|---|', '| 1 | 2 |'].join('\n'),
    );
    expect(blocks[0]).toMatchObject({ type: 'h', level: 3 });
    expect(blocks.some((b) => b.type === 'table')).toBe(true);
  });

  it('renderiza el patrón de nota de ciclo: títulos en negrita, listas y cursiva', () => {
    const blocks = parseKnowledgeMarkdown(
      [
        '**Qué ha pasado**',
        '- He comprobado que el **Excel de trabajo** sigue siendo el fichero correcto.',
        '**Estado**',
        '- `reservado_ok`: OK',
        '*Fuente: excel_escribir*',
      ].join('\n'),
    );
    expect(blocks.map((b) => b.type)).toEqual(['h', 'ul', 'h', 'ul', 'p']);
    const last = blocks[4];
    expect(last.type === 'p' && last.inlines[0]).toEqual({ kind: 'italic', text: 'Fuente: excel_escribir' });
  });
});
