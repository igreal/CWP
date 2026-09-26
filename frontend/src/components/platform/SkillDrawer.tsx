import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Checkbox,
  Chip,
  CircularProgress,
  Drawer,
  FormControlLabel,
  IconButton,
  Tooltip,
  Typography,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import EditIcon from '@mui/icons-material/Edit';
import { CorporateButton, CorporateCallout, CorporateTextField, SectionTitle } from '../ui';
import { DialogSection } from '../ui/dialog';
import { dialogFormStackSx } from '../ui/dialog/dialogStyles';
import { colors, kirilTokens, typeScale } from '../../theme/designTokens';
import { StatusChip } from '../StatusChip';
import { DONE_WHEN_PRODUCT_EXTS, Skill, SkillDoneWhen, SkillPayload } from '../../types/platform';
import { formatDoneWhenLines } from './skillCatalogUtils';
import { errorMessage } from '../../utils/errorMessage';
import { linesToList, listToLines, slugifyCatalog } from '../../utils/pagePermissions';
import { wizardMultilineFieldSx } from '../../pages/admin/agentFormStyles';
import { CatalogHistoryList } from './CatalogHistoryList';
import { PlatformEntityChip } from './PlatformEntityChip';
import { SkillPromptPreview } from './SkillPromptPreview';
import { ResponsiblePicker } from './ResponsiblePicker';

type Mode = 'create' | 'view';

type SkillFormState = SkillPayload & { ownerLabel: string };

const EMPTY: SkillFormState = {
  slug: '',
  name: '',
  owner_user_id: null,
  ownerLabel: '',
  summary: '',
  description: '',
  flujo: [],
  reglas: [],
  done_when: {},
  guardrails: [],
};

type Props = {
  open: boolean;
  mode: Mode;
  skill: Skill | null;
  loading?: boolean;
  canEdit: boolean;
  areaPath?: string | null;
  onClose: () => void;
  onCreate: (payload: SkillPayload) => Promise<void>;
  onUpdate: (payload: SkillPayload) => Promise<Skill>;
  onPublish: () => Promise<void>;
  onArchive: () => Promise<void>;
  onRollback: (index: number) => Promise<void>;
  onDelete: () => void;
  actionLoading?: boolean;
  onImportClick?: () => void;
};

