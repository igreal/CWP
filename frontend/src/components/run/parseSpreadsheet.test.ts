import { describe, expect, it } from 'vitest';
import * as XLSX from 'xlsx';
import { parseSpreadsheet } from './parseSpreadsheet';

function workbookBuffer(sheets: { name: string; rows: unknown[][] }[]): Uint8Array {
  const wb = XLSX.utils.book_new();
  for (const sheet of sheets) {
    XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(sheet.rows), sheet.name);
  }
  return XLSX.write(wb, { type: 'array', bookType: 'xlsx' }) as Uint8Array;
}

describe('parseSpreadsheet', () => {
  it('lee varias hojas y usa la primera fila como cabecera', async () => {
    const data = workbookBuffer([
      {
        name: 'Tubo',
        rows: [
          ['ref', 'importe'],
          ['A-1', 120.5],
          ['A-2', 80],
        ],
      },
      { name: 'Stock', rows: [['sku'], ['X']] },
    ]);
    const sheets = await parseSpreadsheet(data);
    expect(sheets.map((s) => s.name)).toEqual(['Tubo', 'Stock']);
    expect(sheets[0].headers).toEqual(['ref', 'importe']);
    expect(sheets[0].rows).toEqual([
      ['A-1', '120.5'],
      ['A-2', '80'],
    ]);
    expect(sheets[0].totalRows).toBe(2);
    expect(sheets[0].truncated).toBe(false);
    expect(sheets[1].rows).toEqual([['X']]);
  });

  it('recorta el preview y nombra columnas vacías', async () => {
    const body = Array.from({ length: 5 }, (_, i) => [i + 1, `f${i}`]);
    const data = workbookBuffer([{ name: 'Hoja1', rows: [['', ''], ...body] }]);
    const [sheet] = await parseSpreadsheet(data, 3);
    expect(sheet.headers).toEqual(['Columna 1', 'Columna 2']);
    expect(sheet.rows).toHaveLength(3);
    expect(sheet.totalRows).toBe(5);
    expect(sheet.truncated).toBe(true);
  });
});
