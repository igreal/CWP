/**
 * Ficha de puesto: job description, personas, digital workers y responsabilidades
 * con decisión DARA y autonomía actual → objetivo. Lectura y edición.
 */
import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Drawer,
  IconButton,
  MenuItem,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward';
import { CorporateButton } from '../ui';
import { CorporateConfirmDialog } from '../ui/dialog';
import { apiService } from '../../services/api';
import { errorMessage } from '../../utils/errorMessage';
import { colors } from '../../theme/designTokens';
import type {
  Dara,
  OrgAgentOut,
  OrgPersonOut,
  OrgPositionOut,
  OrgUnitOut,
  PositionPayload,
  Responsibility,
} from '../../types/org';
import {
  AgentDot,
  DARA_LABELS,
  DARA_ORDER,
  DaraTag,
  LEVEL_HINTS,
  LEVEL_LABELS,
  LevelMeter,
  MonoLabel,
  OrgField,
  SegmentBar,
  Tag,
} from './orgUi';
import { unitDepthList } from './OrgDialogs';

type Props = {
  open: boolean;
  position: OrgPositionOut | null;
  /** Crear un puesto nuevo (position = null). */
  creating: boolean;
  positions: OrgPositionOut[];
  units: OrgUnitOut[];
  agents: OrgAgentOut[];
  canEdit: boolean;
  onClose: () => void;
  onSaved: (id?: string) => void;
  onEditPerson: (person: OrgPersonOut | null, positionId: string) => void;
  onSelectPosition: (id: string) => void;
};

const EMPTY: PositionPayload = {
  code: '',
  title: '',
  unit_id: null,
  reports_to_id: null,
  mission: '',
  description: '',
  responsibilities: [],
  competencies: [],
  kpis: [],
  systems: [],
};

function toPayload(p: OrgPositionOut): PositionPayload {
  return {
    code: p.code,
    title: p.title,
    unit_id: p.unit_id,
    reports_to_id: p.reports_to_id,
    mission: p.mission ?? '',
    description: p.description ?? '',
    responsibilities: p.responsibilities.map((r) => ({
      id: r.id,
      text: r.text,
      dara: r.dara,
      current_level: r.current_level,
      target_level: r.target_level,
      agent_id: r.agent_id ?? null,
      dedicacion_pct: r.dedicacion_pct ?? null,
    })),
    competencies: p.competencies,
    kpis: p.kpis,
    systems: p.systems,
  };
}

const lines = (v: string) => v.split('\n').map((s) => s.trim()).filter(Boolean);

