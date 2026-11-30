/**
 * Lienzo del agente (CWP10): pantallas MCP Apps y artefactos coeditables junto a la conversación.
 * Toda escritura pasa por el diálogo único de confirmación.
 */
import { lazy, MutableRefObject, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, IconButton, ListItemText, Menu, MenuItem, Tab, Tabs, TextField, Tooltip, Typography } from '@mui/material';
import { ArrowLineDown, ArrowsLeftRight, BookmarkSimple, Check, PencilSimple, Plus, Stamp, Trash, X } from '@phosphor-icons/react';
import { apiService } from '../../services/api';
import { OFFICE_KINDS, OpenApp, WorkspaceAction, WorkspaceApp, WorkspaceArtifact } from '../../types/workspace';
import { colors } from '../../theme/designTokens';
import { ConfirmActionDialog } from './ConfirmActionDialog';
import { McpAppFrame } from './McpAppFrame';
// El editor colaborativo (BlockNote, ~1.2MB) solo se descarga al abrir un artefacto.
const CollabArtifactEditor = lazy(() =>
  import('./CollabArtifactEditor').then((m) => ({ default: m.CollabArtifactEditor })),
);
import { OfficeArtifactEditor } from './OfficeArtifactEditor';
import HtmlArtifactView from './HtmlArtifactView';
import { HtmlAppFrame } from './HtmlAppFrame';
import { A2uiSurface } from './A2uiSurface';

const ARTIFACTS_TAB = '__artefactos__';
const POLL_MS = 4000;

type Resolver = { resolve: (r: Record<string, unknown>) => void; reject: (e: Error) => void };
export type EditorApi = { dirty: () => boolean; save: () => Promise<boolean> };

function authorLabel(actor: string) {
  if (actor === 'sala') return 'sala';
  if (actor?.startsWith('agent:')) return actor.slice(6).replace(/^sala-/, '') || 'agente';
  return actor === 'agent' ? 'agente' : 'usuario';
}

