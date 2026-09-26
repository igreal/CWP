import { useEffect, useMemo, useState, type ReactNode } from 'react';

import {
  Box,
  Chip,
  FormControl,
  FormControlLabel,
  FormGroup,
  InputLabel,
  MenuItem,
  Select,
  Switch,
  Typography,
  Checkbox,
} from '@mui/material';

import { apiService } from '../../services/api';
import {
  Agent,
  AgentCreatePayload,
  AgentUpdatePayload,
  KnowledgeAccessLevel,
  KnowledgeArea,
  McpServer,
  SkillBrief,
} from '../../types/platform';
import { errorMessage } from '../../utils/errorMessage';
import { CorporateButton, CorporateTextField } from '../../components/ui';
import { CorporateDialog, DialogSection } from '../../components/ui/dialog';
import { colors } from '../../constants/nav';
import { keepMultilineVisible, wizardMultilineFieldSx } from './agentFormStyles';
import { WizardStepper } from './WizardStepper';
import { PRESENTATION_MODES, PRESENTATION_TOOL_OPTIONS, normalizePresentationTools } from './agentPresentationTools';
import { AgentMcpGrantEditor } from './AgentMcpGrantEditor';
import {
  activeMcpCount,
  allowedToolsSummary,
  buildMcpPayload,
  enrichGrantsWithServerTools,
  grantsFromAgent,
  grantsFromServers,
  McpGrantDraft,
} from './agentMcpGrants';

import { typeScale } from '../../theme/designTokens';
import { ResponsiblePicker } from '../../components/platform/ResponsiblePicker';

const STEPS = [
  'Identidad',
  'Misión',
  'Reglas',
  'Contexto',
  'Acceso a datos',
  'Ejecución',
  'Presentación',
  'Confirmar',
] as const;

const EXEC_DEFAULT_MAX_TURNS = 30;
const EXEC_FALLBACK_MAX_ROUNDS = 20;
const EXEC_ROUNDS_MIN = 3;
const EXEC_ROUNDS_MAX = 50;
const LLM_PLATFORM = '__platform__';
const LLM_CUSTOM = '__custom__';
const FALLBACK_LLM_DEPLOYMENTS = ['gpt-4.1-mini', 'gpt-4.1', 'gpt-4o-mini', 'gpt-5.4-mini'];

const ALCANCE_OPTIONS = ['Interno', 'Clientes'];

type WizardMode = 'create' | 'edit';

type Props = {
  mode: WizardMode;
  agent: Agent | null;
  open: boolean;
  onClose: () => void;
  onSaved: (agent: Agent) => void;
};

function emptyFormState() {
  return {
    name: '',
    icon: '🤖',
    ownerUserId: null as string | null,
    ownerLabel: '',
    alcance: [] as string[],
    mission: '',
    reglasText: '',
    enabled: true,
    skillSlugs: [] as string[],
    // Nivel de acceso por área de conocimiento; ausencia = sin acceso.
    knowledgeLevels: {} as Record<string, KnowledgeAccessLevel>,
    mcpGrants: [] as McpGrantDraft[],
    responseMode: 'hybrid' as 'hybrid' | 'structured' | 'prose',
    showTrace: true,
    presentationTools: [...PRESENTATION_TOOL_OPTIONS],
    suggestionsText: '',
    execEnabled: false,
    execApproversText: '',
    execMaxTurns: String(EXEC_DEFAULT_MAX_TURNS),
    // Rondas de LLM por avance antes de escalar; vacío = default de plataforma.
    execMaxRounds: '',
    // B2 · paradas obligatorias: una línea por tool («tool: clave1, clave2»).
    execPreconditionsText: '',
    // B2 · claves obligatorias para poder cerrar el ciclo (separadas por comas).
    execFinishRequiresText: '',
    llmDeployment: '',
    llmCustomMode: false,
    // Claves de checkpoint_config que el wizard no gestiona: se preservan tal cual,
    // porque el backend sustituye el objeto entero (no hace merge).
    checkpointExtra: {} as Record<string, unknown>,
  };
}