export function PositionDrawer({
  open,
  position,
  creating,
  positions,
  units,
  agents,
  canEdit,
  onClose,
  onSaved,
  onEditPerson,
  onSelectPosition,
}: Props) {
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<PositionPayload>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (!open) return;
    setError('');
    if (creating) {
      setForm(EMPTY);
      setEditing(true);
    } else if (position) {
      setForm(toPayload(position));
      setEditing(false);
    }
  }, [open, creating, position]);

  const boss = position?.reports_to_id ? positions.find((p) => p.id === position.reports_to_id) : null;
  const reports = position ? positions.filter((p) => p.reports_to_id === position.id) : [];
  const unit = position?.unit_id ? units.find((u) => u.id === position.unit_id) : null;
  const agentsById = useMemo(() => new Map(agents.map((a) => [a.id, a])), [agents]);

  const save = async () => {
    setSaving(true);
    setError('');
    const payload: PositionPayload = {
      ...form,
      code: form.code.trim(),
      title: form.title.trim(),
      responsibilities: form.responsibilities.filter((r) => r.text.trim()),
    };
    try {
      if (creating) {
        const { id } = await apiService.createOrgPosition(payload);
        onSaved(id);
      } else if (position) {
        await apiService.updateOrgPosition(position.id, payload);
        setEditing(false);
        onSaved(position.id);
      }
    } catch (e) {
      setError(errorMessage(e, 'No se pudo guardar el puesto.'));
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!position) return;
    setSaving(true);
    try {
      await apiService.deleteOrgPosition(position.id);
      setConfirmDelete(false);
      onSaved();
      onClose();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo borrar el puesto.'));
    } finally {
      setSaving(false);
    }
  };

  const setResp = (i: number, patch: Partial<Responsibility>) =>
    setForm((f) => ({
      ...f,
      responsibilities: f.responsibilities.map((r, j) => (j === i ? { ...r, ...patch } : r)),
    }));

  const bossOptions = positions.filter((p) => p.id !== position?.id);

  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={onClose}
      PaperProps={{ sx: { width: { xs: '100vw', sm: 720, md: 860 }, maxWidth: '100%', display: 'flex', flexDirection: 'column' } }}
    >
      <Box sx={{ px: 6, py: 5, borderBottom: `1px solid ${colors.border.subtle}`, display: 'flex', gap: 2 }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <MonoLabel>
            {creating ? 'Nuevo puesto' : `${position?.code ?? ''}${unit ? ` · ${unit.name}` : ''}`}
          </MonoLabel>
          <Typography sx={{ fontSize: '22px', mt: 1, color: colors.text.primary }}>
            {creating ? form.title || 'Puesto sin título' : position?.title}
          </Typography>
        </Box>
        <Tooltip title="Cerrar">
          <IconButton onClick={onClose} size="small" aria-label="Cerrar">
            <CloseIcon />
          </IconButton>
        </Tooltip>
      </Box>

      {canEdit && (
        <Box sx={{ px: 6, py: 3, display: 'flex', gap: 2, borderBottom: `1px solid ${colors.border.subtle}` }}>
          {editing ? (
            <>
              <CorporateButton size="small" colorVariant="primary" loading={saving} onClick={save} disabled={!form.code.trim() || !form.title.trim()}>
                Guardar
              </CorporateButton>
              <CorporateButton
                size="small"
                colorVariant="cancel"
                disabled={saving}
                onClick={() => {
                  if (creating) onClose();
                  else {
                    setEditing(false);
                    if (position) setForm(toPayload(position));
                  }
                }}
              >
                Cancelar
              </CorporateButton>
            </>
          ) : (
            <>
              <CorporateButton size="small" variant="outlined" onClick={() => setEditing(true)}>
                Editar puesto
              </CorporateButton>
              <CorporateButton size="small" variant="outlined" onClick={() => position && onEditPerson(null, position.id)}>
                Añadir persona
              </CorporateButton>
              <Box sx={{ flex: 1 }} />
              <CorporateButton size="small" colorVariant="destructiveFilled" onClick={() => setConfirmDelete(true)}>
                Borrar
              </CorporateButton>
            </>
          )}
        </Box>
      )}

      <Box sx={{ px: 6, py: 5, overflow: 'auto', flex: 1 }}>
        {error && (
          <Alert severity="error" sx={{ mb: 4 }} onClose={() => setError('')}>
            {error}
          </Alert>
        )}

        {editing ? (
          <PositionForm
            form={form}
            setForm={setForm}
            setResp={setResp}
            bossOptions={bossOptions}
            units={units}
            agents={agents}
          />
        ) : position ? (
          <Stack spacing={6}>
            {/* Encaje */}
            <Stack direction="row" spacing={6} flexWrap="wrap" useFlexGap>
              <Box>
                <MonoLabel>Reporta a</MonoLabel>
                <Box sx={{ mt: 1 }}>
                  {boss ? (
                    <Box
                      component="button"
                      onClick={() => onSelectPosition(boss.id)}
                      sx={linkButtonSx}
                    >
                      <ArrowUpwardIcon sx={{ fontSize: 14, mr: 1 }} />
                      {boss.title}
                    </Box>
                  ) : (
                    <Typography variant="body2" color="text.secondary">—</Typography>
                  )}
                </Box>
              </Box>
              {reports.length > 0 && (
                <Box>
                  <MonoLabel>Le reportan</MonoLabel>
                  <Stack direction="row" spacing={2} sx={{ mt: 1 }} flexWrap="wrap" useFlexGap>
                    {reports.map((r) => (
                      <Box key={r.id} component="button" onClick={() => onSelectPosition(r.id)} sx={linkButtonSx}>
                        {r.title}
                      </Box>
                    ))}
                  </Stack>
                </Box>
              )}
              <Box sx={{ minWidth: 200, flex: 1 }}>
                <MonoLabel>Avance hacia el objetivo IA</MonoLabel>
                <Box sx={{ mt: 1.5 }}>
                  <SegmentBar value={position.metrics.avance_pct} />
                </Box>
                <MonoLabel sx={{ display: 'block', mt: 1, color: colors.text.primary }}>
                  {position.metrics.avance_pct == null ? '—' : `${position.metrics.avance_pct} %`} ·{' '}
                  {position.metrics.con_gap} con gap · {position.metrics.dw_por_construir} DW por construir
                </MonoLabel>
              </Box>
            </Stack>

            {/* Job description */}
            <Section title="Misión">
              <Typography variant="body2" sx={{ color: colors.text.primary }}>
                {position.mission || <Muted>Sin misión definida.</Muted>}
              </Typography>
            </Section>
            {position.description ? (
              <Section title="Descripción del puesto">
                <Typography variant="body2" sx={{ color: colors.text.secondary, whiteSpace: 'pre-wrap' }}>
                  {position.description}
                </Typography>
              </Section>
            ) : null}

            {/* Personas */}
            <Section title={`Personas · ${position.people.length}`}>
              {position.vacante ? (
                <Tag tone="alert">Vacante</Tag>
              ) : (
                <Stack spacing={0}>
                  {position.people.map((person) => (
                    <Box
                      key={person.id}
                      sx={{
                        display: 'grid',
                        gridTemplateColumns: { xs: '1fr', sm: '220px 1fr auto' },
                        gap: 3,
                        py: 3,
                        borderTop: `1px solid ${colors.border.subtle}`,
                        alignItems: 'start',
                      }}
                    >
                      <Box>
                        <Typography variant="body2" sx={{ color: colors.text.primary }}>{person.full_name}</Typography>
                        {person.location && <MonoLabel sx={{ fontSize: '10px', display: 'block' }}>{person.location}</MonoLabel>}
                        {person.email && (
                          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', wordBreak: 'break-all' }}>
                            {person.email}
                          </Typography>
                        )}
                      </Box>
                      <Stack spacing={1}>
                        {person.agents.length ? (
                          person.agents.map((a) => (
                            <AgentDot key={a.id} name={`${a.name}${a.relation === 'usa' ? ' · lo usa' : ' · responsable'}`} relation={a.relation} dim={a.relation === 'usa'} />
                          ))
                        ) : (
                          <Muted>Sin digital workers</Muted>
                        )}
                      </Stack>
                      {canEdit && (
                        <CorporateButton size="small" variant="text" onClick={() => onEditPerson(person, position.id)}>
                          Editar
                        </CorporateButton>
                      )}
                    </Box>
                  ))}
                </Stack>
              )}
            </Section>

            {/* Responsabilidades */}
            <Section
              title={`Responsabilidades · ${position.responsibilities.length}`}
              hint="DARA y autonomía: puntos llenos = hoy · anillos = objetivo."
            >
              {position.responsibilities.length === 0 ? (
                <Muted>Sin responsabilidades descritas: no hay nada que traducir a digital workers.</Muted>
              ) : (
                <Stack>
                  {position.responsibilities.map((r) => (
                    <Box
                      key={r.id ?? r.text}
                      sx={{
                        display: 'grid',
                        gridTemplateColumns: { xs: '1fr', md: 'minmax(0,1fr) 104px 112px 200px' },
                        gap: 3,
                        py: 3,
                        borderTop: `1px solid ${colors.border.subtle}`,
                        alignItems: 'center',
                      }}
                    >
                      <Box sx={{ minWidth: 0 }}>
                        <Typography
                          variant="body2"
                          sx={{
                            color: r.dara === 'abandonar' ? colors.text.disabled : colors.text.primary,
                            textDecoration: r.dara === 'abandonar' ? 'line-through' : 'none',
                          }}
                        >
                          {r.text}
                        </Typography>
                        {r.dedicacion_pct != null && <MonoLabel sx={{ fontSize: '10px' }}>{r.dedicacion_pct} % del tiempo</MonoLabel>}
                      </Box>
                      <Box><DaraTag dara={r.dara} /></Box>
                      <Box>{r.dara !== 'abandonar' && <LevelMeter current={r.current_level} target={r.target_level} />}</Box>
                      <Box sx={{ minWidth: 0 }}>
                        {r.agent ? (
                          <AgentDot name={r.agent.name} relation="responsable" />
                        ) : r.needs_dw ? (
                          <Tag tone="alert">DW por construir</Tag>
                        ) : r.dara === 'automatizar' ? (
                          <MonoLabel>Herramienta</MonoLabel>
                        ) : null}
                      </Box>
                    </Box>
                  ))}
                </Stack>
              )}
            </Section>

            <Stack direction={{ xs: 'column', md: 'row' }} spacing={6}>
              <TagSection title="Competencias" items={position.competencies} />
              <TagSection title="Indicadores" items={position.kpis} />
              <TagSection title="Sistemas" items={position.systems} />
            </Stack>

            {/* Agentes de responsabilidades que no están asociados a ninguna persona del puesto */}
            {(() => {
              const linked = new Set(position.people.flatMap((p) => p.agents.map((a) => a.id)));
              const orphan = [
                ...new Set(position.responsibilities.map((r) => r.agent_id).filter((x): x is string => Boolean(x) && !linked.has(x as string))),
              ];
              if (!orphan.length) return null;
              return (
                <Alert severity="info" variant="outlined">
                  {orphan.map((id) => agentsById.get(id)?.name ?? id).join(', ')} cubre responsabilidades de este puesto
                  pero no está asociado a ninguna de sus personas.
                </Alert>
              );
            })()}
          </Stack>
        ) : null}
      </Box>

      <CorporateConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Borrar puesto"
        confirmLabel="Borrar"
        onConfirm={remove}
        loading={saving}
        intent="delete"
        hint="Quien le reportaba pasa a depender de su superior; las personas quedan sin puesto."
      >
        ¿Borrar «{position?.title}»?
      </CorporateConfirmDialog>
    </Drawer>
  );
}

