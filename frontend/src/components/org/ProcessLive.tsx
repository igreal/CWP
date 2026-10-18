/**
 * Procesos en vivo: panel del paso (agente, skills, trabajo y bloqueos) y tabla de instancias.
 */
import { useMemo, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import { Box, Link, Stack, Typography } from '@mui/material';
import { colors, typography } from '../../theme/designTokens';
import type { ProcessDetail, ProcessStepOut } from '../../types/org';
import type { LiveActivity, LiveBlock, LiveFase, LiveInstance, LiveLink, LiveStep, ProcessLive } from '../../types/processLive';
import { LIVE_STATE } from './SwimlaneDiagram';
import { MonoLabel, Tag } from './orgUi';
import { Sonny, sonnyForAgentState } from '../sonny/Sonny';

export const FASE_LABEL: Record<LiveFase, string> = {
  bloqueado: 'Bloqueada',
  en_ejecucion: 'En ejecución',
  pendiente: 'Pendiente',
  hecho: 'Terminada',
  descartado: 'Descartada',
};

const AGENT_STATE_LABEL: Record<string, string> = {
  trabajando: 'Trabajando',
  sin_saldo: 'Sin saldo de IA (€)',
  bloqueado: 'Bloqueado (problema técnico)',
  esperando_persona: 'En espera de una persona',
  terminado: 'Tarea terminada',
  en_cola: 'Con trabajo en cola',
  disponible: 'Disponible',
  pausado: 'Pausado',
};

const TIPO_LABEL: Record<string, string> = {
  ciclo: 'Ciclo',
  mensaje: 'Mensaje',
  aviso: 'Aviso',
  consulta: 'Consulta',
  programada: 'Tarea programada',
  encargo: 'Encargo',
  expediente: 'Expediente',
  instancia: 'Pieza',
  persona: 'Espera a persona',
};

export function linkFor(l: LiveLink | null): string | null {
  if (!l) return null;
  switch (l.tipo) {
    case 'ciclo':
      return `/app/inbox/runs/${l.id}`;
    case 'consulta':
      return `/app/inbox/chats/${l.id}`;
    case 'mensaje':
      return `/app/mensajeria?m=${l.id}`;
    case 'expediente':
      return `/app/expedientes/${l.id}`;
    case 'programada':
      return '/app/programadas';
    case 'aviso':
      return '/app/inbox';
    default:
      return null;
  }
}

export function ago(iso: string | null | undefined): string {
  if (!iso) return '—';
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return 'ahora';
  if (s < 3600) return `hace ${Math.round(s / 60)} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  return `hace ${Math.round(s / 86400)} d`;
}

function faseTone(f: LiveFase): 'alert' | 'warning' | 'ok' | 'strong' | 'neutral' {
  return f === 'bloqueado' ? 'alert' : f === 'pendiente' ? 'warning' : f === 'hecho' ? 'ok' : f === 'en_ejecucion' ? 'strong' : 'neutral';
}

export function FaseTag({ fase }: { fase: LiveFase }) {
  return (
    <Tag tone={faseTone(fase)} sx={fase === 'en_ejecucion' ? { color: colors.info.main, borderColor: colors.info.main } : undefined}>
      {FASE_LABEL[fase]}
    </Tag>
  );
}

// ─────────────────────────── panel del paso ───────────────────────────

export function LiveStepPanel({
  step,
  live,
  instances,
  laneName,
  onClose,
  onSelectInstance,
}: {
  step: ProcessStepOut;
  live: LiveStep | null;
  instances: LiveInstance[];
  laneName: string;
  onClose: () => void;
  onSelectInstance: (ref: string) => void;
}) {
  const st = LIVE_STATE[live?.estado ?? 'inactivo'];
  const here = instances.filter((i) => i.paso === step.key && i.fase !== 'hecho' && i.fase !== 'descartado');
  const c = live?.contadores;
  const declared = step.skills ?? [];
  const extra = (step.agent_skills ?? []).filter((a) => !declared.some((d) => d.slug === a.slug));
  return (
    <Box sx={{ border: `1px solid ${st.color}`, borderLeft: `4px solid ${st.color}`, borderRadius: '12px', p: 5 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="baseline">
        <MonoLabel>
          {laneName} · <span style={{ color: st.color }}>{st.label.toUpperCase()}</span>
        </MonoLabel>
        <Link component="button" variant="body2" onClick={onClose} sx={{ color: colors.text.secondary }}>
          Cerrar
        </Link>
      </Stack>
      <Typography sx={{ fontSize: '18px', mt: 1 }}>{step.name}</Typography>
      {step.description && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1, whiteSpace: 'pre-line' }}>
          {step.description}
        </Typography>
      )}

      {/* Contadores */}
      {c && (
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(5, minmax(0,1fr))', gap: 3, mt: 4 }}>
          <Counter n={c.ejecutadas} label="Ejecutadas" color={colors.success.main} />
          <Counter n={c.en_ejecucion} label="En ejecución" color={colors.info.main} />
          <Counter n={c.pendientes} label="Pendientes" color={colors.warning.main} />
          <Counter n={c.bloqueadas} label="Bloqueos" color={colors.error.main} />
          <Counter n={c.instancias} label="Piezas aquí" color={colors.text.primary} />
        </Box>
      )}

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 6, mt: 5 }}>
        {/* Agente y skills */}
        <Box>
          <MonoLabel>Digital worker</MonoLabel>
          {step.agent ? (
            <Stack direction="row" spacing={2} alignItems="center" sx={{ mt: 1.5 }}>
              <Sonny seed={live?.agente?.sonny || step.agent.sonny || step.agent.slug} mood={sonnyForAgentState(live?.agente?.estado)} size={36} />
              <Link component={RouterLink} to={`/app/agentes?slug=${step.agent.slug}`} underline="hover" sx={{ color: colors.text.primary }}>
                {step.agent.name}
              </Link>
              <Typography variant="caption" color="text.secondary">
                {AGENT_STATE_LABEL[live?.agente?.estado ?? ''] ?? '—'} · {ago(live?.agente?.ultima_actividad)}
                {live?.agente?.tokens_hoy ? ` · ${live.agente.tokens_hoy.toLocaleString('es-ES')} tokens hoy` : ''}
              </Typography>
            </Stack>
          ) : (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
              Paso de persona o sin agente asignado.
            </Typography>
          )}
          <MonoLabel sx={{ display: 'block', mt: 4 }}>Skills del paso</MonoLabel>
          <Stack direction="row" flexWrap="wrap" useFlexGap spacing={1.5} sx={{ mt: 1.5 }}>
            {declared.length ? (
              declared.map((sk) => (
                <Tag key={sk.slug} tone={sk.del_agente === false && step.agent ? 'alert' : 'strong'}>
                  {sk.name}
                  {sk.del_agente === false && step.agent ? ' · no concedida' : ''}
                </Tag>
              ))
            ) : (
              <Typography variant="body2" color="text.secondary">—</Typography>
            )}
          </Stack>
          {extra.length > 0 && (
            <>
              <MonoLabel sx={{ display: 'block', mt: 3 }}>Otras skills del agente</MonoLabel>
              <Stack direction="row" flexWrap="wrap" useFlexGap spacing={1.5} sx={{ mt: 1.5 }}>
                {extra.map((sk) => (
                  <Tag key={sk.slug}>{sk.name}</Tag>
                ))}
              </Stack>
            </>
          )}
          {step.tools.length > 0 && (
            <>
              <MonoLabel sx={{ display: 'block', mt: 3 }}>Herramientas</MonoLabel>
              <Typography variant="body2" sx={{ mt: 1 }}>{step.tools.join(', ')}</Typography>
            </>
          )}
          {step.sla && (
            <>
              <MonoLabel sx={{ display: 'block', mt: 3 }}>SLA</MonoLabel>
              <Typography variant="body2" sx={{ mt: 1 }}>{step.sla}</Typography>
            </>
          )}
        </Box>

        {/* Piezas en el paso */}
        <Box>
          <MonoLabel>Piezas en este paso · {here.length}</MonoLabel>
          <Stack spacing={1} sx={{ mt: 1.5 }}>
            {here.length ? (
              here.slice(0, 12).map((i) => (
                <Stack key={i.ref} direction="row" spacing={2} alignItems="center" sx={{ minWidth: 0 }}>
                  <Link component="button" onClick={() => onSelectInstance(i.ref)} sx={{ fontFamily: typography.fontFamilyMono, fontSize: '12px' }}>
                    {i.ref}
                  </Link>
                  <Typography variant="body2" noWrap sx={{ flex: 1, minWidth: 0 }} title={i.titulo}>
                    {i.titulo || i.estado}
                  </Typography>
                  <FaseTag fase={i.fase} />
                </Stack>
              ))
            ) : (
              <Typography variant="body2" color="text.secondary">Ninguna.</Typography>
            )}
          </Stack>
        </Box>
      </Box>

      {/* Bloqueos */}
      <Box sx={{ mt: 5 }}>
        <MonoLabel sx={{ color: live?.bloqueos.length ? colors.error.main : undefined }}>Bloqueos · {live?.bloqueos.length ?? 0}</MonoLabel>
        <Stack spacing={1.5} sx={{ mt: 1.5 }}>
          {live?.bloqueos.length ? live.bloqueos.map((b, k) => <BlockRow key={k} b={b} />) : (
            <Typography variant="body2" color="text.secondary">Sin bloqueos.</Typography>
          )}
        </Stack>
      </Box>

      {/* Actividad */}
      <Box sx={{ mt: 5 }}>
        <MonoLabel>Trabajo reciente del agente en este paso</MonoLabel>
        <Stack spacing={1} sx={{ mt: 1.5 }}>
          {live?.actividad.length ? live.actividad.map((a, k) => <ActivityRow key={k} a={a} />) : (
            <Typography variant="body2" color="text.secondary">Sin actividad en la ventana.</Typography>
          )}
        </Stack>
      </Box>
    </Box>
  );
}

function Counter({ n, label, color }: { n: number; label: string; color: string }) {
  return (
    <Box>
      <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '22px', color: n ? color : colors.text.disabled }}>{n}</Typography>
      <MonoLabel sx={{ fontSize: '10px' }}>{label}</MonoLabel>
    </Box>
  );
}

function BlockRow({ b }: { b: LiveBlock }) {
  const to = linkFor(b.enlace);
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: '110px minmax(0,1fr) 90px', gap: 3, alignItems: 'baseline',
               borderLeft: `2px solid ${colors.error.main}`, pl: 2 }}>
      <MonoLabel sx={{ fontSize: '10px' }}>{TIPO_LABEL[b.origen] ?? b.origen}</MonoLabel>
      <Box sx={{ minWidth: 0 }}>
        {to ? (
          <Link component={RouterLink} to={to} underline="hover" sx={{ color: colors.text.primary, fontSize: '14px' }}>
            {b.titulo}
          </Link>
        ) : (
          <Typography variant="body2">{b.titulo}</Typography>
        )}
        {b.motivo && <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>{b.motivo}</Typography>}
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'right' }}>{ago(b.desde)}</Typography>
    </Box>
  );
}

function ActivityRow({ a }: { a: LiveActivity }) {
  const to = linkFor(a.enlace);
  const color = a.fase === 'hecho' ? colors.success.main : a.fase === 'en_ejecucion' ? colors.info.main : colors.warning.main;
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: '12px 96px minmax(0,1fr) 90px', gap: 3, alignItems: 'center' }}>
      <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: color }} title={FASE_LABEL[a.fase]} />
      <MonoLabel sx={{ fontSize: '10px' }}>{TIPO_LABEL[a.tipo] ?? a.tipo}</MonoLabel>
      <Box sx={{ minWidth: 0 }}>
        {to ? (
          <Link component={RouterLink} to={to} underline="hover" noWrap sx={{ display: 'block', color: colors.text.primary, fontSize: '13px' }}>
            {a.titulo}
          </Link>
        ) : (
          <Typography variant="body2" noWrap>{a.titulo}</Typography>
        )}
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'right' }}>{ago(a.desde)}</Typography>
    </Box>
  );
}

// ─────────────────────────── tabla de instancias ───────────────────────────

const FASE_ORDER: LiveFase[] = ['bloqueado', 'en_ejecucion', 'pendiente', 'hecho', 'descartado'];

export function LiveInstancesTable({
  live,
  process,
  selectedRef,
  onSelect,
}: {
  live: ProcessLive;
  process: ProcessDetail;
  selectedRef: string | null;
  onSelect: (i: LiveInstance) => void;
}) {
  const [filter, setFilter] = useState<'activas' | LiveFase | 'todas'>('activas');
  const stepName = useMemo(() => new Map(process.steps.map((s, i) => [s.key, `${String(i).padStart(2, '0')} · ${s.name}`])), [process.steps]);
  const rows = live.instancias
    .filter((i) =>
      filter === 'todas' ? true : filter === 'activas' ? i.fase !== 'hecho' && i.fase !== 'descartado' : i.fase === filter,
    )
    .sort((a, b) => FASE_ORDER.indexOf(a.fase) - FASE_ORDER.indexOf(b.fase) || (b.horas_sin_cambio ?? 0) - (a.horas_sin_cambio ?? 0));
  const count = (f: LiveFase) => live.instancias.filter((i) => i.fase === f).length;
  const filters: Array<[typeof filter, string]> = [
    ['activas', `Activas · ${live.totales.instancias_activas}`],
    ['bloqueado', `Bloqueadas · ${count('bloqueado')}`],
    ['en_ejecucion', `En ejecución · ${count('en_ejecucion')}`],
    ['pendiente', `Pendientes · ${count('pendiente')}`],
    ['hecho', `Terminadas · ${count('hecho')}`],
    ['todas', `Todas · ${live.instancias.length}`],
  ];
  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="baseline" flexWrap="wrap" useFlexGap spacing={2}>
        <MonoLabel sx={{ color: colors.text.primary }}>
          Piezas del proceso {live.seguimiento.configurado ? `· ${live.seguimiento.fuente}` : '· deducidas del trabajo de los agentes'}
        </MonoLabel>
        <Stack direction="row" spacing={1.5} flexWrap="wrap" useFlexGap>
          {filters.map(([k, label]) => (
            <Box
              key={k}
              role="button"
              tabIndex={0}
              onClick={() => setFilter(k)}
              onKeyDown={(e) => e.key === 'Enter' && setFilter(k)}
              sx={{
                px: 2, py: 0.5, borderRadius: '999px', cursor: 'pointer', fontSize: '12px',
                border: `1px solid ${filter === k ? colors.text.primary : colors.border.subtle}`,
                color: filter === k ? colors.text.primary : colors.text.secondary,
              }}
            >
              {label}
            </Box>
          ))}
        </Stack>
      </Stack>
      <Box sx={{ overflowX: 'auto', mt: 2 }}>
        <Box sx={{ minWidth: 900 }}>
          <Box sx={{ ...instRow, borderBottom: `1px solid ${colors.border.strong}`, py: 2 }}>
            {['Pieza', 'Título', 'Estado', 'Paso actual', 'Fase', 'Responsable', 'Sin cambios'].map((h) => (
              <MonoLabel key={h}>{h}</MonoLabel>
            ))}
          </Box>
          {rows.length === 0 && (
            <Typography variant="body2" color="text.secondary" sx={{ py: 4 }}>Ninguna pieza con este filtro.</Typography>
          )}
          {rows.map((i) => (
            <Box
              key={i.ref}
              onClick={() => onSelect(i)}
              sx={{
                ...instRow, py: 2, cursor: 'pointer', borderBottom: `1px solid ${colors.border.subtle}`,
                bgcolor: selectedRef === i.ref ? colors.background.secondary : 'transparent',
                '&:hover': { bgcolor: colors.background.secondary },
              }}
            >
              <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '12px' }}>{i.ref}</Typography>
              <Typography variant="body2" noWrap title={i.titulo}>{i.titulo || '—'}</Typography>
              <Typography variant="body2" color="text.secondary" noWrap>{i.estado ?? '—'}</Typography>
              <Typography variant="body2" noWrap title={i.motivo ?? undefined}>{i.paso ? stepName.get(i.paso) ?? i.paso : '—'}</Typography>
              <Box><FaseTag fase={i.fase} /></Box>
              <Typography variant="body2" color="text.secondary" noWrap>{i.responsable ?? '—'}</Typography>
              <Typography
                variant="body2"
                sx={{ fontFamily: typography.fontFamilyMono, fontSize: '12px',
                      color: (i.horas_sin_cambio ?? 0) > 48 && i.fase !== 'hecho' ? colors.error.main : colors.text.secondary }}
              >
                {i.horas_sin_cambio == null ? '—' : i.horas_sin_cambio < 1 ? '< 1 h' : `${Math.round(i.horas_sin_cambio)} h`}
              </Typography>
            </Box>
          ))}
        </Box>
      </Box>
    </Box>
  );
}

const instRow = {
  display: 'grid',
  gridTemplateColumns: '120px minmax(200px,1.6fr) 150px minmax(180px,1.2fr) 120px 110px 90px',
  gap: 3,
  alignItems: 'center',
};