export function SkillDrawer({
  open,
  mode,
  skill,
  loading = false,
  canEdit,
  areaPath,
  onClose,
  onCreate,
  onUpdate,
  onPublish,
  onArchive,
  onRollback,
  onDelete,
  actionLoading = false,
  onImportClick,
}: Props) {
  const [editing, setEditing] = useState(mode === 'create');
  const [form, setForm] = useState<SkillFormState>(EMPTY);
  const [flujoText, setFlujoText] = useState('');
  const [reglasText, setReglasText] = useState('');
  const [guardrailsText, setGuardrailsText] = useState('');
  const [doneWhenKeysText, setDoneWhenKeysText] = useState('');
  const [slugTouched, setSlugTouched] = useState(false);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    const isCreate = mode === 'create';
    setEditing(isCreate);
    setSlugTouched(!isCreate);
    setError('');
    const base: SkillFormState = isCreate
      ? { ...EMPTY, area_path: areaPath || undefined }
      : {
          slug: skill?.slug,
          name: skill?.name || '',
          owner_user_id: skill?.owner_user_id ?? null,
          ownerLabel: skill?.owner || '',
          summary: skill?.summary || '',
          description: skill?.description || '',
          flujo: skill?.flujo || [],
          reglas: skill?.reglas || [],
          done_when: skill?.done_when || {},
          guardrails: skill?.guardrails || [],
          area_path: skill?.area_path || areaPath || undefined,
        };
    setForm(base);
    setFlujoText(listToLines(base.flujo));
    setReglasText(listToLines(base.reglas));
    setGuardrailsText(listToLines(base.guardrails));
    setDoneWhenKeysText((base.done_when?.context_keys || []).join('\n'));
  }, [open, mode, skill, areaPath]);

  const set = <K extends keyof SkillFormState>(key: K, value: SkillFormState[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const flujoList = useMemo(() => linesToList(flujoText), [flujoText]);
  const reglasList = useMemo(() => linesToList(reglasText), [reglasText]);
  const guardrailsList = useMemo(() => linesToList(guardrailsText), [guardrailsText]);
  const doneWhen: SkillDoneWhen = useMemo(() => {
    const product_ext = (form.done_when?.product_ext || []).filter(Boolean);
    const context_keys = linesToList(doneWhenKeysText);
    const next: SkillDoneWhen = {};
    if (product_ext.length) next.product_ext = product_ext;
    if (context_keys.length) next.context_keys = context_keys;
    return next;
  }, [form.done_when?.product_ext, doneWhenKeysText]);

  const handleNameChange = (name: string) => {
    setForm((prev) => ({
      ...prev,
      name,
      slug: mode === 'create' && !slugTouched ? slugifyCatalog(name) : prev.slug,
    }));
  };

  const handleSave = async () => {
    setError('');
    if (!form.name.trim()) {
      setError('El nombre es obligatorio.');
      return;
    }
    if (!form.owner_user_id) {
      setError('Elige un responsable del directorio de usuarios.');
      return;
    }
    const slug =
      mode === 'create'
        ? slugifyCatalog(slugTouched ? form.slug || '' : form.slug || form.name)
        : skill?.slug;
    if (mode === 'create' && !slug) {
      setError('Slug inválido.');
      return;
    }
    const payload: SkillPayload = {
      slug,
      name: form.name.trim(),
      owner_user_id: form.owner_user_id,
      summary: form.summary,
      description: form.description,
      flujo: flujoList,
      reglas: reglasList,
      done_when: doneWhen,
      guardrails: guardrailsList,
      area_path: form.area_path || areaPath || undefined,
    };
    setSaving(true);
    try {
      if (mode === 'create') {
        await onCreate(payload);
      } else {
        await onUpdate(payload);
        setEditing(false);
      }
    } catch (e) {
      setError(errorMessage(e, 'No se pudo guardar la capacidad.'));
    } finally {
      setSaving(false);
    }
  };

  const title = mode === 'create' ? 'Nueva capacidad' : skill?.name || 'Capacidad';
  const archived = skill?.status === 'archivado';
  const canDelete = Boolean(canEdit && skill && !skill.agent_slugs?.length);

  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={onClose}
      PaperProps={{
        sx: {
          width: { xs: '100vw', sm: 640, md: 760 },
          maxWidth: '100%',
          display: 'flex',
          flexDirection: 'column',
        },
      }}
    >
      <Box
        sx={{
          px: 3,
          py: 2,
          borderBottom: `1px solid ${kirilTokens.gray}`,
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 1,
          flexShrink: 0,
        }}
      >
        <Box sx={{ minWidth: 0, flex: 1, pr: 1 }}>
          <Typography
            sx={{ fontSize: typeScale.title, fontWeight: 700, color: colors.ink.main, wordBreak: 'break-word' }}
          >
            {title}
          </Typography>
          {skill && mode === 'view' && (
            <Box sx={{ display: 'flex', gap: 0.75, mt: 1, flexWrap: 'wrap' }}>
              <Chip size="small" label={skill.version} />
              <StatusChip status={skill.status} />
              {skill.owner && <Chip size="small" variant="outlined" label={skill.owner} />}
              {skill.area_path && <Chip size="small" variant="outlined" label={skill.area_path} />}
            </Box>
          )}
        </Box>
        <Tooltip title="Cerrar">
          <IconButton onClick={onClose} size="small" aria-label="Cerrar">
            <CloseIcon />
          </IconButton>
        </Tooltip>
      </Box>

      {mode === 'view' && skill && canEdit && (
        <Box
          sx={{
            px: 3,
            py: 1.5,
            display: 'flex',
            gap: 1,
            flexWrap: 'wrap',
            borderBottom: `1px solid ${colors.border.subtle}`,
            flexShrink: 0,
          }}
        >
          {!editing && !archived && (
            <CorporateButton size="small" variant="outlined" startIcon={<EditIcon />} onClick={() => setEditing(true)}>
              Editar
            </CorporateButton>
          )}
          {editing && (
            <>
              <CorporateButton size="small" colorVariant="primary" loading={saving} onClick={handleSave}>
                Guardar
              </CorporateButton>
              <CorporateButton
                size="small"
                colorVariant="cancel"
                disabled={saving}
                onClick={() => {
                  setEditing(false);
                  setError('');
                }}
              >
                Cancelar
              </CorporateButton>
            </>
          )}
          {!editing && skill.status === 'borrador' && (
            <CorporateButton size="small" colorVariant="primary" loading={actionLoading} onClick={() => void onPublish()}>
              Publicar
            </CorporateButton>
          )}
          {!editing && !archived && (
            <CorporateButton size="small" variant="outlined" loading={actionLoading} onClick={() => void onArchive()}>
              Archivar
            </CorporateButton>
          )}
          {!editing && canDelete && (
            <CorporateButton size="small" colorVariant="destructiveFilled" onClick={onDelete}>
              Eliminar
            </CorporateButton>
          )}
        </Box>
      )}

      {mode === 'create' && (
        <Box
          sx={{
            px: 3,
            py: 1.5,
            display: 'flex',
            gap: 1,
            flexWrap: 'wrap',
            borderBottom: `1px solid ${colors.border.subtle}`,
            flexShrink: 0,
          }}
        >
          <CorporateButton size="small" colorVariant="primary" loading={saving} onClick={handleSave}>
            Guardar borrador
          </CorporateButton>
          {onImportClick && (
            <CorporateButton size="small" variant="outlined" disabled={saving} onClick={onImportClick}>
              Importar JSON
            </CorporateButton>
          )}
          <CorporateButton size="small" colorVariant="cancel" disabled={saving} onClick={onClose}>
            Cancelar
          </CorporateButton>
        </Box>
      )}

      <Box sx={{ px: 3, py: 2.5, overflow: 'auto', flex: 1 }}>
        {loading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 8 }}>
            <CircularProgress size={28} />
          </Box>
        ) : (
          <>
            {error && (
              <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>
                {error}
              </Alert>
            )}
            {editing || mode === 'create' ? (
              <SkillEditForm
                mode={mode}
                form={form}
                flujoText={flujoText}
                reglasText={reglasText}
                guardrailsText={guardrailsText}
                doneWhen={doneWhen}
                doneWhenKeysText={doneWhenKeysText}
                editSlug={skill?.slug}
                onNameChange={handleNameChange}
                onSlugChange={(value) => {
                  setSlugTouched(true);
                  set('slug', slugifyCatalog(value));
                }}
                onOwnerUserIdChange={(value) => set('owner_user_id', value)}
                ownerLabel={form.ownerLabel}
                onSummaryChange={(value) => set('summary', value)}
                onDescriptionChange={(value) => set('description', value)}
                onFlujoChange={setFlujoText}
                onReglasChange={setReglasText}
                onGuardrailsChange={setGuardrailsText}
                onDoneWhenKeysChange={setDoneWhenKeysText}
                onToggleProductExt={(ext) => {
                  const current = form.done_when?.product_ext || [];
                  const next = current.includes(ext)
                    ? current.filter((item) => item !== ext)
                    : [...current, ext];
                  set('done_when', { ...form.done_when, product_ext: next });
                }}
                flujoList={flujoList}
                reglasList={reglasList}
                guardrailsList={guardrailsList}
              />
            ) : (
              skill && <SkillPreview skill={skill} canEdit={canEdit} actionLoading={actionLoading} onRollback={onRollback} />
            )}
          </>
        )}
      </Box>
    </Drawer>
  );
}