const linkButtonSx = {
  display: 'inline-flex',
  alignItems: 'center',
  background: 'none',
  border: `1px solid ${colors.border.strong}`,
  borderRadius: '999px',
  color: colors.text.primary,
  font: 'inherit',
  fontSize: '13px',
  px: 3,
  py: 1,
  cursor: 'pointer',
  '&:hover': { borderColor: colors.text.secondary },
};

function Muted({ children }: { children: React.ReactNode }) {
  return (
    <Typography component="span" variant="body2" color="text.secondary">
      {children}
    </Typography>
  );
}

function Section({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="baseline" sx={{ mb: 2 }}>
        <MonoLabel sx={{ color: colors.text.primary }}>{title}</MonoLabel>
        {hint ? <MonoLabel sx={{ fontSize: '10px', textTransform: 'none', letterSpacing: 0 }}>{hint}</MonoLabel> : null}
      </Stack>
      {children}
    </Box>
  );
}

function TagSection({ title, items }: { title: string; items: string[] }) {
  return (
    <Box sx={{ flex: 1 }}>
      <MonoLabel sx={{ color: colors.text.primary }}>{title}</MonoLabel>
      <Stack direction="row" spacing={1} sx={{ mt: 2 }} flexWrap="wrap" useFlexGap>
        {items.length ? items.map((t) => <Tag key={t}>{t}</Tag>) : <Muted>—</Muted>}
      </Stack>
    </Box>
  );
}

