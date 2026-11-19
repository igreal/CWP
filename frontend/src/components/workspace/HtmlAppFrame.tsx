/**
 * Composición HTML viva (artefacto html / app de departamento):
 * - El documento corre en un iframe aislado (sandbox sin same-origin).
 * - Se inyecta `window.cwp.callTool(tool, args)`: puente postMessage hacia el backend
 *   de CWP. En el lienzo usa las concesiones de la sesión (agente ∩ rol); como app de
 *   departamento standalone (`appId`) se resuelven solo por el rol de quien la abre.
 *   Las escrituras esperan la confirmación del usuario igual que el resto del lienzo.
 */
import { useEffect, useRef } from 'react';
import { Box } from '@mui/material';
import { apiService } from '../../services/api';
import { WorkspaceAction } from '../../types/workspace';

const BRIDGE_JS = `
window.cwp = {
  callTool: function (name, args) {
    return new Promise(function (resolve, reject) {
      var id = 'cwp-' + Math.random().toString(36).slice(2) + Date.now().toString(36);
      var onMsg = function (ev) {
        var d = ev.data;
        if (!d || d.__cwpReply !== id) return;
        window.removeEventListener('message', onMsg);
        if (d.error) reject(new Error(d.error)); else resolve(d.result);
      };
      window.addEventListener('message', onMsg);
      window.parent.postMessage({ __cwpCall: id, tool: name, args: args || {} }, '*');
    });
  }
};
`;

export function injectCwpBridge(html: string): string {
  const script = `<script>${BRIDGE_JS}</script>`;
  const head = /<head[^>]*>/i.exec(html);
  if (head) return html.slice(0, head.index + head[0].length) + script + html.slice(head.index + head[0].length);
  const doctype = /^\s*<!doctype[^>]*>/i.exec(html);
  if (doctype) return doctype[0] + script + html.slice(doctype[0].length);
  return script + html;
}

export function HtmlAppFrame({
  sessionId,
  appId,
  html,
  title,
  requestConfirmation,
}: {
  /** Chat: llamadas por las concesiones de la sesión. */
  sessionId?: string;
  /** App standalone: llamadas por el rol de quien la abre (sin agente). */
  appId?: string;
  html: string;
  title: string;
  /** Abre el diálogo de confirmación y resuelve con el resultado (o rechaza si el usuario no acepta). */
  requestConfirmation: (action: WorkspaceAction) => Promise<Record<string, unknown>>;
}) {
  const frameRef = useRef<HTMLIFrameElement | null>(null);
  const confirmRef = useRef(requestConfirmation);
  confirmRef.current = requestConfirmation;

  useEffect(() => {
    const post = (msg: Record<string, unknown>) => frameRef.current?.contentWindow?.postMessage(msg, '*');
    const onMessage = async (ev: MessageEvent) => {
      if (!frameRef.current || ev.source !== frameRef.current.contentWindow) return;
      const d = ev.data as { __cwpCall?: string; tool?: string; args?: Record<string, unknown> };
      if (!d || typeof d.__cwpCall !== 'string' || !d.tool) return;
      try {
        const out = appId
          ? await apiService.callAppTool(appId, d.tool, d.args || {})
          : await apiService.callWorkspaceTool(sessionId as string, d.tool, d.args || {});
        const result = out.status === 'done' ? out.result : await confirmRef.current(out.action);
        post({ __cwpReply: d.__cwpCall, result });
      } catch (err) {
        post({ __cwpReply: d.__cwpCall, error: err instanceof Error ? err.message : 'Error' });
      }
    };
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, [sessionId, appId]);

  return (
    <Box
      component="iframe"
      ref={frameRef}
      title={title}
      sandbox="allow-scripts allow-forms"
      referrerPolicy="no-referrer"
      srcDoc={injectCwpBridge(html)}
      sx={{ flex: 1, minHeight: 420, border: 0, m: 1.5, bgcolor: '#fff', borderRadius: 1 }}
    />
  );
}
