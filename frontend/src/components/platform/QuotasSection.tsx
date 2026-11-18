/** CWP 5.0 · Runtime 24/7 (superadmin): concurrencia y gasto de IA diario por empresa, y pausa. */
import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material';
import { AdminTenant, platformApi } from '../../services/platformApi';
import { QuotaStatus, workspaceApi } from '../../services/workspaceApi';
import { errorMessage } from '../../utils/errorMessage';

export function QuotasSection({ onError }: { onError: (m: string) => void }) {
  const [tenants, setTenants] = useState<AdminTenant[] | null>(null);
  const [status, setStatus] = useState<Record<string, QuotaStatus>>({});

  const load = useCallback(async () => {
    try {
      const ts = await platformApi.tenants();
      setTenants(ts);
      const entries = await Promise.all(
        ts.map(async (t) => [t.id, await workspaceApi.quotas(t.id).catch(() => null)] as const),
      );
      setStatus(Object.fromEntries(entries.filter(([, v]) => v)) as Record<string, QuotaStatus>);
    } catch (e) {
      onError(errorMessage(e));
    }
  }, [onError]);
  useEffect(() => {
    void load();
  }, [load]);

  return (
    <>
      <Alert severity="info" sx={{ mb: 2 }}>
        Los agentes de todas las empresas y departamentos trabajan siempre (servicio <code>worker</code>), haya o no
        alguien conectado: ciclos, tareas programadas, colas continuas, eventos MCP, expedientes y mensajería. Las
        cuotas evitan que una empresa acapare el servidor; al superar el gasto diario sus agentes se pausan hasta el día
        siguiente.
      </Alert>
      {!tenants ? (
        <CircularProgress />
      ) : (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Empresa</TableCell>
                <TableCell align="right">En ejecución</TableCell>
                <TableCell>Máx. simultáneos</TableCell>
                <TableCell align="right">Gasto IA hoy</TableCell>
                <TableCell>Límite diario (céntimos, 0 = sin límite)</TableCell>
                <TableCell>Agentes</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {tenants.map((t) => (
                <QuotaRow key={t.id} tenant={t} status={status[t.id]} onSaved={(s) => setStatus((m) => ({ ...m, [t.id]: s }))} onError={onError} />
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}
    </>
  );
}

function QuotaRow({
  tenant,
  status,
  onSaved,
  onError,
}: {
  tenant: AdminTenant;
  status?: QuotaStatus;
  onSaved: (s: QuotaStatus) => void;
  onError: (m: string) => void;
}) {
  const [conc, setConc] = useState(String(status?.max_concurrentes ?? ''));
  const [budget, setBudget] = useState(String(status?.presupuesto_diario_cents ?? ''));
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setConc(String(status?.max_concurrentes ?? ''));
    setBudget(String(status?.presupuesto_diario_cents ?? ''));
  }, [status?.max_concurrentes, status?.presupuesto_diario_cents]);

  const save = async (paused?: boolean) => {
    setBusy(true);
    try {
      onSaved(
        await workspaceApi.setQuotas(tenant.id, {
          max_concurrentes: conc === '' ? undefined : Number(conc),
          presupuesto_diario_cents: budget === '' ? undefined : Number(budget),
          ...(paused === undefined ? {} : { pausada: paused }),
        }),
      );
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <TableRow hover>
      <TableCell>
        <Typography variant="body2" fontWeight={600}>
          {tenant.nombre}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          {tenant.slug}
        </Typography>
      </TableCell>
      <TableCell align="right">{status?.activos ?? '—'}</TableCell>
      <TableCell>
        <TextField size="small" type="number" value={conc} onChange={(e) => setConc(e.target.value)} sx={{ width: 90 }} inputProps={{ min: 1, max: 64 }} />
      </TableCell>
      <TableCell align="right">{status ? (status.gasto_hoy_cents / 100).toFixed(2) : '—'}</TableCell>
      <TableCell>
        <TextField size="small" type="number" value={budget} onChange={(e) => setBudget(e.target.value)} sx={{ width: 130 }} inputProps={{ min: 0 }} />
      </TableCell>
      <TableCell>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Switch size="small" checked={!status?.pausada} disabled={busy} onChange={(e) => void save(!e.target.checked)} />
          {status?.pausada ? (
            <Chip size="small" color="warning" label={status.motivo || 'En pausa'} />
          ) : (
            <Chip size="small" color="success" label="Trabajando 24/7" />
          )}
        </Box>
      </TableCell>
      <TableCell align="right">
        <Button size="small" onClick={() => void save()} disabled={busy}>
          Guardar
        </Button>
      </TableCell>
    </TableRow>
  );
}