function ArtifactEditor({
  sessionId,
  artifactId,
  apiRef,
}: {
  sessionId: string;
  artifactId: string;
  apiRef?: MutableRefObject<EditorApi | null>;
}) {
  const [artifact, setArtifact] = useState<WorkspaceArtifact | null>(null);
  const [draft, setDraft] = useState('');
  const [dirty, setDirty] = useState(false);
  const [conflict, setConflict] = useState<WorkspaceArtifact | null>(null);
  const [status, setStatus] = useState('');
  const versionRef = useRef(0);
  const dirtyRef = useRef(false);
  dirtyRef.current = dirty;
  const draftRef = useRef(draft);
  draftRef.current = draft;

  const load = useCallback(async () => {
    const a = await apiService.getWorkspaceArtifact(sessionId, artifactId);
    if (a.version !== versionRef.current && !dirtyRef.current) {
      versionRef.current = a.version;
      setArtifact(a);
      setDraft(a.content ?? '');
    }
  }, [sessionId, artifactId]);

  const save = useCallback(async (): Promise<boolean> => {
    try {
      setStatus('Guardando…');
      const a = await apiService.updateWorkspaceArtifact(sessionId, artifactId, {
        content: draftRef.current,
        base_version: versionRef.current,
      });
      versionRef.current = a.version;
      setArtifact(a);
      setDirty(false);
      setStatus(`Guardado · v${a.version}`);
      return true;
    } catch (err) {
      const data = (err as { response?: { status?: number; data?: { artifact?: WorkspaceArtifact } } }).response;
      if (data?.status === 409 && data.data?.artifact) {
        setConflict(data.data.artifact);
        setStatus('');
      } else setStatus('No se pudo guardar.');
      return false;
    }
  }, [sessionId, artifactId]);
  const saveRef = useRef(save);
  saveRef.current = save;

  useEffect(() => {
    if (!apiRef) return undefined;
    apiRef.current = { dirty: () => dirtyRef.current, save: () => saveRef.current() };
    return () => {
      apiRef.current = null;
    };
  }, [apiRef]);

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
    const t = window.setTimeout(() => void saveRef.current(), 800);
    return () => window.clearTimeout(t);
  }, [draft, dirty, conflict]);

  if (!artifact) return <Typography sx={{ p: 2, color: colors.text.secondary }}>{status || 'Cargando…'}</Typography>;
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, p: 1.5, gap: 1 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Chip size="small" label={`v${artifact.version} · ${authorLabel(artifact.updated_by)}`} />
        <Typography sx={{ fontSize: 12, color: colors.text.secondary, flex: 1 }}>{status}</Typography>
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
  dock,
  onToggleDock,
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
  /** Lado donde está el lienzo; el botón «mover» lo intercambia. */
  dock?: 'left' | 'right';
  onToggleDock?: () => void;
}) {
  const [artifacts, setArtifacts] = useState<WorkspaceArtifact[]>([]);
  const [selectedArtifact, setSelectedArtifact] = useState<string | null>(null);
  const [apps, setApps] = useState<WorkspaceApp[]>([]);
  const [pending, setPending] = useState<WorkspaceAction[]>([]);
  const [reviewAction, setReviewAction] = useState<WorkspaceAction | null>(null);
  const [actBusy, setActBusy] = useState<string | null>(null);
  // Sin servidor de coedición (o artefactos no textuales) se usa el editor por versiones.
  const [collabDown, setCollabDown] = useState(false);
  const onCollabFallback = useCallback(() => setCollabDown(true), []);
  const resolvers = useRef(new Map<string, Resolver>());
  const editorApi = useRef<EditorApi | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [renameDraft, setRenameDraft] = useState('');
  const [closeAsk, setCloseAsk] = useState(false);
  const [deleteAsk, setDeleteAsk] = useState(false);
  const [newAnchor, setNewAnchor] = useState<null | HTMLElement>(null);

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

  const createArtifact = async (kind: 'markdown' | 'html' | 'document' | 'sheet' | 'presentation' = 'markdown') => {
    const a =
      kind === 'markdown' || kind === 'html'
        ? await apiService.createWorkspaceArtifact(sessionId, {
            title: kind === 'html' ? 'Composición sin título' : 'Documento sin título',
            kind,
            content:
              kind === 'html'
                ? '<!doctype html>\n<html lang="es">\n<head><meta charset="utf-8"></head>\n<body>\n</body>\n</html>\n'
                : '',
          })
        : await apiService.createOfficeArtifact(sessionId, { kind, title: 'Sin título' });
    setArtifacts((prev) => [...prev, a]);
    setSelectedArtifact(a.id);
    onActivate(ARTIFACTS_TAB);
  };

  const currentArtifact = selectedArtifact ?? artifacts[0]?.id ?? null;
  const currentArtifactObj = artifacts.find((a) => a.id === currentArtifact) ?? null;
  const tabValue = activeKey === ARTIFACTS_TAB || openApps.some((a) => a.key === activeKey) ? activeKey : ARTIFACTS_TAB;

  const commitRename = async () => {
    const t = renameDraft.trim();
    setRenaming(false);
    if (!t || !currentArtifactObj || t === currentArtifactObj.title) return;
    try {
      await apiService.updateWorkspaceArtifact(sessionId, currentArtifactObj.id, { title: t, base_version: currentArtifactObj.version });
      refresh();
    } catch {
      /* si la versión quedó desfasada se conserva el título antiguo */
    }
  };

  const closeArtifact = () => {
    if (editorApi.current?.dirty()) {
      setCloseAsk(true);
      return;
    }
    setSelectedArtifact(null);
  };

  const doClose = async (save: boolean) => {
    setCloseAsk(false);
    if (save && editorApi.current && !(await editorApi.current.save())) return;
    setSelectedArtifact(null);
  };

  const saveHtmlAsApp = async () => {
    if (!currentArtifactObj) return;
    const name = window.prompt('Nombre de la app', currentArtifactObj.title);
    if (!name) return;
    try {
      const full = await apiService.getWorkspaceArtifact(sessionId, currentArtifactObj.id);
      await apiService.createDepartmentApp({ session_id: sessionId, name, kind: 'html', spec: { html: full.content ?? '' } });
      window.alert('Publicada en «Apps del departamento»: ya la puede abrir cualquiera del departamento.');
    } catch {
      window.alert('No se pudo guardar la app.');
    }
  };

  const doDelete = async () => {
    if (!currentArtifactObj) return;
    const id = currentArtifactObj.id;
    setDeleteAsk(false);
    try {
      await apiService.deleteWorkspaceArtifact(sessionId, id);
      setArtifacts((prev) => prev.filter((a) => a.id !== id));
      if (selectedArtifact === id) setSelectedArtifact(null);
      refresh();
    } catch {
      window.alert('No se pudo borrar el artefacto.');
    }
  };

  return (
    <Box component="aside" aria-label="Lienzo del agente" sx={{ display: 'flex', flexDirection: 'column', flex: 1, width: '100%', minWidth: 0, height: '100%', minHeight: 0, borderLeft: `1px solid ${colors.border.subtle}`, bgcolor: colors.background.paper }}>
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
                  <X
                    size="1em"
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
        <Tooltip title="Nuevo artefacto">
          <IconButton size="small" onClick={(e) => setNewAnchor(e.currentTarget)} aria-label="Nuevo artefacto" aria-haspopup="menu">
            <Plus size={18} weight="bold" />
          </IconButton>
        </Tooltip>
        <Menu anchorEl={newAnchor} open={Boolean(newAnchor)} onClose={() => setNewAnchor(null)}>
          {([
            ['markdown', 'Texto'],
            ['html', 'HTML'],
            ['document', 'Word'],
            ['sheet', 'Excel'],
            ['presentation', 'PowerPoint'],
          ] as const).map(([kind, label]) => (
            <MenuItem key={kind} onClick={() => { setNewAnchor(null); void createArtifact(kind); }}>
              <ListItemText primary={label} />
            </MenuItem>
          ))}
        </Menu>
        {onToggleDock && (
          <Tooltip title={dock === 'left' ? 'Mover el lienzo a la derecha' : 'Mover el lienzo a la izquierda'}>
            <IconButton size="small" onClick={onToggleDock} aria-label="Mover el lienzo de lado">
              <ArrowsLeftRight size={18} weight="bold" />
            </IconButton>
          </Tooltip>
        )}
        <Tooltip title="Ocultar lienzo">
          <IconButton size="small" onClick={onClose} aria-label="Ocultar lienzo">
            <X size={16} weight="bold" />
          </IconButton>
        </Tooltip>
      </Box>

      {pending.length > 0 && (
        <Box sx={{ borderBottom: `1px solid ${colors.border.subtle}`, bgcolor: 'background.paper' }}>
          {pending.map((a) => (
            <Box key={a.id} sx={{
              display: 'flex', alignItems: 'center', gap: 1, px: 1.5, py: 0.75,
              '& + &': { borderTop: `1px solid ${colors.border.subtle}` },
            }}>
              <Stamp size={18} weight="duotone" />
              <Typography
                variant="body2"
                onClick={() => setReviewAction(a)}
                title="Ver detalle de la acción"
                sx={{ fontWeight: 600, cursor: 'pointer', '&:hover': { textDecoration: 'underline' }, maxWidth: 320, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
              >
                {a.tool}
              </Typography>
              <Chip size="small" variant="outlined" label={a.server} />
              <Chip size="small" label={`riesgo ${a.risk_level}`}
                color={({ bajo: 'success', medio: 'info', alto: 'warning', critico: 'error' } as const)[a.risk_level] ?? 'warning'} />
              <Box sx={{ ml: 'auto', display: 'flex', gap: 0.75 }}>
                <Button
                  size="small" variant="contained" color="success"
                  startIcon={<Check size={14} weight="bold" />}
                  disabled={actBusy === a.id}
                  onClick={() => void (async () => {
                    setActBusy(a.id);
                    try { settle(a, await apiService.confirmWorkspaceAction(sessionId, a.id)); }
                    finally { setActBusy(null); }
                  })()}
                >
                  Confirmar
                </Button>
                <Button
                  size="small" variant="contained" color="error"
                  startIcon={<X size={14} weight="bold" />}
                  disabled={actBusy === a.id}
                  onClick={() => void (async () => {
                    setActBusy(a.id);
                    try {
                      await apiService.rejectWorkspaceAction(sessionId, a.id);
                      settle(a, null);
                    } finally { setActBusy(null); }
                  })()}
                >
                  Rechazar
                </Button>
              </Box>
            </Box>
          ))}
        </Box>
      )}

      <Box sx={{ flex: 1, minHeight: 0, overflow: 'auto', display: 'flex', flexDirection: 'column' }}>
        {openApps.map((app) => (
          <Box key={app.key} sx={{ display: app.key === tabValue ? 'block' : 'none' }}>
            <Box sx={{ display: 'flex', justifyContent: 'flex-end', px: 1, pt: 0.5 }}>
              {app.kind !== 'html' && (
                <Button size="small" onClick={() => void saveAsApp(app)}>Guardar como app del departamento</Button>
              )}
            </Box>
            {app.kind === 'html' && app.html ? (
              <HtmlAppFrame sessionId={sessionId} html={app.html} title={app.title} requestConfirmation={requestConfirmation} />
            ) : app.kind === 'a2ui' && app.surface ? (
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
            {(artifacts.length > 0 || currentArtifactObj) && (
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, px: 1, py: 0.5, minWidth: 0 }}>
                {renaming && currentArtifactObj ? (
                  <TextField
                    size="small"
                    autoFocus
                    fullWidth
                    value={renameDraft}
                    onChange={(e) => setRenameDraft(e.target.value)}
                    onBlur={() => void commitRename()}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') void commitRename();
                      if (e.key === 'Escape') setRenaming(false);
                    }}
                  />
                ) : (
                  <>
                    <Box sx={{ display: 'flex', gap: 0.5, flex: 1, minWidth: 0, overflowX: 'auto', py: 0.25, scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' } }}>
                      {artifacts.map((a) => (
                        <Chip
                          key={a.id}
                          size="small"
                          label={a.title}
                          title={a.title}
                          color={a.id === currentArtifact ? 'primary' : 'default'}
                          onClick={() => setSelectedArtifact(a.id)}
                          sx={{ flexShrink: 0 }}
                        />
                      ))}
                    </Box>
                    {currentArtifactObj && (
                      <>
                        <Chip
                          size="small"
                          variant="outlined"
                          label={`v${currentArtifactObj.version}`}
                          title={`Versión ${currentArtifactObj.version} · ${authorLabel(currentArtifactObj.updated_by)}`}
                          sx={{ flexShrink: 0 }}
                        />
                        {currentArtifactObj.kind === 'html' && (
                          <Tooltip title="Guardar como app del departamento (se publica al momento)">
                            <IconButton size="small" onClick={() => void saveHtmlAsApp()} aria-label="Guardar como app del departamento">
                              <BookmarkSimple size={16} weight="bold" />
                            </IconButton>
                          </Tooltip>
                        )}
                        {currentArtifactObj.file_id && (
                          <Tooltip title="Descargar el fichero">
                            <IconButton size="small" onClick={() => void apiService.downloadChatFile(sessionId, currentArtifactObj.file_id!, currentArtifactObj.title).catch(() => undefined)} aria-label="Descargar el fichero">
                              <ArrowLineDown size={16} weight="bold" />
                            </IconButton>
                          </Tooltip>
                        )}
                        <Tooltip title="Cambiar el nombre">
                          <IconButton size="small" onClick={() => { setRenameDraft(currentArtifactObj.title); setRenaming(true); }} aria-label="Cambiar el nombre del artefacto">
                            <PencilSimple size={16} weight="bold" />
                          </IconButton>
                        </Tooltip>
                        <Tooltip title="Borrar el fichero">
                          <IconButton size="small" onClick={() => setDeleteAsk(true)} aria-label="Borrar el fichero">
                            <Trash size={16} weight="bold" />
                          </IconButton>
                        </Tooltip>
                        <Tooltip title="Cerrar el fichero">
                          <IconButton size="small" onClick={closeArtifact} aria-label="Cerrar el fichero">
                            <X size={16} weight="bold" />
                          </IconButton>
                        </Tooltip>
                      </>
                    )}
                  </>
                )}
              </Box>
            )}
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

            {/* El editor ocupa todo el hueco del panel: contenedor absoluto para que la
                altura definida llegue a BlockNote/TextField sin depender de la cadena flex. */}
            <Box sx={{ position: 'relative', flex: 1, minHeight: 0 }}>
              <Box sx={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column' }}>
                {currentArtifact && OFFICE_KINDS.includes((currentArtifactObj?.kind ?? '') as never) ? (
                  <OfficeArtifactEditor sessionId={sessionId} artifact={currentArtifactObj!} />
                ) : currentArtifact && currentArtifactObj?.kind === 'html' ? (
                  <HtmlArtifactView
                    key={currentArtifact}
                    sessionId={sessionId}
                    artifact={currentArtifactObj}
                    requestConfirmation={requestConfirmation}
                    codeEditor={
                      !collabDown ? (
                        <Suspense fallback={null}>
                          <CollabArtifactEditor sessionId={sessionId} artifactId={currentArtifact} onFallback={onCollabFallback} />
                        </Suspense>
                      ) : (
                        <ArtifactEditor sessionId={sessionId} artifactId={currentArtifact} apiRef={editorApi} />
                      )
                    }
                  />
                ) : currentArtifact ? (
                  !collabDown && ['markdown', 'html'].includes(artifacts.find((a) => a.id === currentArtifact)?.kind ?? '') ? (
                    <Suspense fallback={null}>
                      <CollabArtifactEditor key={currentArtifact} sessionId={sessionId} artifactId={currentArtifact} onFallback={onCollabFallback} />
                    </Suspense>
                  ) : (
                    <ArtifactEditor sessionId={sessionId} artifactId={currentArtifact} apiRef={editorApi} />
                  )
                ) : (
                  <Typography sx={{ p: 2, color: colors.text.secondary, fontSize: 14 }}>
                    Aún no hay artefactos. Pide al agente un documento o crea uno.
                  </Typography>
                )}
              </Box>
            </Box>
          </Box>
        )}
      </Box>

      <ConfirmActionDialog
        action={reviewAction}
        onConfirm={async (a) => {
          setReviewAction(null);
          settle(a, await apiService.confirmWorkspaceAction(sessionId, a.id));
        }}
        onReject={async (a) => {
          setReviewAction(null);
          await apiService.rejectWorkspaceAction(sessionId, a.id);
          settle(a, null);
        }}
      />

      <Dialog open={closeAsk} onClose={() => setCloseAsk(false)}>
        <DialogTitle>Cerrar «{currentArtifactObj?.title}»</DialogTitle>
        <DialogContent>
          <Typography>Hay cambios sin guardar. ¿Quieres guardarlos antes de cerrar el fichero?</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCloseAsk(false)}>Cancelar</Button>
          <Button color="warning" onClick={() => void doClose(false)}>
            Cerrar sin guardar
          </Button>
          <Button variant="contained" onClick={() => void doClose(true)}>
            Guardar y cerrar
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={deleteAsk} onClose={() => setDeleteAsk(false)}>
        <DialogTitle>Borrar «{currentArtifactObj?.title}»</DialogTitle>
        <DialogContent>
          <Typography>Se borrará el artefacto, su historial de versiones y el fichero asociado. No se puede deshacer.</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteAsk(false)}>Cancelar</Button>
          <Button color="error" variant="contained" onClick={() => void doDelete()}>
            Borrar
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
