/**
 * Lienzo del agente (CWP10): pantallas MCP Apps y artefactos coeditables junto a la conversación.
 * Toda escritura pasa por el diálogo único de confirmación.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Chip, IconButton, Tab, Tabs, TextField, Tooltip, Typography } from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import { apiService } from '../../services/api';
import { OFFICE_KINDS, OpenApp, WorkspaceAction, WorkspaceApp, WorkspaceArtifact } from '../../types/workspace';
import { colors } from '../../theme/designTokens';
import { ConfirmActionDialog } from './ConfirmActionDialog';
import { McpAppFrame } from './McpAppFrame';
import { CollabArtifactEditor } from './CollabArtifactEditor';
import { OfficeArtifactEditor } from './OfficeArtifactEditor';
import { A2uiSurface } from './A2uiSurface';

const ARTIFACTS_TAB = '__artefactos__';
const POLL_MS = 4000;

type Resolver = { resolve: (r: Record<string, unknown>) => void; reject: (e: Error) => void };

function authorLabel(actor: string) {
  return actor === 'agent' ? 'agente' : 'usuario';
}

function ArtifactEditor({ sessionId, artifactId }: { sessionId: string; artifactId: string }) {
  const [artifact, setArtifact] = useState<WorkspaceArtifact | null>(null);
  const [draft, setDraft] = useState('');
  const [dirty, setDirty] = useState(false);
  const [conflict, setConflict] = useState<WorkspaceArtifact | null>(null);
  const [status, setStatus] = useState('');
  const versionRef = useRef(0);
  const dirtyRef = useRef(false);
  dirtyRef.current = dirty;

  const load = useCallback(async () => {
    const a = await apiService.getWorkspaceArtifact(sessionId, artifactId);
    if (a.version !== versionRef.current && !dirtyRef.current) {
      versionRef.current = a.version;
      setArtifact(a);
      setDraft(a.content ?? '');
    }
  }, [sessionId, artifactId]);

  useEffect(() => {
    versionRef.current = 0;
    setDirty(false);
    setConflict(null);
    void load().catch(() => setStatus('No se pudo abrir el artefacto.'));
    const t = window.setInterval(() => void load().catch(() => undefined), POLL_MS);
    return () => window.clearInterval(t);
  }, [load]);

  useEffect(() => {
    if (!dirty || conflict) return undefined;
    const t = window.setTimeout(async () => {
      try {
        setStatus('Guardando…');
        const a = await apiService.updateWorkspaceArtifact(sessionId, artifactId, {
          content: draft,
          base_version: versionRef.current,
        });
        versionRef.current = a.version;
        setArtifact(a);
        setDirty(false);
        setStatus(`Guardado · v${a.version}`);
      } catch (err) {
        const data = (err as { response?: { status?: number; data?: { artifact?: WorkspaceArtifact } } }).response;
        if (data?.status === 409 && data.data?.artifact) {
          setConflict(data.data.artifact);
          setStatus('');
        } else setStatus('No se pudo guardar.');
      }
    }, 800);
    return () => window.clearTimeout(t);
  }, [draft, dirty, conflict, sessionId, artifactId]);

  if (!artifact) return <Typography sx={{ p: 2, color: colors.text.secondary }}>{status || 'Cargando…'}</Typography>;
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, p: 1.5, gap: 1 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Typography sx={{ fontWeight: 600, flex: 1 }}>{artifact.title}</Typography>
        <Chip size="small" label={`v${artifact.version} · ${authorLabel(artifact.updated_by)}`} />
        <Typography sx={{ fontSize: 12, color: colors.text.secondary }}>{status}</Typography>
      </Box>
      {conflict && (
        <Alert
          severity="warning"
          action={
            <Button
              size="small"
              onClick={() => {
                versionRef.current = conflict.version;
                setArtifact(conflict);
                setDraft(conflict.content ?? '');
                setDirty(false);
                setConflict(null);
              }}
            >
              Cargar la suya
            </Button>
          }
        >
          El {authorLabel(conflict.updated_by)} ha cambiado el documento (v{conflict.version}) mientras editabas.
        </Alert>
      )}
      <TextField
        multiline
        fullWidth
        value={draft}
        onChange={(e) => {
          setDraft(e.target.value);
          setDirty(true);
        }}
        inputProps={{ 'aria-label': `Contenido de ${artifact.title}`, style: { fontFamily: 'ui-monospace, Menlo, monospace', fontSize: 13 } }}
        sx={{ flex: 1, '& .MuiInputBase-root': { alignItems: 'flex-start', height: '100%', overflow: 'auto' } }}
      />
    </Box>
  );
}

export function AgentWorkspace({
  sessionId,
  openApps,
  activeKey,
  onActivate,
  onOpenApp,
  onCloseApp,
  onClose,
  refreshKey,
  onSendMessage,
  focusArtifactId,
}: {
  sessionId: string;
  openApps: OpenApp[];
  activeKey: string;
  onActivate: (key: string) => void;
  onOpenApp: (app: OpenApp) => void;
  onCloseApp: (key: string) => void;
  onClose: () => void;
  refreshKey: number;
  onSendMessage?: (text: string) => void;
  /** Artefacto a mostrar (p. ej. un Office recién abierto desde el chat). */
  focusArtifactId?: string | null;
}) {
  const [artifacts, setArtifacts] = useState<WorkspaceArtifact[]>([]);
  const [selectedArtifact, setSelectedArtifact] = useState<string | null>(null);
  const [apps, setApps] = useState<WorkspaceApp[]>([]);
  const [pending, setPending] = useState<WorkspaceAction[]>([]);
  // Sin servidor de coedición (o artefactos no textuales) se usa el editor por versiones.
  const [collabDown, setCollabDown] = useState(false);
  const onCollabFallback = useCallback(() => setCollabDown(true), []);
  const resolvers = useRef(new Map<string, Resolver>());

  const refresh = useCallback(() => {
    apiService.listWorkspaceArtifacts(sessionId).then(setArtifacts).catch(() => undefined);
    apiService.listWorkspaceActions(sessionId, 'pending').then(setPending).catch(() => undefined);
  }, [sessionId]);

  useEffect(() => {
    refresh();
  }, [refresh, refreshKey]);

  useEffect(() => {
    if (focusArtifactId) {
      setSelectedArtifact(focusArtifactId);
      onActivate(ARTIFACTS_TAB);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focusArtifactId]);

  useEffect(() => {
    apiService.listWorkspaceApps(sessionId).then(setApps).catch(() => setApps([]));
  }, [sessionId]);

  const requestConfirmation = useCallback(
    (action: WorkspaceAction) =>
      new Promise<Record<string, unknown>>((resolve, reject) => {
        resolvers.current.set(action.id, { resolve, reject });
        setPending((prev) => (prev.some((a) => a.id === action.id) ? prev : [...prev, action]));
      }),
    [],
  );

  const settle = (action: WorkspaceAction, done: WorkspaceAction | null) => {
    const r = resolvers.current.get(action.id);
    resolvers.current.delete(action.id);
    setPending((prev) => prev.filter((a) => a.id !== action.id));
    if (!r) return;
    if (done && done.status === 'executed') r.resolve(done.result ?? { ok: true });
    else if (done) r.resolve(done.result ?? { ok: false, error: 'La acción falló' });
    else r.reject(new Error('Rechazada por el usuario'));
  };

  const saveAsApp = async (app: OpenApp) => {
    const name = window.prompt('Nombre de la app', app.title);
    if (!name) return;
    const spec = app.kind === 'a2ui' ? { surface: app.surface } : { tool: app.tool, tool_input: app.tool_input };
    try {
      await apiService.createDepartmentApp({ session_id: sessionId, name, kind: app.kind ?? 'mcp_app', spec });
      window.alert('Guardada como borrador. Proponla en «Apps del departamento» para que otra persona la firme.');
    } catch {
      window.alert('No se pudo guardar la app.');
    }
  };

  const createArtifact = async (kind: 'markdown' | 'document' | 'sheet' | 'presentation' = 'markdown') => {
    const a =
      kind === 'markdown'
        ? await apiService.createWorkspaceArtifact(sessionId, { title: 'Documento sin título', content: '' })
        : await apiService.createOfficeArtifact(sessionId, { kind, title: 'Sin título' });
    setArtifacts((prev) => [...prev, a]);
    setSelectedArtifact(a.id);
    onActivate(ARTIFACTS_TAB);
  };

  const currentArtifact = selectedArtifact ?? artifacts[0]?.id ?? null;
  const tabValue = activeKey === ARTIFACTS_TAB || openApps.some((a) => a.key === activeKey) ? activeKey : ARTIFACTS_TAB;

  return (
    <Box component="aside" aria-label="Lienzo del agente" sx={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0, borderLeft: `1px solid ${colors.border.subtle}`, bgcolor: colors.background.paper }}>
      <Box sx={{ display: 'flex', alignItems: 'center', borderBottom: `1px solid ${colors.border.subtle}` }}>
        <Tabs value={tabValue} onChange={(_, v) => onActivate(v)} variant="scrollable" sx={{ flex: 1, minHeight: 40 }}>
          <Tab value={ARTIFACTS_TAB} label={`Artefactos (${artifacts.length})`} sx={{ minHeight: 40 }} />
          {openApps.map((app) => (
            <Tab
              key={app.key}
              value={app.key}
              sx={{ minHeight: 40 }}
              label={
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                  {app.title}
                  <CloseIcon
                    fontSize="inherit"
                    aria-label={`Cerrar ${app.title}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      onCloseApp(app.key);
                    }}
                  />
                </Box>
              }
            />
          ))}
        </Tabs>
        <Tooltip title="Ocultar lienzo">
          <IconButton size="small" onClick={onClose} aria-label="Ocultar lienzo">
            <CloseIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>

      {pending.length > 0 && (
        <Alert severity="warning" sx={{ borderRadius: 0 }}>
          {pending.length === 1 ? '1 acción espera tu confirmación.' : `${pending.length} acciones esperan tu confirmación.`}
        </Alert>
      )}

      <Box sx={{ flex: 1, minHeight: 0, overflow: 'auto', display: 'flex', flexDirection: 'column' }}>
        {openApps.map((app) => (
          <Box key={app.key} sx={{ display: app.key === tabValue ? 'block' : 'none' }}>
            <Box sx={{ display: 'flex', justifyContent: 'flex-end', px: 1, pt: 0.5 }}>
              <Button size="small" onClick={() => void saveAsApp(app)}>Guardar como app del departamento</Button>
            </Box>
            {app.kind === 'a2ui' && app.surface ? (
              <A2uiSurface
                surface={app.surface}
                onAction={(name, context, userMessage) =>
                  onSendMessage?.(
                    `${userMessage ? `${userMessage}\n` : ''}[Acción «${name}» en «${app.title}»] ${JSON.stringify(context)}`,
                  )
                }
              />
            ) : (
              <McpAppFrame sessionId={sessionId} app={app} requestConfirmation={requestConfirmation} onSendMessage={onSendMessage} />
            )}
          </Box>
        ))}
        {tabValue === ARTIFACTS_TAB && (
          <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
            <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', p: 1.5, pb: 0 }}>
              {artifacts.map((a) => (
                <Chip
                  key={a.id}
                  label={a.title}
                  color={a.id === currentArtifact ? 'primary' : 'default'}
                  onClick={() => setSelectedArtifact(a.id)}
                />
              ))}
              <Button size="small" onClick={() => void createArtifact()}>+ Texto</Button>
              <Button size="small" onClick={() => void createArtifact('document')}>+ Word</Button>
              <Button size="small" onClick={() => void createArtifact('sheet')}>+ Excel</Button>
              <Button size="small" onClick={() => void createArtifact('presentation')}>+ PowerPoint</Button>
            </Box>
            {apps.filter((a) => !a.requires_args).length > 0 && (
              <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', px: 1.5, pt: 1, alignItems: 'center' }}>
                <Typography sx={{ fontSize: 12, color: colors.text.secondary }}>Pantallas:</Typography>
                {apps
                  .filter((a) => !a.requires_args)
                  .map((a) => (
                    <Chip
                      key={a.tool}
                      size="small"
                      variant="outlined"
                      label={a.title}
                      onClick={() => onOpenApp({ key: `${a.tool}:${Date.now()}`, tool: a.tool, server: a.server, title: a.title, tool_input: {}, tool_result: null })}
                    />
                  ))}
              </Box>
            )}
            {currentArtifact && OFFICE_KINDS.includes((artifacts.find((a) => a.id === currentArtifact)?.kind ?? '') as never) ? (
              <OfficeArtifactEditor sessionId={sessionId} artifact={artifacts.find((a) => a.id === currentArtifact)!} />
            ) : currentArtifact ? (
              !collabDown && ['markdown', 'html'].includes(artifacts.find((a) => a.id === currentArtifact)?.kind ?? '') ? (
                <CollabArtifactEditor key={currentArtifact} sessionId={sessionId} artifactId={currentArtifact} onFallback={onCollabFallback} />
              ) : (
                <ArtifactEditor sessionId={sessionId} artifactId={currentArtifact} />
              )
            ) : (
              <Typography sx={{ p: 2, color: colors.text.secondary, fontSize: 14 }}>
                Aún no hay artefactos. Pide al agente un documento o crea uno.
              </Typography>
            )}
          </Box>
        )}
      </Box>

      <ConfirmActionDialog
        action={pending[0] ?? null}
        onConfirm={async (a) => settle(a, await apiService.confirmWorkspaceAction(sessionId, a.id))}
        onReject={async (a) => {
          await apiService.rejectWorkspaceAction(sessionId, a.id);
          settle(a, null);
        }}
      />
    </Box>
  );
}
