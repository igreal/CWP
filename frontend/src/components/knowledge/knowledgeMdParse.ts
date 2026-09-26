export type MdInline =
  | { kind: 'text'; text: string }
  | { kind: 'bold'; text: string }
  | { kind: 'italic'; text: string }
  | { kind: 'code'; text: string }
  | { kind: 'link'; text: string; href: string };

export type MdBlock =
  | { type: 'h'; level: 1 | 2 | 3; inlines: MdInline[] }
  | { type: 'p'; inlines: MdInline[] }
  | { type: 'ul'; items: MdInline[][] }
  | { type: 'ol'; items: MdInline[][] }
  | { type: 'quote'; inlines: MdInline[] }
  | { type: 'code'; text: string }
  | { type: 'table'; headers: MdInline[][]; rows: MdInline[][][] }
  | { type: 'hr' };

/** Solo http(s) o ruta relativa. Bloquea javascript:, data: y protocol-relative. */
export function safeMarkdownHref(href: string): string | null {
  const t = href.trim();
  if (!t || t.startsWith('//')) return null;
  const scheme = t.match(/^([a-zA-Z][a-zA-Z+\-.]*):/);
  if (scheme) return /^(https?)$/i.test(scheme[1]) ? t : null;
  return t;
}

const INLINE_RE = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|\*[^*]+\*)/g;

export function parseInlines(raw: string): MdInline[] {
  const parts: MdInline[] = [];
  let last = 0;
  const src = raw.replace(/\r/g, '');
  for (const match of src.matchAll(INLINE_RE)) {
    const start = match.index ?? 0;
    if (start > last) parts.push({ kind: 'text', text: src.slice(last, start) });
    const token = match[0];
    if (token.startsWith('**')) {
      parts.push({ kind: 'bold', text: token.slice(2, -2) });
    } else if (token.startsWith('`')) {
      parts.push({ kind: 'code', text: token.slice(1, -1) });
    } else if (token.startsWith('[')) {
      const link = token.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      if (link) parts.push({ kind: 'link', text: link[1], href: link[2] });
    } else {
      parts.push({ kind: 'italic', text: token.slice(1, -1) });
    }
    last = start + token.length;
  }
  if (last < src.length) parts.push({ kind: 'text', text: src.slice(last) });
  return parts.length ? parts : [{ kind: 'text', text: '' }];
}

function isFence(line: string): boolean {
  return line.trimStart().startsWith('```');
}

function isHr(line: string): boolean {
  return /^(---|\*\*\*|___)\s*$/.test(line.trim());
}

export function isTableSep(line: string): boolean {
  return /^\s*\|?[\s:|-]+\|\s*[\s:|-]+/.test(line) && line.includes('|');
}

export function splitTableRow(line: string): string[] {
  let t = line.trim();
  if (t.startsWith('|')) t = t.slice(1);
  if (t.endsWith('|')) t = t.slice(0, -1);
  return t.split('|').map((c) => c.trim());
}

function headingLevel(line: string): 1 | 2 | 3 | 0 {
  if (line.startsWith('### ')) return 3;
  if (line.startsWith('## ')) return 2;
  if (line.startsWith('# ')) return 1;
  return 0;
}

export function parseKnowledgeMarkdown(source: string): MdBlock[] {
  const lines = source.replace(/\r/g, '').split('\n');
  const blocks: MdBlock[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (!line.trim()) {
      i += 1;
      continue;
    }

    if (isFence(line)) {
      const buf: string[] = [];
      i += 1;
      while (i < lines.length && !isFence(lines[i])) {
        buf.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      blocks.push({ type: 'code', text: buf.join('\n') });
      continue;
    }

    const h = headingLevel(line);
    if (h) {
      blocks.push({ type: 'h', level: h, inlines: parseInlines(line.slice(h + 1)) });
      i += 1;
      continue;
    }

    const soleBold = line.trim().match(/^\*\*([^*]+)\*\*$/);
    if (soleBold) {
      blocks.push({ type: 'h', level: 3, inlines: parseInlines(soleBold[1]) });
      i += 1;
      continue;
    }

    if (isHr(line)) {
      blocks.push({ type: 'hr' });
      i += 1;
      continue;
    }

    if (line.trimStart().startsWith('> ')) {
      const quoted: string[] = [];
      while (i < lines.length && lines[i].trimStart().startsWith('> ')) {
        quoted.push(lines[i].trimStart().replace(/^>\s?/, ''));
        i += 1;
      }
      blocks.push({ type: 'quote', inlines: parseInlines(quoted.join(' ')) });
      continue;
    }

    if (/^\s*[-*]\s+/.test(line)) {
      const items: MdInline[][] = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        items.push(parseInlines(lines[i].replace(/^\s*[-*]\s+/, '')));
        i += 1;
      }
      blocks.push({ type: 'ul', items });
      continue;
    }

    if (/^\s*\d+\.\s+/.test(line)) {
      const items: MdInline[][] = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(parseInlines(lines[i].replace(/^\s*\d+\.\s+/, '')));
        i += 1;
      }
      blocks.push({ type: 'ol', items });
      continue;
    }

    if (
      line.includes('|') &&
      i + 1 < lines.length &&
      isTableSep(lines[i + 1])
    ) {
      const headers = splitTableRow(line).map(parseInlines);
      i += 2;
      const rows: MdInline[][][] = [];
      while (i < lines.length && lines[i].includes('|') && !isTableSep(lines[i])) {
        rows.push(splitTableRow(lines[i]).map(parseInlines));
        i += 1;
      }
      blocks.push({ type: 'table', headers, rows });
      continue;
    }

    const para: string[] = [line];
    i += 1;
    while (
      i < lines.length &&
      lines[i].trim() &&
      !headingLevel(lines[i]) &&
      !isFence(lines[i]) &&
      !isHr(lines[i]) &&
      !lines[i].trimStart().startsWith('> ') &&
      !/^\s*[-*]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i]) &&
      !(lines[i].includes('|') && i + 1 < lines.length && isTableSep(lines[i + 1]))
    ) {
      para.push(lines[i]);
      i += 1;
    }
    blocks.push({ type: 'p', inlines: parseInlines(para.join(' ')) });
  }

  return blocks;
}