function formFromAgent(agent: Agent, servers: McpServer[] = []): ReturnType<typeof emptyFormState> {
  const rc = agent.response_config ?? {};
  const cc = (agent.checkpoint_config ?? {}) as Record<string, unknown>;
  const {
    type: ccType,
    approvers: ccApprovers,
    max_turns: ccMaxTurns,
    max_rounds_per_advance: ccMaxRounds,
    tool_preconditions: ccPreconditions,
    finish_requires: ccFinishRequires,
    ...checkpointExtra
  } = cc;
  return {
    name: agent.name,
    icon: agent.icon ?? '🤖',
    ownerUserId: agent.owner_user_id ?? null,
    ownerLabel: agent.owner ?? '',
    alcance: [...(agent.alcance ?? [])],
    mission: agent.mission ?? '',
    reglasText: (agent.reglas ?? []).join('\n'),
    enabled: agent.enabled,
    skillSlugs: [...(agent.skill_slugs ?? [])],
    knowledgeLevels: Object.fromEntries(
      (agent.knowledge_grants ?? [])
        .filter((g) => g.access_level !== 'none')
        .map((g) => [g.area_slug, g.access_level]),
    ),
    mcpGrants: servers.length
      ? enrichGrantsWithServerTools(grantsFromAgent(agent), servers)
      : grantsFromAgent(agent),
    responseMode: (rc.mode as 'hybrid' | 'structured' | 'prose') ?? 'hybrid',
    showTrace: rc.show_trace_in_html ?? true,
    presentationTools: normalizePresentationTools(rc.presentation_tools),
    suggestionsText: Array.isArray(agent.trigger_config?.suggestions)
      ? (agent.trigger_config.suggestions as string[]).join('\n')
      : '',
    execEnabled: ccType === 'autonomous',
    execApproversText: Array.isArray(ccApprovers) ? (ccApprovers as string[]).join('\n') : '',
    execMaxTurns: String(Number(ccMaxTurns) > 0 ? Number(ccMaxTurns) : EXEC_DEFAULT_MAX_TURNS),
    execMaxRounds: Number(ccMaxRounds) > 0 ? String(Number(ccMaxRounds)) : '',
    execPreconditionsText:
      ccPreconditions && typeof ccPreconditions === 'object' && !Array.isArray(ccPreconditions)
        ? Object.entries(ccPreconditions as Record<string, unknown>)
            .map(([tool, keys]) => `${tool}: ${Array.isArray(keys) ? keys.join(', ') : String(keys)}`)
            .join('\n')
        : '',
    execFinishRequiresText: Array.isArray(ccFinishRequires)
      ? (ccFinishRequires as string[]).join(', ')
      : typeof ccFinishRequires === 'string'
        ? ccFinishRequires
        : '',
    llmDeployment: (agent.llm_deployment ?? '').trim(),
    llmCustomMode:
      Boolean((agent.llm_deployment ?? '').trim()) &&
      !FALLBACK_LLM_DEPLOYMENTS.includes((agent.llm_deployment ?? '').trim()),
    checkpointExtra,
  };
}

