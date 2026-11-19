import { describe, expect, it } from 'vitest';
import { buildCsp, buildSrcdoc, toCallToolResult } from './mcpAppHost';

describe('mcpAppHost', () => {
  it('inyecta la CSP al principio del head', () => {
    const doc = buildSrcdoc('<html><head><title>x</title></head><body><script>1</script></body></html>');
    expect(doc.indexOf('Content-Security-Policy')).toBeLessThan(doc.indexOf('<title>'));
    expect(doc).toContain("connect-src 'none'");
  });

  it('envuelve fragmentos sin head', () => {
    expect(buildSrcdoc('<p>hola</p>')).toMatch(/^<!doctype html><html><head><meta http-equiv="Content-Security-Policy"/);
  });

  it('solo acepta orígenes https concretos en ui.csp', () => {
    const csp = buildCsp({ connectDomains: ['https://api.example.com', "'unsafe-eval'", 'http://x.com', '*'] });
    expect(csp).toContain('connect-src https://api.example.com');
    expect(csp).not.toContain('unsafe-eval');
    expect(csp).not.toContain('http://x.com');
  });

  it('traduce errores del conector a isError', () => {
    expect(toCallToolResult({ ok: true, data: { ok: false, error: 'x' } }).isError).toBe(true);
    const ok = toCallToolResult({ ok: true, data: { entradas: [] } });
    expect(ok.isError).toBe(false);
    expect(ok.structuredContent).toEqual({ ok: true, data: { entradas: [] } });
  });
});
