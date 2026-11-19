/**
 * Artefacto HTML/JS: el agente compone al vuelo una vista de datos o texto
 * (gráficos interactivos, tablas, animaciones…) y aquí se renderiza viva.
 *
 * - Vista: iframe sandboxed (allow-scripts, sin same-origin): el JS corre pero no
 *   puede tocar la sesión ni el DOM de CWP. Librerías por CDN (Chart.js, ECharts…)
 *   funcionan dentro del sandbox.
 * - Código: el editor habitual (colaborativo si hay collab, texto si no).
 * El contenido se recarga solo cuando sube la versión del artefacto.
 */
import { ReactNode, useEffect, useRef, useState } from 'react';
import { Box, IconButton, ToggleButton, ToggleButtonGroup, Tooltip } from '@mui/material';
import { ArrowClockwise } from '@phosphor-icons/react';
import { apiService } from '../../services/api';
import { WorkspaceAction, WorkspaceArtifact } from '../../types/workspace';
import { HtmlAppFrame } from './HtmlAppFrame';

export default function HtmlArtifactView({
  sessionId,
  artifact,
  codeEditor,
  requestConfirmation,
}: {
  sessionId: string;
  artifact: WorkspaceArtifact;
  codeEditor: ReactNode;
  requestConfirmation: (action: WorkspaceAction) => Promise<Record<string, unknown>>;
}) {
  const [mode, setMode] = useState<'vista' | 'codigo'>('vista');
  const [content, setContent] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const lastVersion = useRef(artifact.version);

  useEffect(() => {
    // Recarga el documento cuando el artefacto sube de versión (edición propia o del agente).
    if (artifact.version !== lastVersion.current || !content) {
      lastVersion.current = artifact.version;
      apiService
        .getWorkspaceArtifact(sessionId, artifact.id)
        .then((a) => setContent(a.content ?? ''))
        .catch(() => undefined);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, artifact.id, artifact.version]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1.5, pt: 0.5 }}>
        <ToggleButtonGroup
          size="small"
          exclusive
          value={mode}
          onChange={(_, m) => m && setMode(m)}
          aria-label="Vista del artefacto HTML"
        >
          <ToggleButton value="vista">Vista</ToggleButton>
          <ToggleButton value="codigo">Código</ToggleButton>
        </ToggleButtonGroup>
        {mode === 'vista' && (
          <Tooltip title="Recargar la composición">
            <IconButton size="small" onClick={() => setReloadKey((k) => k + 1)} aria-label="Recargar la composición">
              <ArrowClockwise size={16} weight="bold" />
            </IconButton>
          </Tooltip>
        )}
      </Box>
      {mode === 'vista' ? (
        <Box key={reloadKey} sx={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
          <HtmlAppFrame sessionId={sessionId} html={content} title={artifact.title} requestConfirmation={requestConfirmation} />
        </Box>
      ) : (
        codeEditor
      )}
    </Box>
  );
}
