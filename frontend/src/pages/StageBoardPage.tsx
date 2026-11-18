import { Box, Button, Card, Chip, Dialog, DialogActions, DialogContent,
         DialogTitle, TextField, Typography } from '@mui/material';
import { useEffect, useState } from 'react';
import { api } from '../api/client';
import { colors } from '../theme/palette';
import UsageBadge from '../components/UsageBadge';

const STAGE_LABEL: Record<string, string> = {
  definicion: 'Definición', analisis: 'Análisis', diseno: 'Diseño',
  pruebas: 'Pruebas', despliegue: 'Despliegue', retirado: 'Retirado',
};

/** RF-UI-BOARD: kanban por etapa con prerequisitos, firmas y badges. */
export default function StageBoardPage() {
  const [board, setBoard] = useState<any>(null);
  const [usage, setUsage] = useState<any>(null);
  const [signDlg, setSignDlg] = useState<any>(null);
  const [comment, setComment] = useState('');
  const [err, setErr] = useState('');
  const load = () => {
    api('/api/stage-board').then(setBoard).catch(e => setErr(e.message));
    api('/api/usage/me').then(setUsage).catch(() => {});
  };
  useEffect(load, []);

  const promote = async (agentId: string, to: string) => {
    setErr('');
    try { await api(`/api/agents/${agentId}/promote`, { method: 'POST', body: JSON.stringify({ to_stage: to }) }); load(); }
    catch (e: any) { setErr(e.message); }
  };
  const sign = async (verdict: string) => {
    try {
      await api(`/api/gates/${signDlg.id}/sign`, {
        method: 'POST',
        body: JSON.stringify({ line: signDlg.required_lines[0], verdict, comment }),
      });
      setSignDlg(null); setComment(''); load();
    } catch (e: any) { setErr(e.message); setSignDlg(null); }
  };

  if (!board) return <Typography>{err || 'Cargando…'}</Typography>;
  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
        <Typography variant="h6">Ciclo de vida</Typography>
        {usage && <UsageBadge monthTokens={usage.tokens} monthEur={usage.eur} />}
      </Box>
      {err && <Typography color="error" variant="body2" sx={{ mb: 1 }}>{err}</Typography>}
      <Box sx={{ display: 'flex', gap: 2, overflowX: 'auto', pb: 2 }}>
        {board.stages.map((stage: string, i: number) => (
          <Box key={stage} sx={{
            minWidth: 220, bgcolor: colors.surface.warm, borderRadius: 2, p: 1.5,
          }}>
            <Typography sx={{ fontSize: 12, fontWeight: 700, textTransform: 'uppercase',
                              color: colors.text.primary, mb: 1 }}>
              {STAGE_LABEL[stage]} · {board.cards[stage].length}
            </Typography>
            <Typography sx={{ fontSize: 10, color: colors.sidebar.textDim, mb: 1.5 }}>
              Exige: {board.requirements[stage].join(' · ')}
            </Typography>
            {board.cards[stage].map((c: any) => (
              <Card key={c.id} sx={{ mb: 1.5, p: 1.5 }}>
                <Typography sx={{ fontWeight: 700, fontSize: 14 }}>{c.name}</Typography>
                <Box sx={{ display: 'flex', gap: .5, flexWrap: 'wrap', my: .8 }}>
                  <Chip size="small" label={c.risk_level}
                    sx={{ bgcolor: c.risk_level === 'alto' ? colors.semantic.error : colors.accent.light,
                          color: c.risk_level === 'alto' ? '#fff' : colors.text.strong, fontSize: 10 }} />
                  {c.blocked && <Chip size="small" label="BLOQUEADO" color="error" sx={{ fontSize: 10 }} />}
                  {c.gate && <Chip size="small" label={`gate ${c.gate.state}`}
                    sx={{ bgcolor: c.gate.red?.length ? colors.semantic.error : colors.accent.main,
                          color: '#fff', fontSize: 10 }} />}
                </Box>
                <Box sx={{ display: 'flex', gap: .5 }}>
                  {i < board.stages.length - 1 && !c.gate && (
                    <Button size="small" variant="outlined" sx={{ fontSize: 10 }}
                      onClick={() => promote(c.id, board.stages[i + 1])}>
                      Promover →
                    </Button>
                  )}
                  {c.gate && c.gate.state === 'cumplido' && (
                    <Button size="small" variant="contained" sx={{ fontSize: 10 }}
                      onClick={() => setSignDlg(c.gate)}>
                      Firmar
                    </Button>
                  )}
                </Box>
              </Card>
            ))}
            {board.cards[stage].length === 0 &&
              <Typography sx={{ fontSize: 11, color: colors.sidebar.textDim, fontStyle: 'italic' }}>—</Typography>}
          </Box>
        ))}
      </Box>
      <Dialog open={!!signDlg} onClose={() => setSignDlg(null)}>
        <DialogTitle>Firmar gate ({signDlg?.required_lines?.[0]})</DialogTitle>
        <DialogContent>
          <TextField autoFocus multiline rows={3} fullWidth required
            label="Comentario (obligatorio)" value={comment}
            onChange={e => setComment(e.target.value)} sx={{ mt: 1, minWidth: 360 }} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => sign('no_ok')} color="error">Rechazar</Button>
          <Button onClick={() => sign('ok')} variant="contained" disabled={!comment.trim()}>
            Firmar
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
