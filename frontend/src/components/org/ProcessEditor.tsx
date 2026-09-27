/**
 * Editor de proceso: datos generales, carriles (personas, digital workers, sistemas,
 * externos) y pasos en lista ordenada. El diagrama se regenera al guardar.
 */
import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Collapse,
  Drawer,
  IconButton,
  MenuItem,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward';
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { CorporateButton } from '../ui';
import { apiService } from '../../services/api';
import { errorMessage } from '../../utils/errorMessage';
import { colors } from '../../theme/designTokens';
import type {
  Dara,
  LaneKind,
  OrgAgentOut,
  OrgPositionOut,
  OrgUnitOut,
  ProcessDetail,
  ProcessPayload,
  ProcessStatus,
  ProcessStep,
  StepKind,
} from '../../types/org';
import { DARA_LABELS, DARA_ORDER, MonoLabel, OrgField } from './orgUi';
import { LevelSelect } from './PositionDrawer';
import { slugify, unitDepthList } from './OrgDialogs';

const STEP_KINDS: Array<{ key: StepKind; label: string }> = [
  { key: 'inicio', label: 'Inicio' },
  { key: 'tarea', label: 'Tarea' },
  { key: 'accion', label: 'Acción de sistema' },
  { key: 'decision', label: 'Decisión' },
  { key: 'espera', label: 'Espera' },
  { key: 'aprobacion', label: 'Aprobación' },
  { key: 'fin', label: 'Fin' },
];

const LANE_KINDS: Array<{ key: LaneKind; label: string }> = [
  { key: 'humano', label: 'Persona / equipo' },
  { key: 'agente', label: 'Digital worker' },
  { key: 'sistema', label: 'Herramienta / sistema' },
  { key: 'externo', label: 'Externo' },
];

const STATUSES: Array<{ key: ProcessStatus; label: string }> = [
  { key: 'activo', label: 'Activo' },
  { key: 'borrador', label: 'Borrador' },
  { key: 'en_rediseno', label: 'En rediseño' },
];

const EMPTY: ProcessPayload = {
  code: '',
  name: '',
  unit_id: null,
  owner_position_id: null,
  trigger: '',
  description: '',
  frequency: '',
  volume_month: null,
  status: 'borrador',
  lanes: [],
  steps: [
    { key: 'inicio', name: 'Inicio', kind: 'inicio', lane_key: null, dara: null, current_level: 0, target_level: 0, agent_id: null, tools: [], next: [] },
    { key: 'fin', name: 'Fin', kind: 'fin', lane_key: null, dara: null, current_level: 0, target_level: 0, agent_id: null, tools: [], next: [] },
  ],
};

function toPayload(p: ProcessDetail): ProcessPayload {
  return {
    code: p.code,
    name: p.name,
    unit_id: p.unit_id,
    owner_position_id: p.owner_position_id,
    trigger: p.trigger ?? '',
    description: p.description ?? '',
    frequency: p.frequency ?? '',
    volume_month: p.volume_month ?? null,
    status: p.status,
    lanes: p.lanes.map((l) => ({ key: l.key, name: l.name, kind: l.kind, position_id: l.position_id ?? null, agent_id: l.agent_id ?? null })),
    steps: p.steps.map((s) => ({
      key: s.key,
      name: s.name,
      kind: s.kind,
      lane_key: s.lane_key,
      description: s.description ?? '',
      dara: s.dara,
      current_level: s.current_level,
      target_level: s.target_level,
      agent_id: s.agent_id,
      tools: s.tools,
      sla: s.sla ?? '',
      duration_min: s.duration_min ?? null,
      next: s.next.map((n) => ({ to: n.to, label: n.label ?? '' })),
    })),
  };
}

function uniqueKey(base: string, taken: Set<string>): string {
  const root = slugify(base).replace(/-/g, '_').slice(0, 32) || 'paso';
  let key = root;
  let i = 2;
  while (taken.has(key)) key = `${root}_${i++}`;
  return key;
}

