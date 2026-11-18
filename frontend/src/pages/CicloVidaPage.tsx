import { useCallback, useEffect, useState } from 'react';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import CancelOutlinedIcon from '@mui/icons-material/CancelOutlined';
import DrawOutlinedIcon from '@mui/icons-material/DrawOutlined';
import FlagOutlinedIcon from '@mui/icons-material/FlagOutlined';
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  MenuItem,
  Select,
  TextField,
  Typography,
} from '@mui/material';
import { apiService } from '../services/api';
import { colors, spacing, typography } from '../theme/designTokens';

const STAGE_LABELS: Record<string, string> = {
  definicion: 'Definición',
  analisis: 'Análisis',
  diseno: 'Diseño',
  pruebas: 'Pruebas',
  despliegue: 'Despliegue',
  retirado: 'Retirado',
};

const RISK_LABELS: Record<string, string> = {
  minimo: 'Mínimo',
  limitado: 'Limitado',
  alto: 'Alto',
  inaceptable: 'Inaceptable',
};

const LINE_LABELS: Record<string, string> = {
  negocio: 'Negocio',
  cumplimiento: 'Cumplimiento',
  auditoria: 'Auditoría',
};

const mono = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '10.5px',
  letterSpacing: '0.1em',
  textTransform: 'uppercase' as const,
  color: 'text.secondary',
  fontWeight: 600,
};

interface GateSummary {
  id: string;
  state: string;
  to_stage: string;
  prereqs_red: number;
  lines_signed: number;
  lines_required: number;
}

interface BoardCard {
  id: string;
  slug: string;
  name: string;
  icon: string | null;
  owner: string | null;
  stage: string;
  risk_level: string | null;
  risk_score: number;
  blocked: boolean;
  release: string | null;
  gate: GateSummary | null;
  month_tokens: number;
  month_eur: number;
}

interface Board {
  stages: string[];
  columns: Record<string, BoardCard[]>;
}

interface Prereq { key: string; label: string; ok: boolean; detail: string }
interface Signature { line: string; action: string; user: string; comment: string | null; at: string | null }

interface AgentDetail {
  agent: { id: string; slug: string; name: string };
  stage: string;
  risk_level: string | null;
  risk_score: number;
  blocked: boolean;
  release: { id: string; version: string; instructions_hash: string } | null;
  gate: {
    id: string;
    state: string;
    from_stage: string;
    to_stage: string;
    prerequisites: Prereq[];
    required_lines: string[];
    signatures: Signature[];
  } | null;
}

function gateChip(g: GateSummary) {
  if (g.state === 'pendiente')
    return <Chip size="small" color="error" variant="outlined" label={`gate · ${g.prereqs_red} rojo(s)`} />;
  if (g.state === 'cumplido')
    return <Chip size="small" color="warning" variant="outlined" label={`firmas ${g.lines_signed}/${g.lines_required}`} />;
  return <Chip size="small" variant="outlined" label={g.state} />;
}

