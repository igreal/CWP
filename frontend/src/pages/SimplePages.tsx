import { Box, Card, TextField, Typography, Switch, FormControlLabel } from '@mui/material';
import { useEffect, useState } from 'react';
import { api } from '../api/client';
import UsageBadge from '../components/UsageBadge';

export function InboxPage() {
  return <Typography variant="h6">Mi inbox — sin mensajes todavía</Typography>;
}
export function ChatsPage() {
  return <Typography variant="h6">Chats — sin conversaciones todavía</Typography>;
}

export function DashboardPage() {
  const [usage, setUsage] = useState<any>(null);
  useEffect(() => { api('/api/usage/me').then(setUsage).catch(() => {}); }, []);
  return (
    <Box>
      <Typography variant="h6" sx={{ mb: 2 }}>Centro de mando</Typography>
      {usage && <UsageBadge monthTokens={usage.tokens} monthEur={usage.eur} />}
      <Card sx={{ p: 3, mt: 2 }}>
        <Typography variant="body2" color="text.secondary">
          KPIs de gobierno (gates en plazo, cobertura eval, intervenciones) — pendiente RF-EXT.
        </Typography>
      </Card>
    </Box>
  );
}

export function AuditPage() {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { api('/api/audit').then(setRows).catch(() => {}); }, []);
  return (
    <Box>
      <Typography variant="h6" sx={{ mb: 2 }}>Auditoría</Typography>
      {rows.map(r => (
        <Card key={r.id} sx={{ p: 1.5, mb: .5 }}>
          <Typography variant="body2">
            <b>{r.actor}</b> — {r.action} <small>({r.at})</small>
          </Typography>
        </Card>
      ))}
      {rows.length === 0 && <Typography color="text.secondary">Sin eventos.</Typography>}
    </Box>
  );
}

export function ConfigPage() {
  const [cfg, setCfg] = useState<any>(null);
  const [saved, setSaved] = useState('');
  useEffect(() => { api('/api/config/tenant').then(setCfg).catch(() => {}); }, []);
  if (!cfg) return <Typography>Cargando…</Typography>;
  const put = async (patch: any) => {
    const r = await api('/api/config/tenant', { method: 'PUT', body: JSON.stringify(patch) });
    setCfg(r); setSaved('Guardado'); setTimeout(() => setSaved(''), 1500);
  };
  return (
    <Box sx={{ maxWidth: 520 }}>
      <Typography variant="h6" sx={{ mb: 2 }}>Configuración — {cfg.name}</Typography>
      <Card sx={{ p: 3, display: 'flex', flexDirection: 'column', gap: 2 }}>
        <FormControlLabel label="Gates obligatorios (opt-in por empresa)"
          control={<Switch checked={cfg.gates_enabled}
            onChange={e => put({ gates_enabled: e.target.checked })} />} />
        <FormControlLabel label="Los usuarios pueden crear agentes"
          control={<Switch checked={cfg.user_can_create_agents}
            onChange={e => put({ user_can_create_agents: e.target.checked })} />} />
        <TextField label="Tipo USD→€ (fijo por empresa)" size="small" type="number"
          value={cfg.usd_eur_rate}
          onChange={e => put({ usd_eur_rate: parseFloat(e.target.value) || 0 })} />
        <TextField label="Umbral risk_score (bloqueo)" size="small" type="number"
          value={cfg.risk_score_threshold}
          onChange={e => put({ risk_score_threshold: parseFloat(e.target.value) || 0.8 })} />
        <TextField label="Retención de evidencia (días; 30–2557)" size="small" type="number"
          value={cfg.evidence_retention_days}
          onChange={e => put({ evidence_retention_days: parseInt(e.target.value) || 30 })} />
        {saved && <Typography color="success.main" variant="body2">{saved}</Typography>}
      </Card>
    </Box>
  );
}
