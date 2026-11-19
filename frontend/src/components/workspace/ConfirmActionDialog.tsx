/** Diálogo único de confirmación: ninguna escritura sale de CWP sin que el usuario la vea y la acepte. */
import { useState } from 'react';
import { Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Typography } from '@mui/material';
import { WorkspaceAction } from '../../types/workspace';

const RISK_COLOR = { bajo: 'success', medio: 'info', alto: 'warning', critico: 'error' } as const;

function ArgValue({ value }: { value: unknown }) {
  const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  return (
    <Box component="pre" sx={{ m: 0, maxHeight: 220, overflow: 'auto', whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 12 }}>
      {text}
    </Box>
  );
}

export function ConfirmActionDialog({
  action,
  onConfirm,
  onReject,
}: {
  action: WorkspaceAction | null;
  onConfirm: (action: WorkspaceAction) => Promise<void>;
  onReject: (action: WorkspaceAction) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!action) return null;
  const run = async (fn: (a: WorkspaceAction) => Promise<void>) => {
    setBusy(true);
    setError('');
    try {
      await fn(action);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo completar la acción.');
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open maxWidth="md" fullWidth aria-labelledby="confirm-action-title">
      <DialogTitle id="confirm-action-title">Confirmar acción</DialogTitle>
      <DialogContent dividers>
        <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap', mb: 1.5 }}>
          <Typography sx={{ fontWeight: 600 }}>{action.tool}</Typography>
          <Chip size="small" label={action.server} />
          <Chip size="small" color={RISK_COLOR[action.risk_level] ?? 'warning'} label={`riesgo ${action.risk_level}`} />
          <Chip size="small" variant="outlined" label={action.origin === 'agent' ? 'propuesta del agente' : 'desde pantalla'} />
        </Box>
        {action.risk_reasons.length > 0 && (
          <Alert severity={action.risk_level === 'critico' ? 'error' : 'warning'} sx={{ mb: 1.5 }}>
            {action.risk_reasons.join(' · ')}
          </Alert>
        )}
        {Object.entries(action.arguments).map(([k, v]) => (
          <Box key={k} sx={{ mb: 1 }}>
            <Typography sx={{ fontSize: 12, color: 'text.secondary' }}>{k}</Typography>
            <ArgValue value={v} />
          </Box>
        ))}
        {error && <Alert severity="error">{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button disabled={busy} onClick={() => void run(onReject)}>Rechazar</Button>
        <Button disabled={busy} variant="contained" onClick={() => void run(onConfirm)}>
          {busy ? 'Ejecutando…' : 'Confirmar y ejecutar'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
