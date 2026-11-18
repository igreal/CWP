import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Chip,
  MenuItem,
  Select,
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import { apiService } from '../services/api';
import { colors, spacing, typography } from '../theme/designTokens';

const mono = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '10.5px',
  letterSpacing: '0.1em',
  textTransform: 'uppercase' as const,
  color: 'text.secondary',
  fontWeight: 600,
};

interface GovConfig {
  gates_enabled: boolean;
  eur_per_usd: number;
  risk_threshold: number;
  evidence_retention_days: number;
  allow_user_agent_creation: boolean;
  otel_enabled: boolean;
  evidence_retention_max_days: number;
}

interface Usage { tokens: number; usd: number; eur: number; calls: number; scope?: string; members?: number }

interface EvalDs {
  id: string; name: string; agent_slug: string | null; enabled: boolean;
  cases: number; policy: { threshold?: number };
  last_run: { score: number; passed: boolean; at: string | null } | null;
}

interface DepGraph { nodes: { id: string; slug: string; name: string }[]; edges: { from: string; to: string; kind: string; detail: string }[] }

function Panel({ title, children, action }: { title: string; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <Box sx={{ border: `1px solid ${colors.border.subtle}`, borderRadius: '12px', bgcolor: colors.background.paper, p: 2, display: 'flex', flexDirection: 'column', gap: 1.5, minWidth: 0 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Typography sx={mono}>{title}</Typography>
        <Box sx={{ ml: 'auto' }}>{action}</Box>
      </Box>
      {children}
    </Box>
  );
}

export function GobiernoPage() {
  const [config, setConfig] = useState<GovConfig | null>(null);
  const [canEditConfig, setCanEditConfig] = useState(false);
  const [usage, setUsage] = useState<{ me?: Usage; team?: Usage; company?: Usage }>({});
  const [usageAgents, setUsageAgents] = useState<{ slug: string; name: string; tokens: number; eur: number }[]>([]);
  const [evals, setEvals] = useState<EvalDs[]>([]);
  const [deps, setDeps] = useState<DepGraph | null>(null);
  const [agents, setAgents] = useState<{ slug: string; name: string }[]>([]);
  const [insightAgent, setInsightAgent] = useState('');
  const [insight, setInsight] = useState<Record<string, Record<string, unknown>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const safe = async <T,>(p: Promise<{ data: T }>) => { try { return (await p).data; } catch { return null; } };
    const [cfg, me, team, company, ags, evs, dp, agList] = await Promise.all([
      safe(apiService.http.get<GovConfig>('/gobierno/config')),
      safe(apiService.http.get<Usage>('/gobierno/usage/me')),
      safe(apiService.http.get<Usage>('/gobierno/usage/team')),
      safe(apiService.http.get<Usage>('/gobierno/usage/company')),
      safe(apiService.http.get<typeof usageAgents>('/gobierno/usage/agents')),
      safe(apiService.http.get<EvalDs[]>('/gobierno/evals')),
      safe(apiService.http.get<DepGraph>('/gobierno/dependencies')),
      safe(apiService.http.get<{ slug: string; name: string }[]>('/platform/agents')),
    ]);
    setConfig(cfg); setCanEditConfig(!!cfg);
    setUsage({ me: me ?? undefined, team: team ?? undefined, company: company ?? undefined });
    setUsageAgents(ags ?? []); setEvals(evs ?? []); setDeps(dp ?? null);
    setAgents(Array.isArray(agList) ? agList : []);
  }, []);

  useEffect(() => { load(); }, [load]);

  const saveConfig = async () => {
    if (!config) return;
    setBusy(true);
    try {
      await apiService.http.put('/gobierno/config', {
        gates_enabled: config.gates_enabled,
        eur_per_usd: config.eur_per_usd,
        risk_threshold: config.risk_threshold,
        evidence_retention_days: config.evidence_retention_days,
        allow_user_agent_creation: config.allow_user_agent_creation,
        otel_enabled: config.otel_enabled,
      });
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? 'No se pudo guardar la configuración');
    } finally { setBusy(false); }
  };

  const runEval = async (id: string) => {
    setBusy(true);
    try { await apiService.http.post(`/gobierno/evals/${id}/run`); await load(); }
    catch (e: any) { setError(e?.response?.data?.detail ?? 'Evaluación fallida'); }
    finally { setBusy(false); }
  };

  const loadInsight = async (slug: string) => {
    setInsightAgent(slug);
    if (!slug) { setInsight(null); return; }
    try { const { data } = await apiService.http.get(`/gobierno/insight/${slug}`); setInsight(data); }
    catch { setInsight(null); }
  };

  const usageCard = (label: string, u?: Usage) => (
    <Box sx={{ flex: 1, border: `1px solid ${colors.border.subtle}`, borderRadius: '10px', p: 1.5, minWidth: 140 }}>
      <Typography sx={mono}>{label}</Typography>
      <Typography sx={{ fontSize: 22, fontWeight: 600 }}>{u ? `${u.eur.toFixed(2)} €` : '—'}</Typography>
      <Typography sx={{ fontSize: 12, color: 'text.secondary' }}>
        {u ? `${u.tokens.toLocaleString()} tokens · ${u.calls} llamadas` : 'sin datos'}
      </Typography>
    </Box>
  );

  const nodeName = (id: string) => deps?.nodes.find((n) => n.id === id)?.slug ?? id.slice(0, 8);

  return (
    <Box sx={{ p: spacing.lg, display: 'flex', flexDirection: 'column', gap: 2, overflow: 'auto' }}>
      <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 2 }}>
        <Typography variant="h6">Gobierno</Typography>
        <Typography sx={mono}>empresa · costes · evaluaciones · dependencias</Typography>
      </Box>
      {error && <Alert severity="warning" onClose={() => setError(null)}>{error}</Alert>}

      <Panel
        title="Consumo en euros (tipo fijo por empresa)"
      >
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap' }}>
          {usageCard('Mi consumo', usage.me)}
          {usageCard(`Equipo${usage.team?.members ? ` (${usage.team.members})` : ''}`, usage.team)}
          {usageCard('Empresa', usage.company)}
        </Box>
        {usageAgents.length > 0 && (
          <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
            {usageAgents.slice(0, 12).map((a) => (
              <Chip key={a.slug} size="small" variant="outlined"
                label={`${a.name ?? a.slug}: ${a.eur.toFixed(2)} €`} />
            ))}
          </Box>
        )}
      </Panel>

      {canEditConfig && config && (
        <Panel
          title="Configuración de gobierno de la empresa"
          action={<Button size="small" variant="contained" disabled={busy} onClick={saveConfig}>Guardar</Button>}
        >
          <Box sx={{ display: 'flex', gap: 3, flexWrap: 'wrap' }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Switch checked={config.gates_enabled} onChange={(e) => setConfig({ ...config, gates_enabled: e.target.checked })} />
              <Typography sx={{ fontSize: 13 }}>Gates obligatorios</Typography>
            </Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Switch checked={config.allow_user_agent_creation} onChange={(e) => setConfig({ ...config, allow_user_agent_creation: e.target.checked })} />
              <Typography sx={{ fontSize: 13 }}>Usuarios crean agentes</Typography>
            </Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Switch checked={config.otel_enabled} onChange={(e) => setConfig({ ...config, otel_enabled: e.target.checked })} />
              <Typography sx={{ fontSize: 13 }}>OTel (fanout al cliente)</Typography>
            </Box>
          </Box>
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField size="small" type="number" label="€ por USD" value={config.eur_per_usd}
              inputProps={{ step: 0.01, min: 0 }} onChange={(e) => setConfig({ ...config, eur_per_usd: Number(e.target.value) })}
              sx={{ width: 130 }} />
            <TextField size="small" type="number" label="Umbral risk_score" value={config.risk_threshold}
              inputProps={{ step: 0.05, min: 0, max: 1 }} onChange={(e) => setConfig({ ...config, risk_threshold: Number(e.target.value) })}
              sx={{ width: 150 }} />
            <TextField size="small" type="number" label={`Retención evidencia (días, máx ${config.evidence_retention_max_days})`}
              value={config.evidence_retention_days}
              inputProps={{ min: 1, max: config.evidence_retention_max_days }}
              onChange={(e) => setConfig({ ...config, evidence_retention_days: Number(e.target.value) })}
              sx={{ width: 260 }} />
          </Box>
        </Panel>
      )}

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 2 }}>
        <Panel title="Evaluaciones (suites)">
          {evals.length === 0 && <Typography sx={{ fontSize: 13, color: 'text.secondary' }}>Sin datasets de evaluación.</Typography>}
          {evals.map((d) => (
            <Box key={d.id} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Typography sx={{ fontSize: 13, flex: 1 }}>
                {d.name}{d.agent_slug ? ` · ${d.agent_slug}` : ''} ({d.cases} casos)
              </Typography>
              {d.last_run && (
                <Chip size="small" color={d.last_run.passed ? 'success' : 'error'} variant="outlined"
                  label={`${Math.round(d.last_run.score * 100)}%`} />
              )}
              <Button size="small" variant="outlined" disabled={busy} onClick={() => runEval(d.id)}>Ejecutar</Button>
            </Box>
          ))}
        </Panel>

        <Panel title="Dependencias entre agentes">
          {(!deps || deps.edges.length === 0) && (
            <Typography sx={{ fontSize: 13, color: 'text.secondary' }}>Sin dependencias detectadas (bus de agentes).</Typography>
          )}
          {deps?.edges.map((e, i) => (
            <Typography key={i} sx={{ fontSize: 13 }}>
              {nodeName(e.from)} → {nodeName(e.to)}
              <Typography component="span" sx={{ fontSize: 11, color: 'text.secondary' }}> · {e.kind}{e.detail ? ` (${e.detail})` : ''}</Typography>
            </Typography>
          ))}
        </Panel>

        <Panel title="Insights materializados (mcp-insight)">
          <Select size="small" value={insightAgent} displayEmpty onChange={(e) => loadInsight(e.target.value)} sx={{ minWidth: 220 }}>
            <MenuItem value="">— elige agente —</MenuItem>
            {agents.map((a) => <MenuItem key={a.slug} value={a.slug}>{a.name}</MenuItem>)}
          </Select>
          {insight && (
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
              {Object.entries(insight).map(([k, v]) => (
                <Box key={k} sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
                  <Typography sx={{ ...mono, minWidth: 130 }}>{k}</Typography>
                  <Typography sx={{ fontSize: 12, fontFamily: typography.fontFamilyMono }}>
                    {Object.entries(v).filter(([kk]) => kk !== 'computed_at').map(([kk, vv]) => `${kk}=${vv}`).join(' · ')}
                  </Typography>
                </Box>
              ))}
            </Box>
          )}
        </Panel>
      </Box>
    </Box>
  );
}
