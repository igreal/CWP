/**
 * Host MCP Apps: pinta una pantalla `ui://` en un iframe aislado (origen opaco: sandbox sin
 * allow-same-origin) y atiende su JSON-RPC por postMessage. Toda tools/call pasa por el
 * backend de CWP (concesión + gobierno); las escrituras esperan la confirmación del usuario.
 */
import { useEffect, useRef, useState } from 'react';
import { Alert, Box, CircularProgress } from '@mui/material';
import { apiService } from '../../services/api';
import { OpenApp, WorkspaceAction } from '../../types/workspace';
import { MCP_APPS_PROTOCOL_VERSION, buildSrcdoc, isJsonRpc, toCallToolResult } from '../../utils/mcpAppHost';

export function McpAppFrame({
  sessionId,
  app,
  requestConfirmation,
  onSendMessage,
}: {
  sessionId: string;
  app: OpenApp;
  /** Abre el diálogo de confirmación y resuelve con el resultado (o rechaza si el usuario no acepta). */
  requestConfirmation: (action: WorkspaceAction) => Promise<Record<string, unknown>>;
  onSendMessage?: (text: string) => void;
}) {
  const frameRef = useRef<HTMLIFrameElement | null>(null);
  const [srcdoc, setSrcdoc] = useState('');
  const [height, setHeight] = useState(520);
  const [error, setError] = useState('');
  const appRef = useRef(app);
  appRef.current = app;
  const confirmRef = useRef(requestConfirmation);
  confirmRef.current = requestConfirmation;
  const messageRef = useRef(onSendMessage);
  messageRef.current = onSendMessage;

  useEffect(() => {
    let cancelled = false;
    apiService
      .getWorkspaceUiResource(sessionId, app.tool)
      .then((res) => {
        if (!cancelled) setSrcdoc(buildSrcdoc(res.html, res.csp));
      })
      .catch(() => {
        if (!cancelled) setError('No se pudo cargar la pantalla.');
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId, app.tool]);

  useEffect(() => {
    const post = (msg: Record<string, unknown>) => frameRef.current?.contentWindow?.postMessage({ jsonrpc: '2.0', ...msg }, '*');
    const callTool = async (name: string, args: Record<string, unknown>) => {
      const out = await apiService.callWorkspaceTool(sessionId, name, args);
      if (out.status === 'done') return out.result;
      return confirmRef.current(out.action);
    };
    const sendToolData = async () => {
      const current = appRef.current;
      post({ method: 'ui/notifications/tool-input', params: { arguments: current.tool_input } });
      let result = current.tool_result;
      if (!result) {
        try {
          result = await callTool(current.tool, current.tool_input);
        } catch (err) {
          result = { ok: false, error: err instanceof Error ? err.message : 'Error' };
        }
      }
      post({ method: 'ui/notifications/tool-result', params: toCallToolResult(result) });
    };
    const reply = (id: JsonRpcId, result: unknown) => post({ id, result });
    const fail = (id: JsonRpcId, message: string) => post({ id, error: { code: -32000, message } });

    const onMessage = async (ev: MessageEvent) => {
      if (!frameRef.current || ev.source !== frameRef.current.contentWindow || !isJsonRpc(ev.data)) return;
      const { id, method, params = {} } = ev.data;
      if (!method) return;
      try {
        switch (method) {
          case 'ui/initialize':
            reply(id!, {
              protocolVersion: MCP_APPS_PROTOCOL_VERSION,
              hostInfo: { name: 'CWP', version: '10' },
              hostCapabilities: { openLinks: {}, serverTools: {}, logging: {} },
              hostContext: { theme: 'light', displayMode: 'inline', locale: 'es-ES' },
            });
            break;
          case 'ui/notifications/initialized':
            void sendToolData();
            break;
          case 'ui/notifications/size-changed': {
            const h = Number((params as { height?: number }).height);
            if (Number.isFinite(h) && h > 0) setHeight(Math.min(Math.max(h, 200), 4000));
            break;
          }
          case 'tools/call': {
            const p = params as { name?: string; arguments?: Record<string, unknown> };
            const result = await callTool(String(p.name || ''), p.arguments || {});
            reply(id!, toCallToolResult(result));
            break;
          }
          case 'ui/message': {
            const text = (params as { content?: { text?: string } }).content?.text;
            if (text && messageRef.current) {
              messageRef.current(text);
              reply(id!, {});
            } else fail(id!, 'Mensaje no admitido');
            break;
          }
          case 'ui/open-link': {
            const url = String((params as { url?: string }).url || '');
            if (!/^https?:\/\//.test(url)) fail(id!, 'URL no válida');
            else {
              window.open(url, '_blank', 'noopener,noreferrer');
              reply(id!, {});
            }
            break;
          }
          case 'ping':
          case 'ui/update-model-context':
            reply(id!, {});
            break;
          case 'ui/request-display-mode':
            reply(id!, { mode: 'inline' });
            break;
          default:
            if (id !== undefined) post({ id, error: { code: -32601, message: `Método no soportado: ${method}` } });
        }
      } catch (err) {
        if (id !== undefined) fail(id, err instanceof Error ? err.message : 'Error');
      }
    };
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, [sessionId]);

  if (error) return <Alert severity="error" sx={{ m: 1 }}>{error}</Alert>;
  if (!srcdoc) {
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', p: 4 }}>
        <CircularProgress size={20} />
      </Box>
    );
  }
  return (
    <Box
      component="iframe"
      ref={frameRef}
      title={app.title}
      srcDoc={srcdoc}
      sandbox="allow-scripts allow-forms"
      referrerPolicy="no-referrer"
      sx={{ width: '100%', height, border: 0, display: 'block', bgcolor: '#fff' }}
    />
  );
}

type JsonRpcId = number | string;
