/** Diálogos de alta y edición: unidad organizativa y persona (con sus digital workers). */
import { useEffect, useState } from 'react';
import { Alert, Box, IconButton, MenuItem, Stack, Tooltip } from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import { CorporateButton } from '../ui';
import { CorporateDialog } from '../ui/dialog';
import { apiService } from '../../services/api';
import { errorMessage } from '../../utils/errorMessage';
import type {
  AgentRelation,
  OrgAgentOut,
  OrgPersonOut,
  OrgPositionOut,
  OrgUnitOut,
  UnitKind,
} from '../../types/org';
import { MonoLabel, OrgField } from './orgUi';

export function slugify(value: string): string {
  return value
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40);
}

const UNIT_KINDS: Array<{ key: UnitKind; label: string }> = [
  { key: 'direccion', label: 'Dirección' },
  { key: 'area', label: 'Área' },
  { key: 'equipo', label: 'Equipo' },
];

export function unitDepthList(units: OrgUnitOut[]): Array<OrgUnitOut & { depth: number }> {
  const byParent = new Map<string | null, OrgUnitOut[]>();
  const ids = new Set(units.map((u) => u.id));
  for (const u of units) {
    const key = u.parent_id && ids.has(u.parent_id) ? u.parent_id : null;
    byParent.set(key, [...(byParent.get(key) ?? []), u]);
  }
  const out: Array<OrgUnitOut & { depth: number }> = [];
  const seen = new Set<string>();
  const walk = (parent: string | null, depth: number) => {
    for (const u of byParent.get(parent) ?? []) {
      if (seen.has(u.id)) continue;
      seen.add(u.id);
      out.push({ ...u, depth });
      walk(u.id, depth + 1);
    }
  };
  walk(null, 0);
  return out;
}

// ─────────────────────────── Unidad ───────────────────────────

export function UnitDialog({
  open,
  unit,
  units,
  onClose,
  onSaved,
}: {
  open: boolean;
  unit: OrgUnitOut | null;
  units: OrgUnitOut[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [slugTouched, setSlugTouched] = useState(false);
  const [kind, setKind] = useState<UnitKind>('area');
  const [parentId, setParentId] = useState<string>('');
  const [description, setDescription] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setName(unit?.name ?? '');
    setSlug(unit?.slug ?? '');
    setSlugTouched(Boolean(unit));
    setKind(unit?.kind ?? 'area');
    setParentId(unit?.parent_id ?? '');
    setDescription(unit?.description ?? '');
    setError('');
  }, [open, unit]);

  const save = async () => {
    setSaving(true);
    setError('');
    try {
      if (unit) {
        await apiService.updateOrgUnit(unit.id, {
          name: name.trim(),
          kind,
          parent_id: parentId || null,
          description: description.trim() || null,
        });
      } else {
        await apiService.createOrgUnit({
          slug: slug || slugify(name),
          name: name.trim(),
          kind,
          parent_id: parentId || null,
          description: description.trim() || null,
        });
      }
      onSaved();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo guardar la unidad.'));
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!unit) return;
    setSaving(true);
    try {
      await apiService.deleteOrgUnit(unit.id);
      onSaved();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo borrar la unidad.'));
    } finally {
      setSaving(false);
    }
  };

  const parentOptions = unitDepthList(units).filter((u) => u.id !== unit?.id);

  return (
    <CorporateDialog
      open={open}
      onClose={onClose}
      maxWidth="sm"
      title={unit ? `Unidad · ${unit.name}` : 'Nueva unidad'}
      actions={
        <>
          {unit && (
            <CorporateButton colorVariant="destructiveFilled" size="small" onClick={remove} disabled={saving} sx={{ mr: 'auto' }}>
              Borrar
            </CorporateButton>
          )}
          <CorporateButton colorVariant="cancel" size="small" onClick={onClose} disabled={saving}>
            Cancelar
          </CorporateButton>
          <CorporateButton colorVariant="primary" size="small" onClick={save} loading={saving} disabled={!name.trim()}>
            Guardar
          </CorporateButton>
        </>
      }
    >
      {error && <Alert severity="error">{error}</Alert>}
      <Stack spacing={3}>
        <OrgField
          label="Nombre"
          size="small"
          value={name}
          autoFocus
          onChange={(e) => {
            setName(e.target.value);
            if (!slugTouched) setSlug(slugify(e.target.value));
          }}
        />
        {!unit && (
          <OrgField
            label="Clave"
            size="small"
            value={slug}
            helperText="Identificador corto; no se puede cambiar después."
            onChange={(e) => {
              setSlugTouched(true);
              setSlug(slugify(e.target.value));
            }}
          />
        )}
        <Stack direction="row" spacing={2}>
          <OrgField select label="Tipo" size="small" value={kind} onChange={(e) => setKind(e.target.value as UnitKind)} sx={{ minWidth: 160 }}>
            {UNIT_KINDS.map((k) => (
              <MenuItem key={k.key} value={k.key}>{k.label}</MenuItem>
            ))}
          </OrgField>
          <OrgField select label="Depende de" size="small" value={parentId} onChange={(e) => setParentId(e.target.value)} fullWidth>
            <MenuItem value="">— Ninguna (raíz) —</MenuItem>
            {parentOptions.map((u) => (
              <MenuItem key={u.id} value={u.id}>{`${'   '.repeat(u.depth)}${u.name}`}</MenuItem>
            ))}
          </OrgField>
        </Stack>
        <OrgField
          label="Descripción"
          size="small"
          value={description}
          multiline
          minRows={2}
          onChange={(e) => setDescription(e.target.value)}
        />
      </Stack>
    </CorporateDialog>
  );
}