export function CicloVidaPage() {
  const [board, setBoard] = useState<Board | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<AgentDetail | null>(null);
  const [detailSlug, setDetailSlug] = useState<string | null>(null);
  const [toStage, setToStage] = useState<string>('');
  const [comment, setComment] = useState('');
  const [riskLevel, setRiskLevel] = useState<string>('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data } = await apiService.http.get<Board>('/lifecycle/board');
      setBoard(data);
    } catch {
      setError('No se pudo cargar el ciclo de vida');
    }
  }, []);

  const loadDetail = useCallback(async (slug: string) => {
    const { data } = await apiService.http.get<AgentDetail>(`/lifecycle/agents/${slug}`);
    setDetail(data);
    setRiskLevel(data.risk_level ?? '');
    setToStage('');
    setComment('');
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (detailSlug) loadDetail(detailSlug); }, [detailSlug, loadDetail]);

  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      if (detailSlug) await loadDetail(detailSlug);
      await load();
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? 'Operación rechazada');
    } finally {
      setBusy(false);
    }
  };

  const gate = detail?.gate ?? null;
  const prereqsOk = gate ? gate.prerequisites.every((p) => p.ok) : false;
  const signedLines = new Set((gate?.signatures ?? []).filter((s) => s.action === 'firmado').map((s) => s.line));
  const nextStages = board?.stages.slice((board.stages.indexOf(detail?.stage ?? '') + 1), (board?.stages.indexOf(detail?.stage ?? '') + 2)) ?? [];

  return (
    <Box sx={{ p: spacing.lg, display: 'flex', flexDirection: 'column', gap: 2, height: '100%', overflow: 'hidden' }}>
      <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 2 }}>
        <Typography variant="h6">Ciclo de vida</Typography>
        <Typography sx={mono}>stage board · releases · gates</Typography>
      </Box>
      {error && <Alert severity="warning" onClose={() => setError(null)}>{error}</Alert>}

      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(180px, 1fr))', gap: 1.5, flex: 1, overflow: 'auto', minHeight: 0 }}>
        {board?.stages.map((stage) => (
          <Box key={stage} sx={{ display: 'flex', flexDirection: 'column', gap: 1, minWidth: 0 }}>
            <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1, px: 0.5 }}>
              <Typography sx={mono}>{STAGE_LABELS[stage] ?? stage}</Typography>
              <Typography sx={{ ...mono, color: colors.accent.main }}>
                {board.columns[stage]?.length ?? 0}
              </Typography>
            </Box>
            {(board.columns[stage] ?? []).map((a) => (
              <Box
                key={a.id}
                onClick={() => setDetailSlug(a.slug)}
                sx={{
                  p: 1.5, borderRadius: '10px', cursor: 'pointer',
                  border: `1px solid ${colors.border.subtle}`,
                  bgcolor: colors.background.paper,
                  display: 'flex', flexDirection: 'column', gap: 0.75,
                  '&:hover': { borderColor: colors.border.strong },
                }}
              >
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                  <Typography sx={{ fontSize: 16 }}>{a.icon ?? '🤖'}</Typography>
                  <Typography sx={{ fontWeight: 600, fontSize: 13, flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {a.name}
                  </Typography>
                </Box>
                <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
                  {a.blocked && <Chip size="small" color="error" label="bloqueado" />}
                  {a.risk_level && (
                    <Chip size="small" variant="outlined" color={a.risk_level === 'alto' || a.risk_level === 'inaceptable' ? 'error' : 'default'} label={RISK_LABELS[a.risk_level] ?? a.risk_level} />
                  )}
                  {a.gate && gateChip(a.gate)}
                </Box>
                <Typography sx={{ ...mono, fontSize: '9.5px', textTransform: 'none', letterSpacing: 0 }}>
                  {a.release ?? 'sin release'} · {a.month_tokens.toLocaleString()} tok · {a.month_eur.toFixed(2)} €
                </Typography>
              </Box>
            ))}
          </Box>
        ))}
      </Box>

      <Dialog open={!!detailSlug && !!detail} onClose={() => setDetailSlug(null)} maxWidth="sm" fullWidth>
        {detail && (
          <>
            <DialogTitle sx={{ pb: 1 }}>
              <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1.5 }}>
                {detail.agent.name}
                <Typography component="span" sx={mono}>{detail.agent.slug}</Typography>
              </Box>
            </DialogTitle>
            <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
                <Chip label={STAGE_LABELS[detail.stage] ?? detail.stage} size="small" />
                {detail.release && <Chip label={`${detail.release.version} · hash ${detail.release.instructions_hash.slice(0, 8)}`} size="small" variant="outlined" />}
                {detail.blocked && <Chip label="bloqueado por risk_score" color="error" size="small" />}
              </Box>

              <Box>
                <Typography sx={mono}>Riesgo declarado</Typography>
                <Box sx={{ display: 'flex', gap: 1, mt: 0.5 }}>
                  <Select size="small" value={riskLevel} displayEmpty onChange={(e) => setRiskLevel(e.target.value)} sx={{ minWidth: 140 }}>
                    <MenuItem value="">sin clasificar</MenuItem>
                    {Object.keys(RISK_LABELS).map((r) => <MenuItem key={r} value={r}>{RISK_LABELS[r]}</MenuItem>)}
                  </Select>
                  <Button size="small" variant="outlined" disabled={busy || !riskLevel || riskLevel === detail.risk_level}
                    onClick={() => act(() => apiService.http.patch(`/lifecycle/agents/${detail.agent.slug}/risk`, { risk_level: riskLevel, justification: comment }))}>
                    Guardar
                  </Button>
                </Box>
              </Box>

              {gate ? (
                <Box sx={{ border: `1px solid ${colors.border.subtle}`, borderRadius: '10px', p: 1.5, display: 'flex', flexDirection: 'column', gap: 1 }}>
                  <Typography sx={mono}>
                    <FlagOutlinedIcon sx={{ fontSize: 13, verticalAlign: '-2px', mr: 0.5 }} />
                    gate {STAGE_LABELS[gate.from_stage]} → {STAGE_LABELS[gate.to_stage]} · {gate.state}
                  </Typography>
                  {gate.prerequisites.map((p) => (
                    <Box key={p.key} sx={{ display: 'flex', alignItems: 'center', gap: 1, pl: 0.5 }}>
                      {p.ok
                        ? <CheckCircleOutlineIcon sx={{ fontSize: 16, color: 'success.main' }} />
                        : <CancelOutlinedIcon sx={{ fontSize: 16, color: 'error.main' }} />}
                      <Typography sx={{ fontSize: 13, flex: 1 }}>{p.label}</Typography>
                      {!!p.detail && <Typography sx={{ fontSize: 11, color: 'text.secondary' }}>{p.detail}</Typography>}
                    </Box>
                  ))}
                  <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mt: 0.5 }}>
                    {gate.required_lines.map((l) => (
                      <Chip
                        key={l} size="small" variant={signedLines.has(l) ? 'filled' : 'outlined'}
                        color={signedLines.has(l) ? 'success' : 'warning'}
                        icon={<DrawOutlinedIcon sx={{ fontSize: 14 }} />}
                        label={signedLines.has(l)
                          ? `${LINE_LABELS[l] ?? l} ✓ ${gate.signatures.find((s) => s.line === l && s.action === 'firmado')?.user ?? ''}`
                          : `${LINE_LABELS[l] ?? l} pendiente`}
                      />
                    ))}
                  </Box>
                  <TextField size="small" fullWidth placeholder="Comentario de firma / justificación" value={comment} onChange={(e) => setComment(e.target.value)} />
                  <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                    {!prereqsOk && (
                      <Button size="small" variant="outlined" disabled={busy}
                        onClick={() => act(() => apiService.http.post(`/lifecycle/gates/${gate.id}/recheck`))}>
                        Reevaluar requisitos
                      </Button>
                    )}
                    {gate.required_lines.filter((l) => !signedLines.has(l)).map((l) => (
                      <Button
                        key={l} size="small" variant="contained" disabled={busy || !prereqsOk}
                        onClick={() => act(() => apiService.http.post(`/lifecycle/gates/${gate.id}/sign`, { line: l, comment }))}>
                        Firmar {LINE_LABELS[l] ?? l}
                      </Button>
                    ))}
                    <Button size="small" color="error" variant="text" disabled={busy}
                      onClick={() => act(() => apiService.http.post(`/lifecycle/gates/${gate.id}/reject`, { reason: comment }))}>
                      Rechazar
                    </Button>
                  </Box>
                </Box>
              ) : nextStages.length > 0 && detail.stage !== 'retirado' ? (
                <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
                  <Typography sx={mono}>Promover a</Typography>
                  <Select size="small" value={toStage} displayEmpty onChange={(e) => setToStage(e.target.value)} sx={{ minWidth: 140 }}>
                    <MenuItem value="">—</MenuItem>
                    {[...nextStages, 'retirado'].map((s) => <MenuItem key={s} value={s}>{STAGE_LABELS[s]}</MenuItem>)}
                  </Select>
                  <Button size="small" variant="outlined" disabled={busy || !toStage}
                    onClick={() => act(() => apiService.http.post(`/lifecycle/agents/${detail.agent.slug}/promote`, { to_stage: toStage }))}>
                    Abrir gate
                  </Button>
                </Box>
              ) : null}
            </DialogContent>
            <DialogActions>
              <Button size="small" onClick={() => setDetailSlug(null)}>Cerrar</Button>
            </DialogActions>
          </>
        )}
      </Dialog>
    </Box>
  );
}
