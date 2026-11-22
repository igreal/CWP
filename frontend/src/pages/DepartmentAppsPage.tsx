/** CWP10 · F2: apps del departamento (pantallas promovidas con doble firma). */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, Card, CardActions, CardContent, Chip, Collapse, Dialog, DialogActions, DialogContent, DialogTitle, IconButton, ListItemIcon, ListItemText, Menu, MenuItem, TextField, Tooltip, Typography } from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import { CaretDown, CaretRight, FolderSimple, FolderSimplePlus, Star, Trash } from '@phosphor-icons/react';
import { apiService } from '../services/api';
import { DepartmentApp, WorkspaceAction } from '../types/workspace';
import { errorMessage } from '../utils/errorMessage';
import { colors } from '../theme/designTokens';
import { HtmlAppFrame } from '../components/workspace/HtmlAppFrame';
import { ConfirmActionDialog } from '../components/workspace/ConfirmActionDialog';

const STATUS_LABEL: Record<string, string> = { draft: 'borrador', pending: 'pendiente de firma', published: 'publicada', rejected: 'rechazada' };

type Resolver = { resolve: (v: Record<string, unknown>) => void; reject: (e: Error) => void };

export function DepartmentAppsPage() {
  const navigate = useNavigate();
  const [apps, setApps] = useState<DepartmentApp[]>([]);
  const [canApprove, setCanApprove] = useState(false);
  const [canDelete, setCanDelete] = useState(false);
  const [userId, setUserId] = useState('');
  const [error, setError] = useState('');
  const [viewer, setViewer] = useState<{ sessionId: string | null; app: DepartmentApp } | null>(null);
  const [pending, setPending] = useState<WorkspaceAction[]>([]);
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [folderMenu, setFolderMenu] = useState<{ anchor: HTMLElement; app: DepartmentApp } | null>(null);
  const [newFolderFor, setNewFolderFor] = useState<DepartmentApp | null>(null);
  const [newFolderName, setNewFolderName] = useState('');
  const [deleteAsk, setDeleteAsk] = useState<DepartmentApp | null>(null);
  const resolvers = useRef(new Map<string, Resolver>());

  const requestConfirmation = useCallback(
    (action: WorkspaceAction) =>
      new Promise<Record<string, unknown>>((resolve, reject) => {
        resolvers.current.set(action.id, { resolve, reject });
        setPending((prev) => (prev.some((a) => a.id === action.id) ? prev : [...prev, action]));
      }),
    [],
  );

  const settle = async (action: WorkspaceAction, done: WorkspaceAction | null) => {
    const r = resolvers.current.get(action.id);
    resolvers.current.delete(action.id);
    setPending((prev) => prev.filter((a) => a.id !== action.id));
    if (!r) return;
    if (done && done.status === 'executed') r.resolve(done.result ?? { ok: true });
    else if (done) r.resolve(done.result ?? { ok: false, error: 'La acción falló' });
    else r.reject(new Error('Rechazada por el usuario'));
  };

  const load = useCallback(() => {
    apiService
      .listDepartmentApps()
      .then((r) => {
        setApps(r.apps);
        setCanApprove(r.can_approve);
        setCanDelete(!!r.can_delete);
        setUserId(r.user_id);
      })
      .catch((err) => setError(errorMessage(err, 'No se pudieron cargar las apps.')));
  }, []);
  useEffect(load, [load]);

  const act = (fn: () => Promise<unknown>) => () =>
    fn()
      .then(load)
      .catch((err) => setError(errorMessage(err, 'No se pudo completar la acción.')));

  const open = async (app: DepartmentApp) => {
    try {
      const r = await apiService.openDepartmentApp(app.id);
      if (r.app.kind === 'html' && r.app.spec.html) {
        // Las composiciones HTML se ejecutan aquí mismo, desvinculadas del agente que las
        // produjo: sus cwp.callTool se resuelven por el rol de quien las abre.
        setViewer({ sessionId: r.session_id, app: r.app });
      } else {
        navigate(`/app/chats/${r.session_id}?app=${app.id}`);
      }
    } catch (err) {
      setError(errorMessage(err, 'No se pudo abrir la app.'));
    }
  };

  const setPref = (app: DepartmentApp, fields: { favorite?: boolean; folder?: string | null }) =>
    act(() => apiService.updateDepartmentAppPref(app.id, fields))();

  const groups = useMemo(() => {
    const favs = apps.filter((a) => a.favorite);
    const rest = apps.filter((a) => !a.favorite);
    const folderMap = new Map<string, DepartmentApp[]>();
    for (const a of rest) {
      if (a.folder) {
        const list = folderMap.get(a.folder) ?? [];
        list.push(a);
        folderMap.set(a.folder, list);
      }
    }
    const unfiled = rest.filter((a) => !a.folder);
    return { favs, unfiled, folderMap };
  }, [apps]);

  const allFolders = useMemo(() => {
    const names = new Set<string>();
    for (const a of apps) if (a.folder) names.add(a.folder);
    return [...names].sort();
  }, [apps]);

  const toggleCollapsed = (key: string) =>
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  const doSettle = viewer ? settle : null;

  const appCard = (a: DepartmentApp) => (
    <Card key={a.id} variant="outlined">
      <CardContent sx={{ pb: 0.5 }}>
        <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.5 }}>
          <Typography sx={{ fontWeight: 600, flex: 1, minWidth: 0 }}>{a.name}</Typography>
          <Tooltip title={a.favorite ? 'Quitar de favoritas' : 'Marcar como favorita'}>
            <IconButton size="small" onClick={() => setPref(a, { favorite: !a.favorite })} aria-label="Favorita">
              <Star size={18} weight={a.favorite ? 'fill' : 'regular'} color={a.favorite ? colors.accent.main : undefined} />
            </IconButton>
          </Tooltip>
          <Tooltip title={a.folder ? `Carpeta: ${a.folder}` : 'Mover a una carpeta'}>
            <IconButton size="small" onClick={(e) => setFolderMenu({ anchor: e.currentTarget, app: a })} aria-label="Carpeta">
              <FolderSimple size={18} weight={a.folder ? 'fill' : 'regular'} />
            </IconButton>
          </Tooltip>
          {canDelete && (
            <Tooltip title="Eliminar la app (superadministrador)">
              <IconButton size="small" onClick={() => setDeleteAsk(a)} aria-label="Eliminar la app">
                <Trash size={18} />
              </IconButton>
            </Tooltip>
          )}
        </Box>
        <Box sx={{ display: 'flex', gap: 0.5, my: 1 }}>
          <Chip size="small" label={a.kind === 'a2ui' ? 'pantalla del agente' : a.kind === 'html' ? 'composición HTML' : 'pantalla del conector'} />
          <Chip size="small" color={a.status === 'published' ? 'success' : a.status === 'pending' ? 'warning' : 'default'} label={STATUS_LABEL[a.status] ?? a.status} />
        </Box>
        {a.description && <Typography sx={{ fontSize: 13, color: 'text.secondary' }}>{a.description}</Typography>}
      </CardContent>
      <CardActions>
        <Button size="small" variant="contained" onClick={() => void open(a)} disabled={a.status !== 'published' && a.created_by !== userId}>Abrir</Button>
        {a.created_by === userId && (a.status === 'draft' || a.status === 'rejected') && (
          <Button size="small" onClick={act(() => apiService.submitDepartmentApp(a.id))}>Proponer</Button>
        )}
        {canApprove && a.status === 'pending' && a.created_by !== userId && (
          <>
            <Button size="small" color="success" onClick={act(() => apiService.decideDepartmentApp(a.id, true))}>Aprobar</Button>
            <Button size="small" color="error" onClick={act(() => apiService.decideDepartmentApp(a.id, false))}>Rechazar</Button>
          </>
        )}
      </CardActions>
    </Card>
  );

  const section = (key: string, title: string, icon: React.ReactNode, items: DepartmentApp[], startOpen: boolean) => {
    if (items.length === 0) return null;
    const openSection = startOpen ? !collapsed.has(key) : collapsed.has(key);
    return (
      <Box key={key} sx={{ mb: 2.5 }}>
        <Box
          sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mb: 1.25, cursor: 'pointer', userSelect: 'none' }}
          onClick={() => toggleCollapsed(key)}
        >
          {icon}
          <Typography sx={{ fontSize: 13, fontWeight: 600, textTransform: 'uppercase', letterSpacing: 0.6, color: 'text.secondary' }}>
            {title}
          </Typography>
          <Chip size="small" variant="outlined" label={items.length} />
          <Box sx={{ flex: 1 }} />
          {openSection ? <CaretDown size={14} /> : <CaretRight size={14} />}
        </Box>
        <Collapse in={openSection}>
          <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 2 }}>
            {items.map(appCard)}
          </Box>
        </Collapse>
      </Box>
    );
  };

  return (
    <Box sx={{ p: 3, overflow: 'auto' }}>
      <Typography variant="h5" sx={{ mb: 0.5 }}>Apps del departamento</Typography>
      <Typography sx={{ color: 'text.secondary', mb: 2, fontSize: 14 }}>
        Pantallas y composiciones guardadas desde el lienzo de un agente. Márcalas como favoritas o
        ordénalas en tus propias carpetas — la organización es personal, cada quien ve la suya.
      </Typography>
      {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>{error}</Alert>}
      {apps.length === 0 && <Typography sx={{ color: 'text.secondary' }}>Aún no hay apps. Guarda una pantalla desde el lienzo.</Typography>}
      {section('__favs__', 'Favoritas', <Star size={16} weight="fill" color={colors.accent.main} />, groups.favs, true)}
      {section('__unfiled__', groups.favs.length || groups.folderMap.size ? 'Sin carpeta' : 'Apps', <FolderSimple size={16} />, groups.unfiled, true)}
      {[...groups.folderMap.keys()].sort().map((folder) =>
        section(`f:${folder}`, folder, <FolderSimple size={16} weight="fill" />, groups.folderMap.get(folder)!, false))}

      <Menu
        anchorEl={folderMenu?.anchor}
        open={!!folderMenu}
        onClose={() => setFolderMenu(null)}
      >
        <MenuItem
          disabled={!folderMenu?.app.folder}
          onClick={() => { if (folderMenu) setPref(folderMenu.app, { folder: null }); setFolderMenu(null); }}
        >
          <ListItemIcon><FolderSimple size={16} /></ListItemIcon>
          <ListItemText>Sin carpeta</ListItemText>
        </MenuItem>
        {allFolders.map((f) => (
          <MenuItem
            key={f}
            selected={folderMenu?.app.folder === f}
            onClick={() => { if (folderMenu) setPref(folderMenu.app, { folder: f }); setFolderMenu(null); }}
          >
            <ListItemIcon><FolderSimple size={16} weight={folderMenu?.app.folder === f ? 'fill' : 'regular'} /></ListItemIcon>
            <ListItemText>{f}</ListItemText>
          </MenuItem>
        ))}
        <MenuItem
          onClick={() => { if (folderMenu) { setNewFolderFor(folderMenu.app); setNewFolderName(''); } setFolderMenu(null); }}
        >
          <ListItemIcon><FolderSimplePlus size={16} /></ListItemIcon>
          <ListItemText>Nueva carpeta…</ListItemText>
        </MenuItem>
      </Menu>

      <Dialog open={!!newFolderFor} onClose={() => setNewFolderFor(null)}>
        <DialogTitle>Mover «{newFolderFor?.name}» a una carpeta nueva</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            fullWidth
            size="small"
            label="Nombre de la carpeta"
            value={newFolderName}
            onChange={(e) => setNewFolderName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && newFolderName.trim() && newFolderFor) {
                setPref(newFolderFor, { folder: newFolderName.trim() });
                setNewFolderFor(null);
              }
            }}
            sx={{ mt: 1 }}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setNewFolderFor(null)}>Cancelar</Button>
          <Button
            variant="contained"
            disabled={!newFolderName.trim()}
            onClick={() => { if (newFolderFor) setPref(newFolderFor, { folder: newFolderName.trim() }); setNewFolderFor(null); }}
          >
            Mover
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={!!deleteAsk} onClose={() => setDeleteAsk(null)}>
        <DialogTitle>Eliminar «{deleteAsk?.name}»</DialogTitle>
        <DialogContent>
          <Typography>Se eliminará la app del departamento para todo el mundo. No se puede deshacer.</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteAsk(null)}>Cancelar</Button>
          <Button
            color="error"
            variant="contained"
            onClick={() => { if (deleteAsk) act(() => apiService.deleteDepartmentApp(deleteAsk.id))(); setDeleteAsk(null); }}
          >
            Eliminar
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={!!viewer} onClose={() => setViewer(null)} fullScreen>
        <DialogTitle sx={{ display: 'flex', alignItems: 'center', py: 1 }}>
          {viewer?.app.name}
          <Box sx={{ flex: 1 }} />
          <Tooltip title="Cerrar">
            <IconButton onClick={() => setViewer(null)} aria-label="Cerrar la app">
              <CloseIcon />
            </IconButton>
          </Tooltip>
        </DialogTitle>
        <DialogContent sx={{ display: 'flex', p: 0, bgcolor: 'action.hover' }}>
          {viewer && (
            <HtmlAppFrame
              appId={viewer.app.id}
              html={String(viewer.app.spec.html ?? '')}
              title={viewer.app.name}
              requestConfirmation={requestConfirmation}
            />
          )}
        </DialogContent>
      </Dialog>

      {viewer?.sessionId && doSettle && (
        <ConfirmActionDialog
          action={pending[0] ?? null}
          onConfirm={async (a) => doSettle(a, await apiService.confirmWorkspaceAction(viewer.sessionId as string, a.id))}
          onReject={async (a) => {
            await apiService.rejectWorkspaceAction(viewer.sessionId as string, a.id);
            doSettle(a, null);
          }}
        />
      )}
    </Box>
  );
}