// ─────────────────────────── Persona ───────────────────────────

type Link = { agent_id: string; relation: AgentRelation };

export function PersonDialog({
  open,
  person,
  defaultPositionId,
  positions,
  agents,
  onClose,
  onSaved,
}: {
  open: boolean;
  person: (OrgPersonOut & { position_id?: string | null }) | null;
  defaultPositionId?: string | null;
  positions: OrgPositionOut[];
  agents: OrgAgentOut[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [location, setLocation] = useState('');
  const [positionId, setPositionId] = useState('');
  const [links, setLinks] = useState<Link[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setFullName(person?.full_name ?? '');
    setEmail(person?.email ?? '');
    setLocation(person?.location ?? '');
    setPositionId(person?.position_id ?? defaultPositionId ?? '');
    setLinks(person?.agents.map((a) => ({ agent_id: a.id, relation: a.relation })) ?? []);
    setError('');
  }, [open, person, defaultPositionId]);

  const save = async () => {
    setSaving(true);
    setError('');
    const payload = {
      full_name: fullName.trim(),
      email: email.trim() || null,
      location: location.trim() || null,
      position_id: positionId || null,
      agents: links.filter((l) => l.agent_id),
    };
    try {
      if (person) await apiService.updateOrgPerson(person.id, payload);
      else await apiService.createOrgPerson(payload);
      onSaved();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo guardar la persona.'));
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!person) return;
    setSaving(true);
    try {
      await apiService.deleteOrgPerson(person.id);
      onSaved();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo borrar la persona.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <CorporateDialog
      open={open}
      onClose={onClose}
      maxWidth="sm"
      title={person ? person.full_name : 'Nueva persona'}
      actions={
        <>
          {person && (
            <CorporateButton colorVariant="destructiveFilled" size="small" onClick={remove} disabled={saving} sx={{ mr: 'auto' }}>
              Quitar del organigrama
            </CorporateButton>
          )}
          <CorporateButton colorVariant="cancel" size="small" onClick={onClose} disabled={saving}>
            Cancelar
          </CorporateButton>
          <CorporateButton colorVariant="primary" size="small" onClick={save} loading={saving} disabled={!fullName.trim()}>
            Guardar
          </CorporateButton>
        </>
      }
    >
      {error && <Alert severity="error">{error}</Alert>}
      <Stack spacing={3}>
        <OrgField label="Nombre y apellidos" size="small" value={fullName} autoFocus onChange={(e) => setFullName(e.target.value)} />
        <Stack direction="row" spacing={2}>
          <OrgField label="Correo" size="small" value={email} onChange={(e) => setEmail(e.target.value)} fullWidth />
          <OrgField label="Sede" size="small" value={location} onChange={(e) => setLocation(e.target.value)} sx={{ width: 180 }} />
        </Stack>
        <OrgField select label="Puesto" size="small" value={positionId} onChange={(e) => setPositionId(e.target.value)}>
          <MenuItem value="">— Sin puesto —</MenuItem>
          {positions.map((p) => (
            <MenuItem key={p.id} value={p.id}>{`${p.code} · ${p.title}`}</MenuItem>
          ))}
        </OrgField>

        <Box>
          <MonoLabel>Digital workers</MonoLabel>
          <Stack spacing={1.5} sx={{ mt: 1.5 }}>
            {links.map((l, i) => (
              <Stack key={i} direction="row" spacing={1.5} alignItems="center">
                <OrgField
                  select
                  size="small"
                  label="Agente"
                  value={l.agent_id}
                  onChange={(e) => setLinks(links.map((x, j) => (j === i ? { ...x, agent_id: e.target.value } : x)))}
                  fullWidth
                >
                  {agents.map((a) => (
                    <MenuItem key={a.id} value={a.id}>{a.name}</MenuItem>
                  ))}
                </OrgField>
                <OrgField
                  select
                  size="small"
                  label="Relación"
                  value={l.relation}
                  onChange={(e) =>
                    setLinks(links.map((x, j) => (j === i ? { ...x, relation: e.target.value as AgentRelation } : x)))
                  }
                  sx={{ width: 170, flexShrink: 0 }}
                >
                  <MenuItem value="responsable">Responsable</MenuItem>
                  <MenuItem value="usa">Lo usa</MenuItem>
                </OrgField>
                <Tooltip title="Quitar">
                  <IconButton size="small" onClick={() => setLinks(links.filter((_, j) => j !== i))} aria-label="Quitar">
                    <CloseIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              </Stack>
            ))}
            <Box>
              <CorporateButton
                size="small"
                variant="outlined"
                disabled={!agents.length}
                onClick={() => setLinks([...links, { agent_id: agents[0]?.id ?? '', relation: 'responsable' }])}
              >
                Asociar digital worker
              </CorporateButton>
            </Box>
          </Stack>
        </Box>
      </Stack>
    </CorporateDialog>
  );
}
