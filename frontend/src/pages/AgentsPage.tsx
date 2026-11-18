import { Box, Button, Card, MenuItem, Select, TextField, Typography } from '@mui/material';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import UsageBadge from '../components/UsageBadge';

export function AgentsPage() {
  const [agents, setAgents] = useState<any[]>([]);
  const [usage, setUsage] = useState<any>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    api('/api/agents').then(setAgents).catch(e => setErr(e.message));
    api('/api/usage/me').then(setUsage).catch(() => {});
  }, []);
  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 2 }}>
        <Typography variant="h6">Agentes</Typography>
        {usage && <UsageBadge monthTokens={usage.tokens} monthEur={usage.eur} />}
      </Box>
      {err && <Typography color="error" variant="body2">{err}</Typography>}
      <Button component={Link} to="/app/agentes/nuevo" variant="contained" sx={{ mb: 2 }}>
        Nuevo agente
      </Button>
      {agents.map(a => (
        <Card key={a.id} sx={{ p: 2, mb: 1, display: 'flex', justifyContent: 'space-between' }}>
          <Box>
            <Typography fontWeight={700}>{a.name} <small>({a.slug})</small></Typography>
            <Typography variant="body2" color="text.secondary">
              etapa: {a.stage} · riesgo: {a.risk_level} · score: {a.risk_score?.toFixed(2)}
              {a.blocked ? ' · BLOQUEADO' : ''}
            </Typography>
          </Box>
        </Card>
      ))}
      {agents.length === 0 && <Typography color="text.secondary">Sin agentes todavía.</Typography>}
    </Box>
  );
}

export function NewAgentPage({ profile }: { profile: string }) {
  const [f, setF] = useState({ slug: '', name: '', mission: '', risk_level: 'minimo' });
  const [ok, setOk] = useState('');
  const [err, setErr] = useState('');
  const up = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <Box sx={{ maxWidth: 560 }}>
      <Typography variant="h6" sx={{ mb: 2 }}>Generador — nuevo agente</Typography>
      <Card sx={{ p: 3, display: 'flex', flexDirection: 'column', gap: 2 }}>
        <TextField label="Slug" value={f.slug} onChange={up('slug')} size="small" />
        <TextField label="Nombre" value={f.name} onChange={up('name')} size="small" />
        <TextField label="Misión" value={f.mission} onChange={up('mission')} multiline rows={3} size="small" />
        <Select value={f.risk_level} onChange={up('risk_level')} size="small">
          {['minimo', 'limitado', 'alto', 'inaceptable'].map(r =>
            <MenuItem key={r} value={r}>riesgo {r}</MenuItem>)}
        </Select>
        {ok && <Typography color="success.main" variant="body2">{ok}</Typography>}
        {err && <Typography color="error" variant="body2">{err}</Typography>}
        <Button variant="contained" disabled={profile === 'admin'}
          title={profile === 'admin' ? 'El administrador no crea agentes de negocio' : ''}
          onClick={async () => {
            setErr(''); setOk('');
            try {
              const r = await api('/api/agents', { method: 'POST', body: JSON.stringify(f) });
              setOk(`Creado ${r.slug} en etapa ${r.stage}`);
            } catch (e: any) { setErr(e.message); }
          }}>Crear en definición</Button>
      </Card>
    </Box>
  );
}
