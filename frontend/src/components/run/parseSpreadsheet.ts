export const SPREADSHEET_PREVIEW_MAX_ROWS = 200;

export type SpreadsheetSheet = {
  name: string;
  headers: string[];
  rows: string[][];
  totalRows: number;
  truncated: boolean;
};

function formatCell(value: unknown): string {
  if (value == null) return '';
  if (value instanceof Date) {
    return Number.isNaN(value.getTime()) ? '' : value.toLocaleDateString('es-ES');
  }
  return String(value);
}

function sheetFromAoa(name: string, aoa: unknown[][], maxRows: number): SpreadsheetSheet {
  const width = aoa.reduce((w, row) => Math.max(w, Array.isArray(row) ? row.length : 0), 0);
  if (width === 0 || aoa.length === 0) {
    return { name, headers: [], rows: [], totalRows: 0, truncated: false };
  }
  const headers = Array.from({ length: width }, (_, i) => {
    const raw = formatCell(aoa[0]?.[i]).trim();
    return raw || `Columna ${i + 1}`;
  });
  const body = aoa.slice(1);
  return {
    name,
    headers,
    rows: body.slice(0, maxRows).map((row) =>
      Array.from({ length: width }, (_, i) => formatCell(Array.isArray(row) ? row[i] : '')),
    ),
    totalRows: body.length,
    truncated: body.length > maxRows,
  };
}

/** Lee un .xlsx/.xls a hojas tabulares. SheetJS solo se carga aquí (preview, no el drawer). */
export async function parseSpreadsheet(
  data: ArrayBuffer | Uint8Array,
  maxRows = SPREADSHEET_PREVIEW_MAX_ROWS,
): Promise<SpreadsheetSheet[]> {
  const XLSX = await import('xlsx');
  const wb = XLSX.read(data, { type: 'array', cellDates: true, raw: false });
  return wb.SheetNames.map((name) => {
    const sheet = wb.Sheets[name];
    const aoa = XLSX.utils.sheet_to_json<(string | number | Date | null)[]>(sheet, {
      header: 1,
      raw: false,
      defval: '',
    });
    return sheetFromAoa(name, aoa, maxRows);
  });
}