// ─────────────────────────── formulario ───────────────────────────

function PositionForm({
  form,
  setForm,
  setResp,
  bossOptions,
  units,
  agents,
}: {
  form: PositionPayload;
  setForm: React.Dispatch<React.SetStateAction<PositionPayload>>;
  setResp: (i: number, patch: Partial<Responsibility>) => void;
  bossOptions: OrgPositionOut[];
  units: OrgUnitOut[];
  agents: OrgAgentOut[];
}) {
  const [listDraft, setListDraft] = useState({
    competencies: form.competencies.join('\n'),
    kpis: form.kpis.join('\n'),
    systems: form.systems.join('\n'),
  });

  const move = (i: number, dir: -1 | 1) =>
    setForm((f) => {
      const arr = [...f.responsibilities];
      const j = i + dir;
      if (j < 0 || j >= arr.length) return f;
      [arr[i], arr[j]] = [arr[j], arr[i]];
      return { ...f, responsibilities: arr };
    });

  return (
    <Stack spacing={4}>
      <Stack direction="row" spacing={2}>
        <OrgField
          label="Código"
          size="small"
          value={form.code}
          onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
          sx={{ width: 140 }}
          inputProps={{ maxLength: 40 }}
        />
        <OrgField label="Puesto" size="small" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} fullWidth />
      </Stack>
      <Stack direction="row" spacing={2}>
        <OrgField
          select
          label="Unidad"
          size="small"
          value={form.unit_id ?? ''}
          onChange={(e) => setForm({ ...form, unit_id: e.target.value || null })}
          fullWidth
        >
          <MenuItem value="">— Sin unidad —</MenuItem>
          {unitDepthList(units).map((u) => (
            <MenuItem key={u.id} value={u.id}>{`${'   '.repeat(u.depth)}${u.name}`}</MenuItem>
          ))}
        </OrgField>
        <OrgField
          select
          label="Reporta a"
          size="small"
          value={form.reports_to_id ?? ''}
          onChange={(e) => setForm({ ...form, reports_to_id: e.target.value || null })}
          fullWidth
        >
          <MenuItem value="">— Nadie (cabecera) —</MenuItem>
          {bossOptions.map((p) => (
            <MenuItem key={p.id} value={p.id}>{`${p.code} · ${p.title}`}</MenuItem>
          ))}
        </OrgField>
      </Stack>
      <OrgField
        label="Misión"
        size="small"
        value={form.mission ?? ''}
        onChange={(e) => setForm({ ...form, mission: e.target.value })}
        multiline
        minRows={2}
        helperText="El resultado que se espera del puesto, en una frase."
      />
      <OrgField
        label="Descripción del puesto"
        size="small"
        value={form.description ?? ''}
        onChange={(e) => setForm({ ...form, description: e.target.value })}
        multiline
        minRows={3}
      />

      <Box>
        <Stack direction="row" justifyContent="space-between" alignItems="baseline">
          <MonoLabel sx={{ color: colors.text.primary }}>Responsabilidades</MonoLabel>
          <MonoLabel sx={{ fontSize: '10px', textTransform: 'none', letterSpacing: 0 }}>
            {LEVEL_LABELS.map((l, i) => `${i} ${l}`).join(' · ')}
          </MonoLabel>
        </Stack>
        <Stack spacing={3} sx={{ mt: 2 }}>
          {form.responsibilities.map((r, i) => (
            <Box key={r.id ?? `new-${i}`} sx={{ border: `1px solid ${colors.border.subtle}`, borderRadius: '8px', p: 3 }}>
              <Stack direction="row" spacing={1} alignItems="flex-start">
                <OrgField
                  size="small"
                  placeholder="Qué hace el puesto (verbo + objeto)"
                  value={r.text}
                  onChange={(e) => setResp(i, { text: e.target.value })}
                  fullWidth
                />
                <Stack direction="row">
                  <IconButton size="small" onClick={() => move(i, -1)} aria-label="Subir" disabled={i === 0}>
                    <ArrowUpwardIcon fontSize="small" />
                  </IconButton>
                  <IconButton
                    size="small"
                    aria-label="Quitar"
                    onClick={() => setForm((f) => ({ ...f, responsibilities: f.responsibilities.filter((_, j) => j !== i) }))}
                  >
                    <CloseIcon fontSize="small" />
                  </IconButton>
                </Stack>
              </Stack>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mt: 2 }}>
                <OrgField
                  select
                  size="small"
                  label="DARA"
                  value={r.dara ?? ''}
                  onChange={(e) => setResp(i, { dara: (e.target.value || null) as Dara | null })}
                  sx={{ minWidth: 140 }}
                >
                  <MenuItem value="">Sin clasificar</MenuItem>
                  {DARA_ORDER.map((d) => (
                    <MenuItem key={d} value={d}>{DARA_LABELS[d]}</MenuItem>
                  ))}
                </OrgField>
                <LevelSelect label="Hoy" value={r.current_level} onChange={(v) => setResp(i, { current_level: v })} />
                <LevelSelect label="Objetivo" value={r.target_level} onChange={(v) => setResp(i, { target_level: v })} />
                <OrgField
                  select
                  size="small"
                  label="Digital worker"
                  value={r.agent_id ?? ''}
                  onChange={(e) => setResp(i, { agent_id: e.target.value || null })}
                  sx={{ minWidth: 200, flex: 1 }}
                >
                  <MenuItem value="">— Ninguno —</MenuItem>
                  {agents.map((a) => (
                    <MenuItem key={a.id} value={a.id}>{a.name}</MenuItem>
                  ))}
                </OrgField>
                <OrgField
                  size="small"
                  label="% tiempo"
                  type="number"
                  value={r.dedicacion_pct ?? ''}
                  onChange={(e) =>
                    setResp(i, { dedicacion_pct: e.target.value === '' ? null : Math.max(0, Math.min(100, Number(e.target.value))) })
                  }
                  sx={{ width: 104 }}
                />
              </Stack>
            </Box>
          ))}
          <Box>
            <CorporateButton
              size="small"
              variant="outlined"
              onClick={() =>
                setForm((f) => ({
                  ...f,
                  responsibilities: [
                    ...f.responsibilities,
                    { text: '', dara: null, current_level: 0, target_level: 0, agent_id: null, dedicacion_pct: null },
                  ],
                }))
              }
            >
              Añadir responsabilidad
            </CorporateButton>
          </Box>
        </Stack>
      </Box>

      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
        {(['competencies', 'kpis', 'systems'] as const).map((key) => (
          <OrgField
            key={key}
            label={{ competencies: 'Competencias', kpis: 'Indicadores', systems: 'Sistemas' }[key]}
            size="small"
            multiline
            minRows={3}
            value={listDraft[key]}
            helperText="Una por línea"
            onChange={(e) => {
              setListDraft({ ...listDraft, [key]: e.target.value });
              setForm((f) => ({ ...f, [key]: lines(e.target.value) }));
            }}
            fullWidth
          />
        ))}
      </Stack>
    </Stack>
  );
}

export function LevelSelect({ label, value, onChange }: { label: string; value: number; onChange: (v: number) => void }) {
  return (
    <OrgField select size="small" label={label} value={value} onChange={(e) => onChange(Number(e.target.value))} sx={{ minWidth: 130 }}>
      {LEVEL_LABELS.map((l, i) => (
        <MenuItem key={l} value={i}>
          <Tooltip title={LEVEL_HINTS[i]} placement="right">
            <span>{`${i} · ${l}`}</span>
          </Tooltip>
        </MenuItem>
      ))}
    </OrgField>
  );
}