function SkillPreview({
  skill,
  canEdit,
  actionLoading,
  onRollback,
}: {
  skill: Skill;
  canEdit: boolean;
  actionLoading: boolean;
  onRollback: (index: number) => Promise<void>;
}) {
  return (
    <>
      {skill.updated_at && (
        <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mb: 1.5 }}>
          Actualizado: {new Date(skill.updated_at).toLocaleString('es-ES')}
        </Typography>
      )}
      <Typography sx={{ fontSize: typeScale.body, mb: 2 }}>{skill.description || skill.summary}</Typography>
      <SectionTitle title="Flujo" mb={0.5} />
      <Box component="ul" sx={{ pl: 2, fontSize: typeScale.body, mb: 2 }}>
        {skill.flujo.map((step, i) => (
          <li key={i}>{String(step)}</li>
        ))}
      </Box>
      {skill.reglas.length > 0 && (
        <>
          <SectionTitle title="Reglas" mb={0.5} />
          <Box component="ul" sx={{ pl: 2, fontSize: typeScale.body, mb: 2 }}>
            {skill.reglas.map((r, i) => (
              <li key={i}>{String(r)}</li>
            ))}
          </Box>
        </>
      )}
      {formatDoneWhenLines(skill.done_when).length > 0 && (
        <>
          <SectionTitle title="Cierre de fase" mb={0.5} />
          <Box component="ul" sx={{ pl: 2, fontSize: typeScale.body, mb: 2 }}>
            {formatDoneWhenLines(skill.done_when).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </Box>
        </>
      )}
      {skill.guardrails.length > 0 && (
        <>
          <SectionTitle title="Guardarraíles" mb={0.5} />
          {skill.guardrails.map((g, i) => (
            <Typography key={i} sx={{ fontSize: typeScale.body, color: colors.error.main, mb: 0.5 }}>
              • {g}
            </Typography>
          ))}
        </>
      )}
      <SectionTitle title="Agentes que la usan" mb={0.5} />
      <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mb: 2 }}>
        {skill.agent_slugs.length === 0 ? (
          <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>—</Typography>
        ) : (
          skill.agent_slugs.map((a) => <PlatformEntityChip key={a} kind="agent" slug={a} />)
        )}
      </Box>
      <SectionTitle title="Historial" mb={0.5} />
      <CatalogHistoryList
        history={skill.history}
        onRollback={canEdit ? onRollback : undefined}
        rollingBack={actionLoading}
      />
    </>
  );
}