export function AgentWizard({ mode, agent, open, onClose, onSaved }: Props) {
  const isCreate = mode === 'create';

  const [step, setStep] = useState(0);
  const [form, setForm] = useState(emptyFormState);
  const [skillsCatalog, setSkillsCatalog] = useState<SkillBrief[]>([]);
  const [knowledgeAreas, setKnowledgeAreas] = useState<KnowledgeArea[]>([]);
  const [knowledgeAreasFailed, setKnowledgeAreasFailed] = useState(false);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [platformMaxTurns, setPlatformMaxTurns] = useState(EXEC_DEFAULT_MAX_TURNS);
  const [platformMaxRounds, setPlatformMaxRounds] = useState(EXEC_FALLBACK_MAX_ROUNDS);
  const [roundsMin, setRoundsMin] = useState(EXEC_ROUNDS_MIN);
  const [roundsMax, setRoundsMax] = useState(EXEC_ROUNDS_MAX);
  const [platformDefaultDeployment, setPlatformDefaultDeployment] = useState('gpt-4.1-mini');
  const [knownDeployments, setKnownDeployments] = useState<string[]>([...FALLBACK_LLM_DEPLOYMENTS]);

  useEffect(() => {
    if (!open) return;
    setStep(0);
    setError('');
    setKnowledgeAreasFailed(false);
    setCatalogLoading(true);
    // El formulario se rellena desde el agente, no desde el catálogo: un 403
    // en áreas de conocimiento no puede dejar el wizard vacío ni borrar grants.
    if (!isCreate && agent) {
      setForm(formFromAgent(agent));
    } else if (isCreate) {
      setForm(emptyFormState());
    }

    const core = Promise.all([apiService.listSkills(), apiService.listMcpServers()]).then(
      ([skills, servers]) => {
        setSkillsCatalog(skills);
        if (isCreate) {
          setForm((prev) => ({ ...prev, mcpGrants: grantsFromServers(servers) }));
        } else if (agent) {
          setForm((prev) => ({
            ...prev,
            mcpGrants: enrichGrantsWithServerTools(grantsFromAgent(agent), servers),
          }));
        }
      },
    );

    const areas = apiService
      .listKnowledgeAreas()
      .then((list) => setKnowledgeAreas(list))
      .catch(() => {
        setKnowledgeAreas([]);
        setKnowledgeAreasFailed(true);
      });

    const runtime = apiService
      .getPlatformRuntime()
      .then((rt) => {
        if (rt.runs_default_max_turns > 0) setPlatformMaxTurns(rt.runs_default_max_turns);
        if (rt.runs_max_rounds_per_advance > 0) setPlatformMaxRounds(rt.runs_max_rounds_per_advance);
        if (rt.runs_max_rounds_per_advance_min > 0) setRoundsMin(rt.runs_max_rounds_per_advance_min);
        if (rt.runs_max_rounds_per_advance_max > 0) setRoundsMax(rt.runs_max_rounds_per_advance_max);
        const platformDep = (rt.azure_openai_deployment || '').trim();
        if (platformDep) setPlatformDefaultDeployment(platformDep);
        const known = (rt.llm_known_deployments ?? [])
          .map((name) => name.trim())
          .filter(Boolean);
        const options = known.length ? known : [...FALLBACK_LLM_DEPLOYMENTS];
        setKnownDeployments(options);
        setForm((prev) => {
          const dep = prev.llmDeployment.trim();
          if (!dep) return { ...prev, llmCustomMode: false };
          return { ...prev, llmCustomMode: !options.includes(dep) };
        });
      })
      .catch(() => {
        /* El wizard sigue con los fallbacks si Config no está disponible. */
      });

    Promise.all([core, areas, runtime])
      .catch(() => setError('No se pudo cargar el catálogo de la plataforma.'))
      .finally(() => setCatalogLoading(false));
  }, [open, agent, isCreate]);

  const reglasPreview = useMemo(
    () =>
      form.reglasText
        .split('\n')
        .map((r) => r.trim())
        .filter(Boolean),
    [form.reglasText],
  );

  const llmSelectValue = form.llmCustomMode ? LLM_CUSTOM : form.llmDeployment || LLM_PLATFORM;
  const llmSummaryLabel = form.llmDeployment.trim()
    ? form.llmDeployment.trim()
    : `Predeterminado de plataforma (${platformDefaultDeployment})`;

  const toggleAlcance = (value: string) => {
    setForm((prev) => ({
      ...prev,
      alcance: prev.alcance.includes(value)
        ? prev.alcance.filter((a) => a !== value)
        : [...prev.alcance, value],
    }));
  };

  const toggleSkill = (slug: string) => {
    setForm((prev) => ({
      ...prev,
      skillSlugs: prev.skillSlugs.includes(slug)
        ? prev.skillSlugs.filter((s) => s !== slug)
        : [...prev.skillSlugs, slug],
    }));
  };

  const setKnowledgeLevel = (slug: string, level: KnowledgeAccessLevel) => {
    setForm((prev) => {
      const next = { ...prev.knowledgeLevels };
      if (level === 'none') delete next[slug];
      else next[slug] = level;
      return { ...prev, knowledgeLevels: next };
    });
  };

  const handleClose = () => {
    if (saving) return;
    onClose();
  };

  const execApprovers = useMemo(
    () =>
      form.execApproversText
        .split(/[\n,;]+/)
        .map((a) => a.trim())
        .filter(Boolean),
    [form.execApproversText],
  );

  // B2 · «tool: clave1, clave2» por línea → {tool: [claves]}.
  const execPreconditions = useMemo(() => {
    const result: Record<string, string[]> = {};
    for (const line of form.execPreconditionsText.split('\n')) {
      const idx = line.indexOf(':');
      if (idx <= 0) continue;
      const tool = line.slice(0, idx).trim();
      const keys = line
        .slice(idx + 1)
        .split(/[,;]+/)
        .map((k) => k.trim())
        .filter(Boolean);
      if (tool && keys.length) result[tool] = keys;
    }
    return result;
  }, [form.execPreconditionsText]);

  const execFinishRequires = useMemo(
    () =>
      form.execFinishRequiresText
        .split(/[\n,;]+/)
        .map((k) => k.trim())
        .filter(Boolean),
    [form.execFinishRequiresText],
  );

  const buildCheckpointConfig = (): Record<string, unknown> => {
    if (!form.execEnabled) return { ...form.checkpointExtra };
    const turns = Number(form.execMaxTurns);
    const cfg: Record<string, unknown> = {
      ...form.checkpointExtra,
      type: 'autonomous',
      approvers: execApprovers,
      max_turns: Number.isFinite(turns) && turns > 0 ? Math.round(turns) : EXEC_DEFAULT_MAX_TURNS,
    };
    // Solo se persiste si la persona fija un valor: vacío = default de plataforma.
    const rounds = Number(form.execMaxRounds);
    if (form.execMaxRounds.trim() && Number.isFinite(rounds) && rounds > 0) {
      cfg.max_rounds_per_advance = Math.round(rounds);
    }
    if (Object.keys(execPreconditions).length) cfg.tool_preconditions = execPreconditions;
    if (execFinishRequires.length) cfg.finish_requires = execFinishRequires;
    return cfg;
  };

  const buildPayload = (): AgentCreatePayload | AgentUpdatePayload => ({
    name: form.name.trim(),
    icon: form.icon.trim() || '🤖',
    owner_user_id: form.ownerUserId || undefined,
    alcance: form.alcance,
    mission: form.mission.trim(),
    reglas: reglasPreview,
    enabled: form.enabled,
    skill_slugs: form.skillSlugs,
    knowledge_grants: Object.entries(form.knowledgeLevels).map(([area_slug, access_level]) => ({
      area_slug,
      access_level,
    })),
    mcp_grants: buildMcpPayload(form.mcpGrants),
    response_config: {
      mode: form.responseMode,
      show_trace_in_html: form.showTrace,
      presentation_tools: form.presentationTools,
    },
    trigger_config: {
      type: 'event',
      suggestions: form.suggestionsText
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean)
        .slice(0, 6),
    },
    checkpoint_config: buildCheckpointConfig(),
    llm_deployment: form.llmDeployment.trim() || null,
  });

  const handleSave = async () => {
    setSaving(true);
    setError('');
    if (!form.ownerUserId) {
      setError('Elige un responsable del directorio de usuarios.');
      setSaving(false);
      return;
    }
    const payload = buildPayload();
    if (knowledgeAreasFailed && !isCreate) {
      delete (payload as AgentUpdatePayload).knowledge_grants;
    }
    try {
      const saved = isCreate
        ? await apiService.createAgent(payload as AgentCreatePayload)
        : await apiService.updateAgent(agent!.slug, payload);
      onSaved(saved);
      onClose();
    } catch (err: unknown) {
      setError(errorMessage(err, 'No se pudo guardar el agente.'));
    } finally {
      setSaving(false);
    }
  };

  const canNext =
    (step === 0 && form.name.trim().length > 0 && Boolean(form.ownerUserId)) ||
    (step === 1 && form.mission.trim().length > 0) ||
    (step === 2 && reglasPreview.length > 0) ||
    step >= 3;

  if (!open) return null;
  if (!isCreate && !agent) return null;

  const title = isCreate ? 'Nuevo agente' : `Configurar · ${agent?.name ?? ''}`;

  return (
    <CorporateDialog
      open={open}
      onClose={handleClose}
      maxWidth="lg"
      fullWidth
      flexLayout
      scrollResetKey={step}
      title={title}
      contentDividers
      stackSections={false}
      PaperProps={{
        sx: {
          width: { xs: '100%', sm: 720, md: 880, lg: 920 },
          maxWidth: '96vw',
        },
      }}
      actions={
        <>
          <CorporateButton colorVariant="cancel" onClick={handleClose} disabled={saving}>
            Cancelar
          </CorporateButton>
          {step > 0 && (
            <CorporateButton variant="outlined" onClick={() => setStep((s) => s - 1)} disabled={saving}>
              Atrás
            </CorporateButton>
          )}
          {step < STEPS.length - 1 ? (
            <CorporateButton
              colorVariant="primary"
              onClick={() => setStep((s) => s + 1)}
              disabled={!canNext || saving || catalogLoading}
            >
              Siguiente
            </CorporateButton>
          ) : (
            <CorporateButton colorVariant="primary" onClick={handleSave} loading={saving}>
              {isCreate ? 'Crear agente' : 'Guardar cambios'}
            </CorporateButton>
          )}
        </>
      }
    >
      <WizardStepper
        steps={STEPS}
        activeStep={step}
        onStepSelect={(index) => {
          if (index >= 0 && index <= step) setStep(index);
        }}
      />

      {error && (
        <Typography color="error" sx={{ mb: 2, fontSize: typeScale.body }}>
          {error}
        </Typography>
      )}

        {step === 0 && (
          <DialogSection
            title="Identidad del agente"
            subtitle="Nombre visible, icono, propietario, modelo de IA y carteras de alcance."
          >
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              <CorporateTextField
                fullWidth
                label="Nombre"
                autoFocus
                value={form.name}
                onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
              />
              <CorporateTextField
                fullWidth
                label="Icono"
                value={form.icon}
                onChange={(e) => setForm((p) => ({ ...p, icon: e.target.value }))}
                helperText="Emoji o símbolo corto (p. ej. 🏠)"
              />
              <ResponsiblePicker
                userId={form.ownerUserId}
                displayLabel={form.ownerLabel}
                onUserIdChange={(ownerUserId) => setForm((p) => ({ ...p, ownerUserId }))}
                label="Responsable"
                required
              />
              <FormControl fullWidth size="small">
                <InputLabel id="llm-deployment-label">Modelo de IA</InputLabel>
                <Select
                  labelId="llm-deployment-label"
                  label="Modelo de IA"
                  value={llmSelectValue}
                  onChange={(e) => {
                    const next = String(e.target.value);
                    if (next === LLM_PLATFORM) {
                      setForm((p) => ({ ...p, llmDeployment: '', llmCustomMode: false }));
                      return;
                    }
                    if (next === LLM_CUSTOM) {
                      setForm((p) => ({
                        ...p,
                        llmCustomMode: true,
                        llmDeployment: knownDeployments.includes(p.llmDeployment) ? '' : p.llmDeployment,
                      }));
                      return;
                    }
                    setForm((p) => ({ ...p, llmDeployment: next, llmCustomMode: false }));
                  }}
                >
                  <MenuItem value={LLM_PLATFORM}>
                    Predeterminado de plataforma ({platformDefaultDeployment})
                  </MenuItem>
                  {knownDeployments.map((name) => (
                    <MenuItem key={name} value={name}>
                      {name}
                    </MenuItem>
                  ))}
                  <MenuItem value={LLM_CUSTOM}>Otro (nombre del deployment en Azure)</MenuItem>
                </Select>
              </FormControl>
              {form.llmCustomMode && (
                <CorporateTextField
                  fullWidth
                  label="Nombre del deployment"
                  value={form.llmDeployment}
                  onChange={(e) => setForm((p) => ({ ...p, llmDeployment: e.target.value }))}
                  placeholder="mi-gpt-4.1"
                  helperText="Debe coincidir exactamente con un deployment del recurso Azure OpenAI."
                />
              )}
              {!form.llmCustomMode && (
                <Typography sx={{ fontSize: typeScale.caption, color: colors.ink.soft, mt: -1 }}>
                  Chat y ciclos de este agente usarán este deployment. El predeterminado es el de Ajustes.
                </Typography>
              )}
              <Box>
                <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, color: colors.ink.main, mb: 1 }}>
                  Alcance cartera
                </Typography>
                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                  {ALCANCE_OPTIONS.map((opt) => (
                    <Chip
                      key={opt}
                      label={opt}
                      clickable
                      color={form.alcance.includes(opt) ? 'primary' : 'default'}
                      variant={form.alcance.includes(opt) ? 'filled' : 'outlined'}
                      onClick={() => toggleAlcance(opt)}
                    />
                  ))}
                </Box>
              </Box>
            </Box>
          </DialogSection>
        )}

        {step === 1 && (
          <DialogSection title="Misión del agente" subtitle="Qué debe lograr y cómo debe comportarse en general.">
            <CorporateTextField
              fullWidth
              multiline
              size="medium"
              minRows={6}
              autoFocus
              value={form.mission}
              onChange={(e) => setForm((p) => ({ ...p, mission: e.target.value }))}
              onFocus={keepMultilineVisible}
              placeholder="Describe el propósito del agente…"
              sx={wizardMultilineFieldSx}
            />
            <CorporateTextField
              fullWidth
              multiline
              minRows={4}
              label="Sugerencias de chat"
              value={form.suggestionsText}
              onChange={(e) => setForm((p) => ({ ...p, suggestionsText: e.target.value }))}
              placeholder={'¿Hay viviendas en Valladolid?\nDime el estado del activo 796-404'}
              helperText="Una por línea. Aparecen como atajos al abrir el chat."
              sx={{ mt: 2 }}
            />
          </DialogSection>
        )}

        {step === 2 && (
          <DialogSection title="Reglas operativas" subtitle="Una regla por línea. El agente las aplicará en cada consulta.">
            <CorporateTextField
              fullWidth
              multiline
              size="medium"
              minRows={8}
              autoFocus
              value={form.reglasText}
              onChange={(e) => setForm((p) => ({ ...p, reglasText: e.target.value }))}
              onFocus={keepMultilineVisible}
              placeholder={'Responder siempre en español.\nNo inventar datos…'}
              sx={wizardMultilineFieldSx}
            />
          </DialogSection>
        )}

        {step === 3 && (
          <DialogSection
            title="Contexto"
            subtitle="Capacidades (skills) del system prompt y áreas de conocimiento que el agente puede consultar con sus tools."
          >
            <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, color: colors.ink.main, mb: 1 }}>
              Capacidades ({form.skillSlugs.length})
            </Typography>
            <FormGroup sx={{ mb: 2.5 }}>
              {skillsCatalog.map((s) => (
                <FormControlLabel
                  key={s.slug}
                  control={
                    <Checkbox
                      checked={form.skillSlugs.includes(s.slug)}
                      onChange={() => toggleSkill(s.slug)}
                    />
                  }
                  label={
                    <Box>
                      <Typography sx={{ fontSize: typeScale.body, fontWeight: 500 }}>{s.name}</Typography>
                      {s.summary && (
                        <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>{s.summary}</Typography>
                      )}
                    </Box>
                  }
                />
              ))}
            </FormGroup>
            <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, color: colors.ink.main, mb: 1 }}>
              Áreas de conocimiento ({Object.keys(form.knowledgeLevels).length})
            </Typography>
            {knowledgeAreasFailed ? (
              <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
                No se han podido cargar las áreas de conocimiento. Los accesos actuales se
                conservarán al guardar.
              </Typography>
            ) : knowledgeAreas.length === 0 ? (
              <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
                No hay áreas de conocimiento. Créalas en la página Conocimiento.
              </Typography>
            ) : (
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                {knowledgeAreas.map((a) => (
                  <Box
                    key={a.slug}
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 2,
                      p: 1,
                      border: '1px solid',
                      borderColor: 'divider',
                      borderRadius: 1,
                    }}
                  >
                    <Box sx={{ minWidth: 0 }}>
                      <Typography sx={{ fontSize: typeScale.body, fontWeight: 500 }}>{a.name}</Typography>
                      {a.description && (
                        <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }} noWrap>
                          {a.description}
                        </Typography>
                      )}
                    </Box>
                    <FormControl size="small" sx={{ minWidth: 140, flexShrink: 0 }}>
                      <Select
                        value={form.knowledgeLevels[a.slug] ?? 'none'}
                        onChange={(e) =>
                          setKnowledgeLevel(a.slug, e.target.value as KnowledgeAccessLevel)
                        }
                      >
                        <MenuItem value="none">Sin acceso</MenuItem>
                        <MenuItem value="read">Lectura</MenuItem>
                        <MenuItem value="write">Escritura</MenuItem>
                      </Select>
                    </FormControl>
                  </Box>
                ))}
              </Box>
            )}
          </DialogSection>
        )}

        {step === 4 && (
          <DialogSection
            title="Acceso a datos (MCP)"
            subtitle="Por conector: sin acceso, todas las de lectura, o selección personalizada. Escritura interna y efecto externo se conceden tool a tool."
          >
            <AgentMcpGrantEditor
              grants={form.mcpGrants}
              onChange={(mcpGrants) => setForm((p) => ({ ...p, mcpGrants }))}
            />
          </DialogSection>
        )}

        {step === 5 && (
          <DialogSection
            title="Modo ejecución (ciclos)"
            subtitle="Permite lanzar ciclos autónomos: el agente sigue su proceso y para a pedir datos, aprobaciones o esperas."
          >
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              <FormControlLabel
                control={
                  <Switch
                    checked={form.execEnabled}
                    onChange={(_, v) => setForm((p) => ({ ...p, execEnabled: v }))}
                  />
                }
                label={
                  <Typography sx={{ fontSize: typeScale.body, fontWeight: 500 }}>
                    Agente ejecutable (botón «Lanzar ciclo» en la bandeja)
                  </Typography>
                }
              />
              {form.execEnabled && (
                <>
                  <CorporateTextField
                    fullWidth
                    multiline
                    minRows={3}
                    label="Aprobadores por defecto"
                    value={form.execApproversText}
                    onChange={(e) => setForm((p) => ({ ...p, execApproversText: e.target.value }))}
                    placeholder={'isabel\ncarlos'}
                    helperText="Uno por línea (clave de usuario). Deciden las aprobaciones cuando el agente no indica a quién pedirlas."
                  />
                  <CorporateTextField
                    fullWidth
                    type="number"
                    label="Presupuesto de turnos"
                    value={form.execMaxTurns}
                    onChange={(e) => setForm((p) => ({ ...p, execMaxTurns: e.target.value }))}
                    helperText={`Máximo de llamadas al modelo por ciclo antes de escalar a una persona (por defecto ${platformMaxTurns}).`}
                    inputProps={{ min: 1, max: 200 }}
                  />
                  <CorporateTextField
                    fullWidth
                    type="number"
                    label="Rondas por avance"
                    value={form.execMaxRounds}
                    onChange={(e) => setForm((p) => ({ ...p, execMaxRounds: e.target.value }))}
                    helperText={`Rondas de modelo entre dos paradas. Vacío = lo que hay en Ajustes (${platformMaxRounds}).`}
                    inputProps={{ min: roundsMin, max: roundsMax }}
                    placeholder={String(platformMaxRounds)}
                  />
                  <CorporateTextField
                    fullWidth
                    multiline
                    minRows={3}
                    label="Paradas obligatorias por tool"
                    value={form.execPreconditionsText}
                    onChange={(e) => setForm((p) => ({ ...p, execPreconditionsText: e.target.value }))}
                    placeholder={'generar_tubo: fecha_confirmada, reservados_ok'}
                    helperText="Una línea por tool: «tool: clave1, clave2». El motor rechaza la llamada si esas claves no están en el contexto del ciclo (conseguidas vía datos o aprobación)."
                  />
                  <CorporateTextField
                    fullWidth
                    label="Claves obligatorias para cerrar el ciclo"
                    value={form.execFinishRequiresText}
                    onChange={(e) => setForm((p) => ({ ...p, execFinishRequiresText: e.target.value }))}
                    placeholder="carga_verificada, reservados_ok"
                    helperText="Separadas por comas. Sin ellas, el motor no permite finalizar el ciclo."
                  />
                </>
              )}
            </Box>
          </DialogSection>
        )}

        {step === 6 && (
          <DialogSection
            title="Presentación de respuestas"
            subtitle="Modo híbrido: prosa del LLM + tarjetas generadas desde datos MCP (no HTML del modelo)."
          >
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              <FormControl fullWidth size="small">
                <InputLabel id="response-mode-label">Modo</InputLabel>
                <Select
                  labelId="response-mode-label"
                  label="Modo"
                  value={form.responseMode}
                  onChange={(e) =>
                    setForm((p) => ({
                      ...p,
                      responseMode: e.target.value as 'hybrid' | 'structured' | 'prose',
                    }))
                  }
                >
                  {PRESENTATION_MODES.map((m) => (
                    <MenuItem key={m.value} value={m.value}>
                      {m.label}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <FormControlLabel
                control={
                  <Switch
                    checked={form.showTrace}
                    onChange={(_, v) => setForm((p) => ({ ...p, showTrace: v }))}
                  />
                }
                label="Mostrar traza MCP bajo la respuesta"
              />
              <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, color: colors.ink.main }}>
                Tools con tarjeta visual
              </Typography>
              <FormGroup>
                {PRESENTATION_TOOL_OPTIONS.map((tool) => (
                  <FormControlLabel
                    key={tool}
                    control={
                      <Checkbox
                        checked={form.presentationTools.includes(tool)}
                        onChange={(_, checked) => {
                          setForm((p) => ({
                            ...p,
                            presentationTools: checked
                              ? [...p.presentationTools, tool]
                              : p.presentationTools.filter((t) => t !== tool),
                          }));
                        }}
                      />
                    }
                    label={<Typography sx={{ fontFamily: 'monospace', fontSize: typeScale.caption }}>{tool}</Typography>}
                  />
                ))}
              </FormGroup>
            </Box>
          </DialogSection>
        )}

        {step === 7 && (
          <DialogSection title="Resumen" subtitle="Revisa antes de guardar.">
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2.5 }}>
              <SummaryBlock title="Identidad">
                {form.icon} {form.name}
                {form.ownerUserId && (
                  <>
                    <br />
                    Responsable: {form.ownerLabel || form.ownerUserId}
                  </>
                )}
                {form.alcance.length > 0 && (
                  <>
                    <br />
                    Alcance: {form.alcance.join(', ')}
                  </>
                )}
                <>
                  <br />
                  Modelo: {llmSummaryLabel}
                </>
              </SummaryBlock>
              <SummaryBlock title="Misión">{form.mission.trim()}</SummaryBlock>
              <SummaryBlock title={`Reglas (${reglasPreview.length})`}>
                <Box component="ul" sx={{ m: 0, pl: 2.25 }}>
                  {reglasPreview.map((r) => (
                    <Typography component="li" key={r} sx={{ fontSize: typeScale.body, lineHeight: 1.55, mb: 0.75 }}>
                      {r}
                    </Typography>
                  ))}
                </Box>
              </SummaryBlock>
              <SummaryBlock
                title={`Contexto · ${form.skillSlugs.length} skills · ${Object.keys(form.knowledgeLevels).length} áreas de conocimiento`}
              >
                {form.skillSlugs.length === 0 && Object.keys(form.knowledgeLevels).length === 0
                  ? 'Sin contexto adicional'
                  : [
                      ...form.skillSlugs,
                      ...Object.entries(form.knowledgeLevels).map(
                        ([slug, level]) => `${slug} (${level === 'write' ? 'escritura' : 'lectura'})`,
                      ),
                    ].join(', ')}
              </SummaryBlock>
              <SummaryBlock title={`MCP · ${activeMcpCount(form.mcpGrants)} conectores activos`}>
                {form.mcpGrants
                  .filter((g) => g.access_level !== 'none')
                  .map((g) => `${g.mcp_name} (${allowedToolsSummary(g)})`)
                  .join(' · ') || 'Sin acceso MCP'}
              </SummaryBlock>
              <SummaryBlock title="Modo ejecución">
                {form.execEnabled
                  ? [
                      `Ejecutable · aprobadores: ${execApprovers.join(', ') || '(quien lanza el ciclo)'} · ${form.execMaxTurns} turnos · ${form.execMaxRounds.trim() || `plataforma (${platformMaxRounds})`} rondas/avance`,
                      Object.keys(execPreconditions).length
                        ? `paradas: ${Object.keys(execPreconditions).join(', ')}`
                        : '',
                      execFinishRequires.length ? `cierre exige: ${execFinishRequires.join(', ')}` : '',
                    ]
                      .filter(Boolean)
                      .join(' · ')
                  : 'Solo consulta (sin ciclos)'}
              </SummaryBlock>
              <Box
                sx={{
                  p: 2,
                  border: `1px solid ${colors.border.subtle}`,
                  borderRadius: 1,
                  bgcolor: colors.background.crema,
                }}
              >
                <FormControlLabel
                  control={
                    <Switch
                      checked={form.enabled}
                      onChange={(_, v) => setForm((p) => ({ ...p, enabled: v }))}
                    />
                  }
                  label={
                    <Typography sx={{ fontSize: typeScale.body, fontWeight: 500 }}>
                      Agente activo (visible en bandeja de consultas)
                    </Typography>
                  }
                />
              </Box>
            </Box>
          </DialogSection>
        )}
    </CorporateDialog>
  );
}

function SummaryBlock({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Box
      sx={{
        p: 2,
        border: `1px solid ${colors.border.subtle}`,
        borderRadius: 1,
        bgcolor: colors.background.crema,
      }}
    >
      <Typography sx={{ fontWeight: 600, fontSize: typeScale.body, color: colors.ink.main, mb: 1 }}>
        {title}
      </Typography>
      <Box sx={{ fontSize: typeScale.body, whiteSpace: 'pre-wrap', lineHeight: 1.6, wordBreak: 'break-word' }}>
        {children}
      </Box>
    </Box>
  );
}

/** @deprecated Usar AgentWizard con mode="edit" */
export function AgentEditWizard(props: Omit<Props, 'mode'>) {
  return <AgentWizard {...props} mode="edit" />;
}