type Props = {
  open: boolean;
  process: ProcessDetail | null;
  positions: OrgPositionOut[];
  units: OrgUnitOut[];
  agents: OrgAgentOut[];
  onClose: () => void;
  onSaved: (p: ProcessDetail) => void;
};

export function ProcessEditor({ open, process, positions, units, agents, onClose, onSaved }: Props) {
  const [form, setForm] = useState<ProcessPayload>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState<number | null>(null);

  useEffect(() => {
    if (!open) return;
    setForm(process ? toPayload(process) : { ...EMPTY, steps: EMPTY.steps.map((s) => ({ ...s })) });
    setError('');
    setExpanded(null);
  }, [open, process]);

  const stepKeys = useMemo(() => form.steps.map((s) => s.key), [form.steps]);

  const setStep = (i: number, patch: Partial<ProcessStep>) =>
    setForm((f) => ({ ...f, steps: f.steps.map((s, j) => (j === i ? { ...s, ...patch } : s)) }));

  const moveStep = (i: number, dir: -1 | 1) =>
    setForm((f) => {
      const arr = [...f.steps];
      const j = i + dir;
      if (j < 0 || j >= arr.length) return f;
      [arr[i], arr[j]] = [arr[j], arr[i]];
      return { ...f, steps: arr };
    });

  const addStep = () =>
    setForm((f) => {
      const key = uniqueKey('paso', new Set(f.steps.map((s) => s.key)));
      const finIdx = f.steps.findIndex((s) => s.kind === 'fin');
      const step: ProcessStep = {
        key,
        name: '',
        kind: 'tarea',
        lane_key: f.lanes[0]?.key ?? null,
        dara: null,
        current_level: 0,
        target_level: 0,
        agent_id: null,
        tools: [],
        next: [],
      };
      const steps = [...f.steps];
      const at = finIdx >= 0 ? finIdx : steps.length;
      steps.splice(at, 0, step);
      setExpanded(at);
      return { ...f, steps };
    });

  const removeStep = (i: number) =>
    setForm((f) => {
      const removed = f.steps[i].key;
      return {
        ...f,
        steps: f.steps
          .filter((_, j) => j !== i)
          .map((s) => ({ ...s, next: s.next.filter((n) => n.to !== removed) })),
      };
    });

  const renameStepKey = (i: number, newKey: string) =>
    setForm((f) => {
      const old = f.steps[i].key;
      return {
        ...f,
        steps: f.steps.map((s, j) => ({
          ...s,
          key: j === i ? newKey : s.key,
          next: s.next.map((n) => (n.to === old ? { ...n, to: newKey } : n)),
        })),
      };
    });

  const addLane = () =>
    setForm((f) => ({
      ...f,
      lanes: [...f.lanes, { key: uniqueKey('carril', new Set(f.lanes.map((l) => l.key))), name: '', kind: 'humano', position_id: null, agent_id: null }],
    }));

  const save = async () => {
    setSaving(true);
    setError('');
    const payload: ProcessPayload = {
      ...form,
      code: form.code.trim(),
      name: form.name.trim(),
      trigger: form.trigger?.trim() || null,
      description: form.description?.trim() || null,
      frequency: form.frequency?.trim() || null,
      lanes: form.lanes.map((l) => ({
        ...l,
        name: l.name.trim() || l.key,
        position_id: l.kind === 'humano' ? l.position_id || null : null,
        agent_id: l.kind === 'agente' ? l.agent_id || null : null,
      })),
      steps: form.steps.map((s) => ({
        ...s,
        name: s.name.trim() || s.key,
        description: s.description?.trim() || null,
        sla: s.sla?.trim() || null,
        dara: s.kind === 'inicio' || s.kind === 'fin' ? null : s.dara,
        next: s.next.filter((n) => n.to).map((n) => ({ to: n.to, label: n.label?.trim() || null })),
      })),
    };
    try {
      const out = process ? await apiService.updateProcess(process.id, payload) : await apiService.createProcess(payload);
      onSaved(out);
    } catch (e) {
      setError(errorMessage(e, 'No se pudo guardar el proceso.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={onClose}
      PaperProps={{ sx: { width: { xs: '100vw', md: 980 }, maxWidth: '100%', display: 'flex', flexDirection: 'column' } }}
    >
      <Box sx={{ px: 6, py: 5, borderBottom: `1px solid ${colors.border.subtle}`, display: 'flex', gap: 2 }}>
        <Box sx={{ flex: 1 }}>
          <MonoLabel>{process ? `Editar ${process.code}` : 'Nuevo proceso'}</MonoLabel>
          <Typography sx={{ fontSize: '22px', mt: 1 }}>{form.name || 'Proceso sin nombre'}</Typography>
        </Box>
        <IconButton onClick={onClose} size="small" aria-label="Cerrar">
          <CloseIcon />
        </IconButton>
      </Box>
      <Box sx={{ px: 6, py: 3, display: 'flex', gap: 2, borderBottom: `1px solid ${colors.border.subtle}` }}>
        <CorporateButton size="small" colorVariant="primary" loading={saving} onClick={save} disabled={!form.code.trim() || !form.name.trim()}>
          Guardar
        </CorporateButton>
        <CorporateButton size="small" colorVariant="cancel" onClick={onClose} disabled={saving}>
          Cancelar
        </CorporateButton>
      </Box>

      <Box sx={{ px: 6, py: 5, overflow: 'auto', flex: 1 }}>
        {error && (
          <Alert severity="error" sx={{ mb: 4 }} onClose={() => setError('')}>
            {error}
          </Alert>
        )}
        <Stack spacing={8}>
          {/* General */}
          <Stack spacing={4}>
            <Stack direction="row" spacing={2}>
              <OrgField label="Código" size="small" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} sx={{ width: 120 }} />
              <OrgField label="Nombre" size="small" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} fullWidth />
              <OrgField select label="Estado" size="small" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as ProcessStatus })} sx={{ width: 160 }}>
                {STATUSES.map((s) => (
                  <MenuItem key={s.key} value={s.key}>{s.label}</MenuItem>
                ))}
              </OrgField>
            </Stack>
            <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
              <OrgField select label="Unidad" size="small" value={form.unit_id ?? ''} onChange={(e) => setForm({ ...form, unit_id: e.target.value || null })} sx={{ flex: 1, minWidth: 0 }}>
                <MenuItem value="">— Sin unidad —</MenuItem>
                {unitDepthList(units).map((u) => (
                  <MenuItem key={u.id} value={u.id}>{`${'   '.repeat(u.depth)}${u.name}`}</MenuItem>
                ))}
              </OrgField>
              <OrgField
                select
                label="Dueño del proceso"
                size="small"
                value={form.owner_position_id ?? ''}
                onChange={(e) => setForm({ ...form, owner_position_id: e.target.value || null })}
                sx={{ flex: 1.4, minWidth: 0 }}
              >
                <MenuItem value="">— Sin dueño —</MenuItem>
                {positions.map((p) => (
                  <MenuItem key={p.id} value={p.id}>{`${p.code} · ${p.title}`}</MenuItem>
                ))}
              </OrgField>
              <OrgField label="Frecuencia" size="small" value={form.frequency ?? ''} onChange={(e) => setForm({ ...form, frequency: e.target.value })} sx={{ width: 140, flexShrink: 0 }} />
              <OrgField
                label="Casos / mes"
                size="small"
                type="number"
                value={form.volume_month ?? ''}
                onChange={(e) => setForm({ ...form, volume_month: e.target.value === '' ? null : Math.max(0, Number(e.target.value)) })}
                sx={{ width: 110, flexShrink: 0 }}
              />
            </Stack>
            <OrgField label="Disparador" size="small" value={form.trigger ?? ''} onChange={(e) => setForm({ ...form, trigger: e.target.value })} helperText="Qué pone en marcha el proceso y por qué canal entra." />
            <OrgField label="Descripción" size="small" value={form.description ?? ''} onChange={(e) => setForm({ ...form, description: e.target.value })} multiline minRows={2} />
          </Stack>

          {/* Carriles */}
          <Box>
            <MonoLabel sx={{ color: colors.text.primary }}>Carriles · quién interviene</MonoLabel>
            <Stack spacing={4} sx={{ mt: 4 }}>
              {form.lanes.map((l, i) => (
                <Stack key={i} direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ md: 'center' }}>
                  <OrgField
                    label="Nombre"
                    size="small"
                    value={l.name}
                    onChange={(e) => setForm({ ...form, lanes: form.lanes.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) })}
                    sx={{ flex: 1 }}
                  />
                  <OrgField
                    select
                    label="Tipo"
                    size="small"
                    value={l.kind}
                    onChange={(e) => setForm({ ...form, lanes: form.lanes.map((x, j) => (j === i ? { ...x, kind: e.target.value as LaneKind } : x)) })}
                    sx={{ width: 200 }}
                  >
                    {LANE_KINDS.map((k) => (
                      <MenuItem key={k.key} value={k.key}>{k.label}</MenuItem>
                    ))}
                  </OrgField>
                  {l.kind === 'humano' && (
                    <OrgField
                      select
                      label="Puesto"
                      size="small"
                      value={l.position_id ?? ''}
                      onChange={(e) => setForm({ ...form, lanes: form.lanes.map((x, j) => (j === i ? { ...x, position_id: e.target.value || null } : x)) })}
                      sx={{ width: 240 }}
                    >
                      <MenuItem value="">— Equipo / sin puesto —</MenuItem>
                      {positions.map((p) => (
                        <MenuItem key={p.id} value={p.id}>{`${p.code} · ${p.title}`}</MenuItem>
                      ))}
                    </OrgField>
                  )}
                  {l.kind === 'agente' && (
                    <OrgField
                      select
                      label="Digital worker"
                      size="small"
                      value={l.agent_id ?? ''}
                      onChange={(e) => setForm({ ...form, lanes: form.lanes.map((x, j) => (j === i ? { ...x, agent_id: e.target.value || null } : x)) })}
                      sx={{ width: 240 }}
                    >
                      <MenuItem value="">— Por construir —</MenuItem>
                      {agents.map((a) => (
                        <MenuItem key={a.id} value={a.id}>{a.name}</MenuItem>
                      ))}
                    </OrgField>
                  )}
                  {(l.kind === 'sistema' || l.kind === 'externo') && <Box sx={{ width: 240, display: { xs: 'none', md: 'block' } }} />}
                  <Tooltip title="Quitar carril">
                    <span>
                      <IconButton
                        size="small"
                        aria-label="Quitar carril"
                        onClick={() =>
                          setForm({
                            ...form,
                            lanes: form.lanes.filter((_, j) => j !== i),
                            steps: form.steps.map((s) => (s.lane_key === l.key ? { ...s, lane_key: null } : s)),
                          })
                        }
                      >
                        <CloseIcon fontSize="small" />
                      </IconButton>
                    </span>
                  </Tooltip>
                </Stack>
              ))}
              <Box>
                <CorporateButton size="small" variant="outlined" onClick={addLane}>
                  Añadir carril
                </CorporateButton>
              </Box>
            </Stack>
          </Box>

          {/* Pasos */}
          <Box>
            <Stack direction="row" justifyContent="space-between" alignItems="baseline">
              <MonoLabel sx={{ color: colors.text.primary }}>Pasos · en orden</MonoLabel>
              <MonoLabel sx={{ fontSize: '10px', textTransform: 'none', letterSpacing: 0 }}>
                Sin salidas explícitas, un paso continúa en el siguiente.
              </MonoLabel>
            </Stack>
            <Stack spacing={1.5} sx={{ mt: 3 }}>
              {form.steps.map((s, i) => {
                const open = expanded === i;
                const flow = s.kind === 'inicio' || s.kind === 'fin';
                return (
                  <Box key={i} sx={{ border: `1px solid ${open ? colors.border.strong : colors.border.subtle}`, borderRadius: '8px' }}>
                    <Stack direction="row" spacing={2} alignItems="center" sx={{ px: 3, py: 2 }}>
                      <MonoLabel sx={{ width: 24 }}>{String(i + 1).padStart(2, '0')}</MonoLabel>
                      <OrgField
                        select
                        size="small"
                        value={s.kind}
                        onChange={(e) => setStep(i, { kind: e.target.value as StepKind })}
                        sx={{ width: 170 }}
                        aria-label="Tipo de paso"
                      >
                        {STEP_KINDS.map((k) => (
                          <MenuItem key={k.key} value={k.key}>{k.label}</MenuItem>
                        ))}
                      </OrgField>
                      <OrgField
                        size="small"
                        placeholder="Nombre del paso"
                        value={s.name}
                        onChange={(e) => setStep(i, { name: e.target.value })}
                        sx={{ flex: 1 }}
                      />
                      <OrgField
                        select
                        size="small"
                        value={s.lane_key ?? ''}
                        onChange={(e) => setStep(i, { lane_key: e.target.value || null })}
                        sx={{ width: 200 }}
                        aria-label="Carril"
                        SelectProps={{ displayEmpty: true }}
                      >
                        <MenuItem value="">
                          <em>Sin carril</em>
                        </MenuItem>
                        {form.lanes.map((l) => (
                          <MenuItem key={l.key} value={l.key}>{l.name || l.key}</MenuItem>
                        ))}
                      </OrgField>
                      <IconButton size="small" onClick={() => moveStep(i, -1)} disabled={i === 0} aria-label="Subir">
                        <ArrowUpwardIcon fontSize="small" />
                      </IconButton>
                      <IconButton size="small" onClick={() => moveStep(i, 1)} disabled={i === form.steps.length - 1} aria-label="Bajar">
                        <ArrowDownwardIcon fontSize="small" />
                      </IconButton>
                      <IconButton
                        size="small"
                        onClick={() => setExpanded(open ? null : i)}
                        aria-label="Detalle"
                        sx={{ transform: open ? 'rotate(180deg)' : 'none', transition: 'transform 120ms' }}
                      >
                        <ExpandMoreIcon fontSize="small" />
                      </IconButton>
                      <IconButton size="small" onClick={() => removeStep(i)} aria-label="Quitar paso">
                        <CloseIcon fontSize="small" />
                      </IconButton>
                    </Stack>
                    <Collapse in={open} unmountOnExit>
                      <Stack spacing={4} sx={{ px: 3, pb: 4, pt: 3 }}>
                        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
                          <OrgField
                            label="Clave"
                            size="small"
                            value={s.key}
                            onChange={(e) => renameStepKey(i, e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 40))}
                            sx={{ width: 160 }}
                            helperText="Para enlazar pasos"
                          />
                          {!flow && (
                            <>
                              <OrgField
                                select
                                size="small"
                                label="DARA"
                                value={s.dara ?? ''}
                                onChange={(e) => setStep(i, { dara: (e.target.value || null) as Dara | null })}
                                sx={{ minWidth: 140 }}
                              >
                                <MenuItem value="">Sin clasificar</MenuItem>
                                {DARA_ORDER.map((d) => (
                                  <MenuItem key={d} value={d}>{DARA_LABELS[d]}</MenuItem>
                                ))}
                              </OrgField>
                              <LevelSelect label="Hoy" value={s.current_level} onChange={(v) => setStep(i, { current_level: v })} />
                              <LevelSelect label="Objetivo" value={s.target_level} onChange={(v) => setStep(i, { target_level: v })} />
                              <OrgField
                                select
                                size="small"
                                label="Digital worker"
                                value={s.agent_id ?? ''}
                                onChange={(e) => setStep(i, { agent_id: e.target.value || null })}
                                sx={{ minWidth: 200, flex: 1 }}
                                helperText="Vacío: el del carril, si es de agente"
                              >
                                <MenuItem value="">— Ninguno —</MenuItem>
                                {agents.map((a) => (
                                  <MenuItem key={a.id} value={a.id}>{a.name}</MenuItem>
                                ))}
                              </OrgField>
                            </>
                          )}
                        </Stack>
                        {!flow && (
                          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
                            <OrgField label="SLA / plazo" size="small" value={s.sla ?? ''} onChange={(e) => setStep(i, { sla: e.target.value })} sx={{ width: 180 }} />
                            <OrgField
                              label="Minutos por caso"
                              size="small"
                              type="number"
                              value={s.duration_min ?? ''}
                              onChange={(e) => setStep(i, { duration_min: e.target.value === '' ? null : Math.max(0, Number(e.target.value)) })}
                              sx={{ width: 160 }}
                            />
                            <OrgField
                              label="Herramientas"
                              size="small"
                              value={s.tools.join(', ')}
                              onChange={(e) => setStep(i, { tools: e.target.value.split(',').map((t) => t.trimStart()) })}
                              helperText="Separadas por comas"
                              fullWidth
                            />
                          </Stack>
                        )}
                        <OrgField label="Descripción" size="small" value={s.description ?? ''} onChange={(e) => setStep(i, { description: e.target.value })} multiline minRows={2} />
                        {s.kind !== 'fin' && (
                          <Box>
                            <MonoLabel>Salidas {s.next.length ? '' : '· continúa en el siguiente paso'}</MonoLabel>
                            <Stack spacing={1.5} sx={{ mt: 1.5 }}>
                              {s.next.map((n, k) => (
                                <Stack key={k} direction="row" spacing={2} alignItems="center">
                                  <OrgField
                                    select
                                    size="small"
                                    label="Va a"
                                    value={n.to}
                                    onChange={(e) => setStep(i, { next: s.next.map((x, j) => (j === k ? { ...x, to: e.target.value } : x)) })}
                                    sx={{ flex: 1 }}
                                  >
                                    {stepKeys
                                      .filter((key) => key !== s.key)
                                      .map((key) => (
                                        <MenuItem key={key} value={key}>
                                          {form.steps.find((x) => x.key === key)?.name || key}
                                        </MenuItem>
                                      ))}
                                  </OrgField>
                                  <OrgField
                                    size="small"
                                    label="Etiqueta"
                                    value={n.label ?? ''}
                                    onChange={(e) => setStep(i, { next: s.next.map((x, j) => (j === k ? { ...x, label: e.target.value } : x)) })}
                                    sx={{ width: 160 }}
                                  />
                                  <IconButton size="small" aria-label="Quitar salida" onClick={() => setStep(i, { next: s.next.filter((_, j) => j !== k) })}>
                                    <CloseIcon fontSize="small" />
                                  </IconButton>
                                </Stack>
                              ))}
                              <Box>
                                <CorporateButton
                                  size="small"
                                  variant="text"
                                  onClick={() => setStep(i, { next: [...s.next, { to: stepKeys.find((k) => k !== s.key) ?? '', label: '' }] })}
                                >
                                  Añadir salida
                                </CorporateButton>
                              </Box>
                            </Stack>
                          </Box>
                        )}
                      </Stack>
                    </Collapse>
                  </Box>
                );
              })}
              <Box>
                <CorporateButton size="small" variant="outlined" onClick={addStep}>
                  Añadir paso
                </CorporateButton>
              </Box>
            </Stack>
          </Box>
        </Stack>
      </Box>
    </Drawer>
  );
}