function SkillEditForm({
  mode,
  form,
  flujoText,
  reglasText,
  guardrailsText,
  doneWhen,
  doneWhenKeysText,
  editSlug,
  onNameChange,
  onSlugChange,
  onOwnerUserIdChange,
  ownerLabel,
  onSummaryChange,
  onDescriptionChange,
  onFlujoChange,
  onReglasChange,
  onGuardrailsChange,
  onDoneWhenKeysChange,
  onToggleProductExt,
  flujoList,
  reglasList,
  guardrailsList,
}: {
  mode: Mode;
  form: SkillFormState;
  flujoText: string;
  reglasText: string;
  guardrailsText: string;
  doneWhen: SkillDoneWhen;
  doneWhenKeysText: string;
  editSlug?: string;
  onNameChange: (value: string) => void;
  onSlugChange: (value: string) => void;
  onOwnerUserIdChange: (value: string | null) => void;
  ownerLabel?: string | null;
  onSummaryChange: (value: string) => void;
  onDescriptionChange: (value: string) => void;
  onFlujoChange: (value: string) => void;
  onReglasChange: (value: string) => void;
  onGuardrailsChange: (value: string) => void;
  onDoneWhenKeysChange: (value: string) => void;
  onToggleProductExt: (ext: string) => void;
  flujoList: string[];
  reglasList: string[];
  guardrailsList: string[];
}) {
  return (
    <>
      {mode === 'create' && (
        <CorporateCallout variant="info" sx={{ mb: 2 }}>
          Se guardará como <strong>borrador</strong>. No afectará a los agentes hasta que la
          publiques.
        </CorporateCallout>
      )}
      <DialogSection title="Identidad" subtitle="Nombre visible y slug técnico del catálogo.">
        <Box sx={dialogFormStackSx()}>
          <CorporateTextField
            label="Nombre"
            value={form.name}
            onChange={(e) => onNameChange(e.target.value)}
            required
            fullWidth
            size="medium"
            autoFocus
          />
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
            {mode === 'create' ? (
              <CorporateTextField
                label="Slug"
                value={form.slug || ''}
                onChange={(e) => onSlugChange(e.target.value)}
                helperText="Identificador único en minúsculas"
                fullWidth
                size="medium"
              />
            ) : (
              <CorporateTextField label="Slug" value={editSlug || ''} fullWidth size="medium" disabled />
            )}
            <ResponsiblePicker
              label="Responsable"
              userId={form.owner_user_id ?? null}
              displayLabel={ownerLabel}
              onUserIdChange={onOwnerUserIdChange}
              fullWidth
              required
            />
          </Box>
        </Box>
      </DialogSection>
      <DialogSection
        title="Comportamiento"
        subtitle="Qué hace la capacidad y cómo debe actuar el agente."
        divider
      >
        <Box sx={dialogFormStackSx()}>
          <CorporateTextField
            label="Resumen"
            value={form.summary || ''}
            onChange={(e) => onSummaryChange(e.target.value)}
            fullWidth
            size="medium"
            multiline
            minRows={2}
          />
          <CorporateTextField
            label="Descripción"
            value={form.description || ''}
            onChange={(e) => onDescriptionChange(e.target.value)}
            fullWidth
            size="medium"
            multiline
            minRows={3}
          />
          <CorporateTextField
            label="Flujo"
            value={flujoText}
            onChange={(e) => onFlujoChange(e.target.value)}
            fullWidth
            size="medium"
            multiline
            minRows={4}
            helperText="Una línea por paso. Nombra aquí las tools MCP; el permiso se concede en el agente."
            sx={wizardMultilineFieldSx}
          />
          <CorporateTextField
            label="Reglas"
            value={reglasText}
            onChange={(e) => onReglasChange(e.target.value)}
            fullWidth
            size="medium"
            multiline
            minRows={3}
            helperText="Una línea por regla. Incluye cuándo usar o evitar cada tool."
          />
        </Box>
      </DialogSection>
      <DialogSection
        title="Cierre de fase"
        subtitle="Vacío = esta capacidad no gobierna el ciclo. El motor solo avanza o deja cerrar cuando se cumple lo que declares aquí."
        divider
      >
        <Box sx={dialogFormStackSx()}>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
            {DONE_WHEN_PRODUCT_EXTS.map((ext) => (
              <FormControlLabel
                key={ext}
                sx={{ mr: 1.5 }}
                control={
                  <Checkbox
                    size="small"
                    checked={(doneWhen.product_ext || []).includes(ext)}
                    onChange={() => onToggleProductExt(ext)}
                    sx={{ color: colors.ink.main, '&.Mui-checked': { color: colors.primary.main } }}
                  />
                }
                label={ext}
              />
            ))}
          </Box>
          <CorporateTextField
            label="Claves de contexto"
            value={doneWhenKeysText}
            onChange={(e) => onDoneWhenKeysChange(e.target.value)}
            fullWidth
            size="medium"
            multiline
            minRows={2}
            helperText="Una clave por línea (ej. reservados_ok). Deben existir en el contexto del ciclo."
          />
        </Box>
      </DialogSection>
      <DialogSection title="Guardarraíles" subtitle="Restricciones que el agente no debe violar." divider>
        <CorporateTextField
          label="Guardarraíles"
          value={guardrailsText}
          onChange={(e) => onGuardrailsChange(e.target.value)}
          fullWidth
          size="medium"
          multiline
          minRows={2}
          helperText="Una línea por guardarraíl"
        />
      </DialogSection>
      <DialogSection
        title="Vista previa"
        subtitle="Aproximación del bloque que se inyectará en el system prompt."
        divider
      >
        <SkillPromptPreview
          name={form.name}
          summary={form.summary}
          description={form.description}
          flujo={flujoList}
          reglas={reglasList}
          guardrails={guardrailsList}
          doneWhen={doneWhen}
        />
      </DialogSection>
    </>
  );
}
