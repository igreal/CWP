/**
 * Línea temporal de un caso reconstruido: un carril por sistema, un punto por evento.
 * Verde = en el sistema oficial, ámbar = fuera de él, gris = anclado por tiempo (registro paralelo).
 */
import { Box, Chip, Stack, Typography } from '@mui/material';
import { useMemo } from 'react';
import { colors, typography } from '../../theme/designTokens';
import type { CaseTimeline as CaseTimelineData } from '../../services/spiderApi';

const SYSTEM_LABEL: Record<string, string> = {
  correo: 'Correo',
  sharepoint: 'SharePoint',
  jira: 'Jira',
  ficheros: 'Carpetas',
};

export function CaseTimeline({ data }: { data: CaseTimelineData }) {
  const layout = useMemo(() => {
    const evs = data.eventos.filter((e) => e.ts);
    const systems = Array.from(new Set(evs.map((e) => e.sistema || 'otros')));
    const order = ['correo', 'sharepoint', 'ficheros', 'jira'];
    systems.sort((a, b) => (order.indexOf(a) + 10) % 20 - (order.indexOf(b) + 10) % 20);
    const t0 = evs.length ? new Date(evs[0].ts).getTime() : 0;
    const t1 = evs.length ? new Date(evs[evs.length - 1].ts).getTime() : 1;
    return { evs, systems, t0, span: Math.max(1, t1 - t0) };
  }, [data]);

  const W = 960;
  const left = 110;
  const laneH = 56;
  const top = 30;
  const H = top + layout.systems.length * laneH + 34;
  const x = (ts: string) => left + 14 + ((new Date(ts).getTime() - layout.t0) / layout.span) * (W - left - 40);
  const days = Math.ceil(layout.span / 86400000);
  const ticks = Array.from({ length: Math.min(days, 12) + 1 }, (_, i) => i * Math.max(1, Math.ceil(days / 12)));

  return (
    <Box>
      <Box sx={{ overflowX: 'auto', border: `1px solid ${colors.border.subtle}`, borderRadius: 1, p: 1 }}>
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', minWidth: 760, display: 'block' }} role="img"
          aria-label={`Línea temporal del caso ${data.clave}`}>
          {ticks.map((d) => {
            const px = left + 14 + ((d * 86400000) / layout.span) * (W - left - 40);
            if (px > W - 20) return null;
            return (
              <g key={d}>
                <line x1={px} x2={px} y1={top - 6} y2={H - 30} stroke={colors.border.subtle} strokeDasharray="2 4" />
                <text x={px} y={top - 12} fontSize={10} fill={colors.text.secondary} textAnchor="middle"
                  fontFamily={typography.fontFamilyMono}>+{d} d</text>
              </g>
            );
          })}
          {layout.systems.map((s, i) => (
            <g key={s}>
              <rect x={left} y={top + i * laneH} width={W - left - 10} height={laneH - 8} rx={4}
                fill="transparent" stroke={colors.border.subtle} />
              <text x={8} y={top + i * laneH + laneH / 2} fontSize={13} fill={colors.text.primary}
                fontFamily={typography.fontFamily}>{SYSTEM_LABEL[s] || s}</text>
            </g>
          ))}
          {layout.evs.map((e, idx) => {
            const lane = layout.systems.indexOf(e.sistema || 'otros');
            const cy = top + lane * laneH + (laneH - 8) / 2;
            const fill = e.anclado ? colors.text.disabled : e.oficial ? colors.success.main : colors.warning.main;
            return (
              <g key={e.id}>
                <circle cx={x(e.ts)} cy={cy} r={8} fill={fill} fillOpacity={0.25} stroke={fill} strokeWidth={2}>
                  <title>
                    {`${new Date(e.ts).toLocaleString('es-ES')} · ${e.actividad}\n` +
                      `${e.actor ? `${e.actor.seudonimo}${e.actor.puesto ? ` (${e.actor.puesto})` : e.actor.tipo === 'externo' ? ' (externo)' : ''}` : '—'}` +
                      `${e.paso ? `\nPaso oficial: ${e.paso}` : ''}${e.anclado ? '\nAnclado por tiempo y persona' : ''}`}
                  </title>
                </circle>
                <text x={x(e.ts)} y={cy + 4} fontSize={9} fill={colors.text.primary} textAnchor="middle"
                  fontFamily={typography.fontFamilyMono}>{idx + 1}</text>
              </g>
            );
          })}
          <text x={left} y={H - 10} fontSize={11} fill={colors.text.secondary} fontFamily={typography.fontFamily}>
            Duración {data.duracion} · {layout.evs.length} eventos
          </text>
        </svg>
      </Box>
      <Stack direction="row" spacing={1} sx={{ mt: 1 }} flexWrap="wrap" useFlexGap>
        <Chip size="small" label="En el sistema oficial" sx={{ borderColor: colors.success.main }} variant="outlined" />
        <Chip size="small" label="Fuera del sistema oficial" sx={{ borderColor: colors.warning.main }} variant="outlined" />
        <Chip size="small" label="Anclado por tiempo (registro paralelo)" variant="outlined" />
      </Stack>
      <Box component="ol" sx={{ pl: 3, mt: 2, mb: 0 }}>
        {layout.evs.map((e) => (
          <Typography component="li" key={e.id} variant="body2" sx={{ mb: 0.5 }}>
            <Box component="span" sx={{ fontFamily: typography.fontFamilyMono, color: colors.text.secondary, mr: 1 }}>
              {new Date(e.ts).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}
            </Box>
            {e.actividad}
            {e.paso ? <Chip size="small" label={`paso: ${e.paso}`} sx={{ ml: 1 }} /> : null}
            <Box component="span" sx={{ color: colors.text.secondary, ml: 1 }}>
              {e.actor ? `${e.actor.seudonimo}${e.actor.puesto ? ` · ${e.actor.puesto}` : e.actor.tipo === 'externo' ? ` · externo (${e.actor.dominio})` : ''}` : ''}
              {e.artefacto?.titulo ? ` · «${e.artefacto.titulo}»` : ''}
            </Box>
          </Typography>
        ))}
      </Box>
    </Box>
  );
}
