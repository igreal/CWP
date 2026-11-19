/** CWP10 · F2: apps del departamento (pantallas promovidas con doble firma). */
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, Card, CardActions, CardContent, Chip, Dialog, DialogContent, DialogTitle, IconButton, Tooltip, Typography } from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import { apiService } from '../services/api';
import { DepartmentApp, WorkspaceAction } from '../types/workspace';
import { errorMessage } from '../utils/errorMessage';
import { HtmlAppFrame } from '../components/workspace/HtmlAppFrame';
import { ConfirmActionDialog } from '../components/workspace/ConfirmActionDialog';

const STATUS_LABEL: Record<string, string> = { draft: 'borrador', pending: 'pendiente de firma', published: 'publicada', rejected: 'rechazada' };

type Resolver = { resolve: (v: Record<string, unknown>) => void; reject: (e: Error) => void };

export function DepartmentAppsPage() {
  const navigate = useNavigate();
  const [apps, setApps] = useState<DepartmentApp[]>([]);
  const [canApprove, setCanApprove] = useState(false);
  const [userId, setUserId] = useState('');
  const [error, setError] = useState('');
  const [viewer, setViewer] = useState<{ sessionId: string | null; app: DepartmentApp } | null>(null);
  const [pending, setPending] = useState<WorkspaceAction[]>([]);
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

  const doSettle = viewer ? settle : null;

  return (
    <Box sx={{ p: 3, overflow: 'auto' }}>
      <Typography variant="h5" sx={{ mb: 0.5 }}>Apps del departamento</Typography>
      <Typography sx={{ color: 'text.secondary', mb: 2, fontSize: 14 }}>
        Pantallas y composiciones guardadas desde el lienzo de un agente. Las composiciones HTML se publican al
        guardar; las pantallas conectadas a tools piden la firma de otra persona.
      </Typography>
      {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>{error}</Alert>}
      {apps.length === 0 && <Typography sx={{ color: 'text.secondary' }}>Aún no hay apps. Guarda una pantalla desde el lienzo.</Typography>}
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 2 }}>
        {apps.map((a) => (
          <Card key={a.id} variant="outlined">
            <CardContent>
              <Typography sx={{ fontWeight: 600 }}>{a.name}</Typography>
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
        ))}
      </Box>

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
