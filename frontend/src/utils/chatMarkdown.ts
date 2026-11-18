import { isTableSep, splitTableRow } from '../components/knowledge/knowledgeMdParse';

function unwrapLine(line: string): string {
  return line.replace(/<\/?p\b[^>]*>/gi, '').trim();
}

function tableHtml(headers: string[], rows: string[][]): string {
  const head = headers.map((cell) => `<th>${cell}</th>`).join('');
  const body = rows
    .map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join('')}</tr>`)
    .join('');
  return `<div class="chat-md-table"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function restoreBreaksOutsideTables(html: string): string {
  return html.replace(/(<table[\s\S]*?<\/table>)|(\n)/gi, (_match, table) => table ?? '<br>');
}

function wrapBareTables(html: string): string {
  return html.replace(/<table\b[\s\S]*?<\/table>/gi, (table) => {
    if (html.includes(`<div class="chat-md-table">${table}`)) return table;
    return `<div class="chat-md-table">${table}</div>`;
  });
}

/** Recupera tablas GFM que el conversor dejó como pipes dentro de un `<p>`. */
export function repairMarkdownTablesInHtml(html: string): string {
  if (!html.includes('|')) return html;
  const lines = html.replace(/<br\s*\/?>\s*/gi, '\n').split('\n');
  const out: string[] = [];
  let i = 0;

  while (i < lines.length) {
    const next = lines[i + 1];
    const text = unwrapLine(lines[i]);
    const nextText = next != null ? unwrapLine(next) : '';
    if (text.includes('|') && next != null && isTableSep(nextText)) {
      const headers = splitTableRow(text);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length) {
        const rowText = unwrapLine(lines[i]);
        if (!rowText.includes('|') || isTableSep(rowText)) break;
        rows.push(splitTableRow(rowText));
        i += 1;
      }
      out.push(`</p>${tableHtml(headers, rows)}<p>`);
      continue;
    }
    out.push(lines[i]);
    i += 1;
  }

  return restoreBreaksOutsideTables(out.join('\n')).replace(/<p>\s*<\/p>/gi, '');
}

/** Prepara HTML de burbuja: repara tablas crudas y envuelve `<table>` para scroll. */
export function hydrateChatHtml(html: string): string {
  if (!html) return html;
  return wrapBareTables(repairMarkdownTablesInHtml(html));
}
