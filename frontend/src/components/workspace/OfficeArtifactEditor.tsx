/**
 * Artefactos Office (CWP10 · F2) en ONLYOFFICE Docs Community: docx/xlsx/pptx con fidelidad
 * OOXML y coedición. Si el Document Server no está activo, se ofrece descargar el fichero.
 */
import { useEffect, useId, useRef, useState } from 'react';
import { Alert, Box, Button, Typography } from '@mui/material';
import { apiService } from '../../services/api';
import { OfficeConfig, WorkspaceArtifact } from '../../types/workspace';
import { colors } from '../../theme/designTokens';

declare global {
  interface Window {
    DocsAPI?: { DocEditor: new (id: string, config: Record<string, unknown>) => { destroyEditor: () => void } };
  }
}

const scripts = new Map<string, Promise<void>>();
function loadScript(src: string): Promise<void> {
  let p = scripts.get(src);
  if (!p) {
    p = new Promise((resolve, reject) => {
      const el = document.createElement('script');
      el.src = src;
      el.async = true;
      el.onload = () => resolve();
      el.onerror = () => {
        scripts.delete(src);
        reject(new Error('No se pudo cargar el editor Office'));
      };
      document.head.appendChild(el);
    });
    scripts.set(src, p);
  }
  return p;
}

export function OfficeArtifactEditor({ sessionId, artifact }: { sessionId: string; artifact: WorkspaceArtifact }) {
  const holderId = `office-${useId().replace(/:/g, '')}`;
  const [cfg, setCfg] = useState<OfficeConfig | null>(null);
  const [error, setError] = useState('');
  const editorRef = useRef<{ destroyEditor: () => void } | null>(null);

  useEffect(() => {
    let alive = true;
    setError('');
    apiService
      .getOfficeConfig(sessionId, artifact.id)
      .then(async (c) => {
        if (!alive) return;
        setCfg(c);
        if (!c.enabled || !c.api_url || !c.config) return;
        await loadScript(c.api_url);
        if (!alive || !window.DocsAPI) return;
        editorRef.current?.destroyEditor();
        editorRef.current = new window.DocsAPI.DocEditor(holderId, { ...c.config, width: '100%', height: '100%' });
      })
      .catch((err) => alive && setError(err instanceof Error ? err.message : 'No se pudo abrir el documento.'));
    return () => {
      alive = false;
      editorRef.current?.destroyEditor();
      editorRef.current = null;
    };
    // Nueva versión guardada → nueva clave de documento → se reabre el editor.
  }, [sessionId, artifact.id, artifact.version, holderId]);

  const download = () =>
    artifact.file_id && apiService.downloadChatFile(sessionId, artifact.file_id, artifact.title).catch(() => undefined);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 480, p: 1.5, gap: 1 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Typography sx={{ fontWeight: 600, flex: 1 }}>{artifact.title}</Typography>
        <Typography sx={{ fontSize: 12, color: colors.text.secondary }}>v{artifact.version}</Typography>
        <Button size="small" onClick={download} disabled={!artifact.file_id}>
          Descargar
        </Button>
      </Box>
      {error && <Alert severity="error">{error}</Alert>}
      {cfg && !cfg.enabled && (
        <Alert severity="info">
          El editor Office (ONLYOFFICE) no está activo en este entorno. Puedes descargar el fichero; el agente sigue
          pudiendo leerlo y generar versiones nuevas.
        </Alert>
      )}
      <Box sx={{ flex: 1, minHeight: 440, display: cfg?.enabled ? 'block' : 'none' }}>
        <div id={holderId} />
      </Box>
    </Box>
  );
}
