/**
 * Editor de agente a pantalla completa: contenido centrado, una pestaña por sección
 * y una sola barra de acciones.
 *
 * - Cabecera: identidad del agente, estado y un menú «⋯» con las acciones secundarias
 *   (duplicar, exportar, parche, archivar, eliminar).
 * - Pestañas: General · Misión · Reglas · Skills · Conocimiento · Conectores MCP ·
 *   Acceso · Ejecución · Presentación. Todo se edita en el sitio.
 * - Pie fijo: estado de guardado + Descartar / Guardar (Ctrl+S). Al cerrar con cambios,
 *   se pide confirmación.
 * Sirve para crear (mode="create") y para editar (mode="edit").
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Alert,
  Badge,
  Box,
  Checkbox,
  Chip,
  CircularProgress,
  Dialog,
  Divider,
  FormControlLabel,
  IconButton,
  InputAdornment,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  Stack,
  Switch,
  Tab,
  Tabs,
  TextareaAutosize,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import MoreHorizIcon from '@mui/icons-material/MoreHoriz';
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined';
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined';
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined';
import ArchiveOutlinedIcon from '@mui/icons-material/ArchiveOutlined';
import UnarchiveOutlinedIcon from '@mui/icons-material/UnarchiveOutlined';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward';
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward';
import SearchIcon from '@mui/icons-material/Search';

import { apiService } from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import {
  Agent,
  AgentCreatePayload,
  AgentUpdatePayload,
  KnowledgeAccessLevel,
  KnowledgeArea,
  SkillBrief,
} from '../../types/platform';
import { errorMessage } from '../../utils/errorMessage';
import { CorporateButton } from '../../components/ui';
import { CorporateConfirmDialog, FormDiscardConfirmDialog } from '../../components/ui/dialog';
import { StatusChip, TypeChip } from '../../components/StatusChip';
import { ResponsiblePicker } from '../../components/platform/ResponsiblePicker';
import { colors, typography } from '../../theme/designTokens';
import { SonnyCard, sonnySeedFor, slugify } from '../../components/sonny/SonnyCard';
import { Sonny } from '../../components/sonny/Sonny';
import { PRESENTATION_MODES, PRESENTATION_TOOL_OPTIONS, normalizePresentationTools } from './agentPresentationTools';
import { AgentMcpGrantEditor } from './AgentMcpGrantEditor';
import { AgentAccessEditor } from './AgentAccessEditor';
import { AgentBundlePatchDialog } from './AgentBundlePatchDialog';
import {
  activeMcpCount,
  buildMcpPayload,
  enrichGrantsWithServerTools,
  grantsFromAgent,
  grantsFromServers,
  McpGrantDraft,
} from './agentMcpGrants';

const EXEC_DEFAULT_MAX_TURNS = 30;
const EXEC_FALLBACK_MAX_ROUNDS = 20;
const LLM_PLATFORM = '__platform__';
const LLM_CUSTOM = '__custom__';
const FALLBACK_LLM_DEPLOYMENTS = ['gpt-oss:120b'];
const ALCANCE_OPTIONS = ['Interno', 'Clientes'];
const CONTENT_MAX_WIDTH = 1040;

type TabKey =
  | 'general'
  | 'mision'
  | 'reglas'
  | 'skills'
  | 'conocimiento'
  | 'mcp'
  | 'acceso'
  | 'ejecucion'
  | 'presentacion';

type FormState = ReturnType<typeof emptyFormState>;

function emptyFormState() {
  return {
    name: '',
    icon: '🤖',
    sonnyVariante: 0,
    ownerUserId: null as string | null,
    ownerLabel: '',
    alcance: [] as string[],
    mission: '',
    reglas: [] as string[],
    enabled: true,
    skillSlugs: [] as string[],
    knowledgeLevels: {} as Record<string, KnowledgeAccessLevel>,
    mcpGrants: [] as McpGrantDraft[],
    responseMode: 'hybrid' as 'hybrid' | 'structured' | 'prose',
    showTrace: true,
    presentationTools: [...PRESENTATION_TOOL_OPTIONS],
    suggestionsText: '',
    execEnabled: false,
    execApproversText: '',
    execMaxTurns: String(EXEC_DEFAULT_MAX_TURNS),
    execMaxRounds: '',
    execPreconditionsText: '',
    execFinishRequiresText: '',
    llmDeployment: '',
    llmCustomMode: false,
    // Claves que el editor no gestiona: se conservan porque el backend sustituye el objeto.
    checkpointExtra: {} as Record<string, unknown>,
    triggerExtra: {} as Record<string, unknown>,
    busEnabled: true,
    lazyTools: false,
  };
}

function formFromAgent(agent: Agent): FormState {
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
  const tc = (agent.trigger_config ?? {}) as Record<string, unknown>;
  const { suggestions: tcSuggestions, type: _tcType, ...triggerExtra } = tc;
  const dep = (agent.llm_deployment ?? '').trim();
  return {
    name: agent.name,
    icon: agent.icon ?? '🤖',
    sonnyVariante: Number(rc.sonny_variante ?? 0) || 0,
    ownerUserId: agent.owner_user_id ?? null,
    ownerLabel: agent.owner ?? '',
    alcance: [...(agent.alcance ?? [])],
    mission: agent.mission ?? '',
    reglas: [...(agent.reglas ?? [])],
    enabled: agent.enabled,
    skillSlugs: [...(agent.skill_slugs ?? [])],
    knowledgeLevels: Object.fromEntries(
      (agent.knowledge_grants ?? [])
        .filter((g) => g.access_level !== 'none')
        .map((g) => [g.area_slug, g.access_level]),
    ),
    mcpGrants: grantsFromAgent(agent),
    responseMode: (rc.mode as 'hybrid' | 'structured' | 'prose') ?? 'hybrid',
    showTrace: rc.show_trace_in_html ?? true,
    presentationTools: normalizePresentationTools(rc.presentation_tools),
    suggestionsText: Array.isArray(tcSuggestions) ? (tcSuggestions as string[]).join('\n') : '',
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
    llmDeployment: dep,
    llmCustomMode: false,
    checkpointExtra,
    triggerExtra,
    busEnabled: !(
      triggerExtra.mensajeria &&
      typeof triggerExtra.mensajeria === 'object' &&
      (triggerExtra.mensajeria as Record<string, unknown>).activa === false
    ),
    lazyTools: rc.lazy_tools === true,
  };
}

function splitList(text: string, re: RegExp = /[\n,;]+/): string[] {
  return text
    .split(re)
    .map((s) => s.trim())
    .filter(Boolean);
}

function parsePreconditions(text: string): Record<string, string[]> {
  const result: Record<string, string[]> = {};
  for (const line of text.split('\n')) {
    const idx = line.indexOf(':');
    if (idx <= 0) continue;
    const tool = line.slice(0, idx).trim();
    const keys = splitList(line.slice(idx + 1), /[,;]+/);
    if (tool && keys.length) result[tool] = keys;
  }
  return result;
}

function buildPayload(form: FormState): AgentCreatePayload & AgentUpdatePayload {
  const checkpoint: Record<string, unknown> = { ...form.checkpointExtra };
  if (form.execEnabled) {
    const turns = Number(form.execMaxTurns);
    checkpoint.type = 'autonomous';
    checkpoint.approvers = splitList(form.execApproversText);
    checkpoint.max_turns = Number.isFinite(turns) && turns > 0 ? Math.round(turns) : EXEC_DEFAULT_MAX_TURNS;
    const rounds = Number(form.execMaxRounds);
    if (form.execMaxRounds.trim() && Number.isFinite(rounds) && rounds > 0) {
      checkpoint.max_rounds_per_advance = Math.round(rounds);
    }
    const pre = parsePreconditions(form.execPreconditionsText);
    if (Object.keys(pre).length) checkpoint.tool_preconditions = pre;
    const fin = splitList(form.execFinishRequiresText);
    if (fin.length) checkpoint.finish_requires = fin;
  }
  return {
    name: form.name.trim(),
    icon: form.icon.trim() || '🤖',
    owner_user_id: form.ownerUserId || undefined,
    alcance: form.alcance,
    mission: form.mission.trim(),
    reglas: form.reglas.map((r) => r.trim()).filter(Boolean),
    enabled: form.enabled,
    skill_slugs: form.skillSlugs,
    knowledge_grants: Object.entries(form.knowledgeLevels).map(([area_slug, access_level]) => ({
      area_slug,
      access_level,
    })),
    mcp_grants: buildMcpPayload(form.mcpGrants),
    response_config: {
      mode: form.responseMode,
      sonny_variante: form.sonnyVariante,
      show_trace_in_html: form.showTrace,
      presentation_tools: form.presentationTools,
      lazy_tools: form.lazyTools,
    },
    trigger_config: {
      ...form.triggerExtra,
      mensajeria: {
        ...((form.triggerExtra.mensajeria as Record<string, unknown> | undefined) ?? {}),
        activa: form.busEnabled,
      },
      type: 'event',
      suggestions: splitList(form.suggestionsText, /\n+/).slice(0, 6),
    },
    checkpoint_config: checkpoint,
    llm_deployment: form.llmDeployment.trim() || null,
  } as AgentCreatePayload & AgentUpdatePayload;
}

type Props = {
  mode: 'create' | 'edit';
  agent: Agent | null;
  open: boolean;
  canEdit: boolean;
  onClose: () => void;
  onSaved: (agent: Agent) => void;
  onDeleted?: (slug: string) => void;
};

export function AgentEditor({ mode, agent, open, canEdit, onClose, onSaved, onDeleted }: Props) {
  const isCreate = mode === 'create';
  const { user } = useAuth();
  const isSuperadmin = Boolean(user?.is_superadmin);
  const archived = agent?.status === 'archivado';
  const editable = canEdit && !archived;

  const [tab, setTab] = useState<TabKey>('general');
  const [form, setForm] = useState<FormState>(emptyFormState);
  const [baseline, setBaseline] = useState('');
  const [skillsCatalog, setSkillsCatalog] = useState<SkillBrief[]>([]);
  const [knowledgeAreas, setKnowledgeAreas] = useState<KnowledgeArea[]>([]);
  const [knowledgeAreasFailed, setKnowledgeAreasFailed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [platformMaxTurns, setPlatformMaxTurns] = useState(EXEC_DEFAULT_MAX_TURNS);
  const [platformMaxRounds, setPlatformMaxRounds] = useState(EXEC_FALLBACK_MAX_ROUNDS);
  const [platformDefaultDeployment, setPlatformDefaultDeployment] = useState('');
  const [knownDeployments, setKnownDeployments] = useState<string[]>([...FALLBACK_LLM_DEPLOYMENTS]);
  const [menuAnchor, setMenuAnchor] = useState<HTMLElement | null>(null);
  const [confirmClose, setConfirmClose] = useState(false);
  const [confirm, setConfirm] = useState<null | 'archive' | 'delete'>(null);
  const [patchOpen, setPatchOpen] = useState(false);

  const agentRef = useRef(agent);
  agentRef.current = agent;
  const agentSlug = agent?.slug;

  const resetFrom = useCallback((next: FormState) => {
    setForm(next);
    setBaseline(JSON.stringify(next));
  }, []);

  // Carga inicial: el formulario sale del agente; los catálogos solo enriquecen.
  useEffect(() => {
    if (!open) return;
    const agent = agentRef.current;
    setTab('general');
    setError('');
    setNotice('');
    setKnowledgeAreasFailed(false);
    setLoading(true);
    const initial = !isCreate && agent ? formFromAgent(agent) : emptyFormState();
    resetFrom(initial);

    const core = Promise.all([apiService.listSkills(), apiService.listMcpServers()]).then(([skills, servers]) => {
      setSkillsCatalog(skills);
      const grants = isCreate
        ? grantsFromServers(servers)
        : enrichGrantsWithServerTools(grantsFromAgent(agent as Agent), servers);
      const enriched = { ...initial, mcpGrants: grants };
      resetFrom(enriched);
    });
    const areas = apiService
      .listKnowledgeAreas()
      .then(setKnowledgeAreas)
      .catch(() => {
        setKnowledgeAreas([]);
        setKnowledgeAreasFailed(true);
      });
    const runtime = apiService
      .getPlatformRuntime()
      .then((rt) => {
        if (rt.runs_default_max_turns > 0) setPlatformMaxTurns(rt.runs_default_max_turns);
        if (rt.runs_max_rounds_per_advance > 0) setPlatformMaxRounds(rt.runs_max_rounds_per_advance);
        const platformDep = (rt.azure_openai_deployment || '').trim();
        if (platformDep) setPlatformDefaultDeployment(platformDep);
        const known = (rt.llm_known_deployments ?? []).map((n) => n.trim()).filter(Boolean);
        setKnownDeployments(known.length ? known : [...FALLBACK_LLM_DEPLOYMENTS]);
      })
      .catch(() => undefined);
    Promise.all([core, areas, runtime])
      .catch(() => setError('No se pudo cargar el catálogo de la plataforma.'))
      .finally(() => setLoading(false));
    // Solo al abrir o cambiar de agente: guardar no debe devolver a la pestaña General.
  }, [open, agentSlug, isCreate, resetFrom]);

  const dirty = useMemo(() => baseline !== '' && JSON.stringify(form) !== baseline, [form, baseline]);
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((p) => ({ ...p, [key]: value }));

  // Validación: qué pestaña tiene lo que falta.
  const missing = useMemo(() => {
    const m: Partial<Record<TabKey, string>> = {};
    if (!form.name.trim()) m.general = 'Falta el nombre';
    else if (isCreate && !form.ownerUserId) m.general = 'Falta el responsable';
    if (!form.mission.trim()) m.mision = 'Falta la misión';
    if (!form.reglas.some((r) => r.trim())) m.reglas = 'Añade al menos una regla';
    return m;
  }, [form, isCreate]);

  const save = useCallback(async () => {
    if (!editable || saving) return;
    const firstMissing = (Object.keys(missing) as TabKey[])[0];
    if (firstMissing) {
      setTab(firstMissing);
      setError(missing[firstMissing] ?? 'Faltan datos');
      return;
    }
    setSaving(true);
    setError('');
    const payload = buildPayload(form);
    if (knowledgeAreasFailed && !isCreate) delete (payload as AgentUpdatePayload).knowledge_grants;
    try {
      const saved = isCreate ? await apiService.createAgent(payload) : await apiService.updateAgent(agent!.slug, payload);
      onSaved(saved);
      if (isCreate) {
        onClose();
      } else {
        resetFrom({ ...formFromAgent(saved), mcpGrants: form.mcpGrants });
        setNotice('Cambios guardados');
      }
    } catch (err) {
      setError(errorMessage(err, 'No se pudo guardar el agente.'));
    } finally {
      setSaving(false);
    }
  }, [editable, saving, missing, form, knowledgeAreasFailed, isCreate, agent, onSaved, onClose, resetFrom]);

  // Ctrl/Cmd+S guarda.
  const saveRef = useRef(save);
  saveRef.current = save;
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        void saveRef.current();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  useEffect(() => {
    if (!notice) return;
    const t = setTimeout(() => setNotice(''), 2500);
    return () => clearTimeout(t);
  }, [notice]);

  const requestClose = () => {
    if (saving) return;
    if (dirty && editable) setConfirmClose(true);
    else onClose();
  };

  // ── acciones secundarias (menú ⋯)
  const runAction = async (fn: () => Promise<void>) => {
    setMenuAnchor(null);
    setBusy(true);
    setError('');
    try {
      await fn();
    } catch (err) {
      setError(errorMessage(err, 'No se pudo completar la acción.'));
    } finally {
      setBusy(false);
    }
  };

  if (!open) return null;
  if (!isCreate && !agent) return null;

  const counts: Partial<Record<TabKey, number>> = {
    reglas: form.reglas.filter((r) => r.trim()).length,
    skills: form.skillSlugs.length,
    conocimiento: Object.keys(form.knowledgeLevels).length,
    mcp: activeMcpCount(form.mcpGrants),
  };
  const tabs: Array<{ key: TabKey; label: string; hidden?: boolean }> = [
    { key: 'general', label: 'General' },
    { key: 'mision', label: 'Misión' },
    { key: 'reglas', label: 'Reglas' },
    { key: 'skills', label: 'Skills' },
    { key: 'conocimiento', label: 'Conocimiento' },
    { key: 'mcp', label: 'Herramientas' },
    { key: 'acceso', label: 'Acceso', hidden: isCreate },
    { key: 'ejecucion', label: 'Ejecución' },
    { key: 'presentacion', label: 'Presentación' },
  ];

  return (
    <Dialog
      open={open}
      onClose={requestClose}
      fullScreen
      PaperProps={{ sx: { bgcolor: colors.background.default, backgroundImage: 'none' } }}
    >
      <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
        {/* ── Cabecera */}
        <Box sx={{ borderBottom: `1px solid ${colors.border.subtle}`, flexShrink: 0 }}>
          <Box sx={{ maxWidth: CONTENT_MAX_WIDTH, mx: 'auto', px: { xs: 4, md: 8 }, pt: 6 }}>
            <Stack direction="row" alignItems="flex-start" spacing={3}>
              <Sonny seed={sonnySeedFor(agent?.slug || slugify(form.name), form.sonnyVariante)} size={64} />
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography sx={monoSx}>{isCreate ? 'Nuevo agente' : `Agente · ${agent?.slug}`}</Typography>
                <Typography sx={{ fontSize: '26px', lineHeight: 1.2, mt: 1.5, color: colors.text.primary, wordBreak: 'break-word' }}>
                  {form.name || 'Sin nombre'}
                </Typography>
                {!isCreate && agent && (
                  <Stack direction="row" spacing={1} sx={{ mt: 2 }} flexWrap="wrap" useFlexGap>
                    <TypeChip type={agent.type} />
                    <StatusChip status={agent.status} />
                    {!agent.enabled && !archived && <Chip size="small" label="Pausado" />}
                    <Chip size="small" variant="outlined" label={`Modelo · ${agent.llm_deployment || 'plataforma'}`} />
                  </Stack>
                )}
              </Box>
              <Stack direction="row" spacing={1} alignItems="center" sx={{ flexShrink: 0 }}>
                {!isCreate && (canEdit || isSuperadmin) && (
                  <Tooltip title="Más acciones">
                    <IconButton onClick={(e) => setMenuAnchor(e.currentTarget)} aria-label="Más acciones" disabled={busy}>
                      {busy ? <CircularProgress size={18} /> : <MoreHorizIcon />}
                    </IconButton>
                  </Tooltip>
                )}
                <Tooltip title="Cerrar">
                  <IconButton onClick={requestClose} aria-label="Cerrar">
                    <CloseIcon />
                  </IconButton>
                </Tooltip>
              </Stack>
            </Stack>

            <Tabs
              value={tab}
              onChange={(_, v) => setTab(v)}
              variant="scrollable"
              scrollButtons={false}
              sx={{
                mt: 4,
                mx: -2.5,
                minHeight: 40,
                '& .MuiTab-root': {
                  minHeight: 40,
                  minWidth: 0,
                  px: 2.5,
                  fontFamily: typography.fontFamilyMono,
                  fontSize: '11px',
                  letterSpacing: '0.08em',
                  textTransform: 'uppercase',
                  color: colors.text.secondary,
                },
                '& .Mui-selected': { color: `${colors.text.primary} !important` },
                '& .MuiTabs-indicator': { backgroundColor: colors.text.primary, height: 2 },
              }}
            >
              {tabs
                .filter((t) => !t.hidden)
                .map((t) => (
                  <Tab
                    key={t.key}
                    value={t.key}
                    label={
                      <Badge
                        color="error"
                        variant="dot"
                        invisible={!missing[t.key]}
                        sx={{ '& .MuiBadge-dot': { right: -6, top: 2 } }}
                      >
                        <span>
                          {t.label}
                          {counts[t.key] !== undefined ? ` · ${counts[t.key]}` : ''}
                        </span>
                      </Badge>
                    }
                  />
                ))}
            </Tabs>
          </Box>
        </Box>

        {/* ── Contenido */}
        <Box sx={{ flex: 1, overflowY: 'auto' }}>
          <Box sx={{ maxWidth: CONTENT_MAX_WIDTH, mx: 'auto', px: { xs: 4, md: 8 }, py: 8 }}>
            {archived && (
              <Alert severity="info" sx={{ mb: 5 }}>
                Agente archivado: no aparece en la bandeja. Restáuralo desde «⋯» para editarlo.
              </Alert>
            )}
            {error && (
              <Alert severity="error" sx={{ mb: 5 }} onClose={() => setError('')}>
                {error}
              </Alert>
            )}
            {loading && (
              <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
                <CircularProgress size={24} />
              </Box>
            )}

            {tab === 'general' && (
              <GeneralTab
                form={form}
                set={set}
                editable={editable}
                isCreate={isCreate}
                knownDeployments={knownDeployments}
                platformDefaultDeployment={platformDefaultDeployment}
                slug={agent?.slug || slugify(form.name)}
              />
            )}
            {tab === 'mision' && <MisionTab form={form} set={set} editable={editable} />}
            {tab === 'reglas' && <ReglasTab reglas={form.reglas} onChange={(r) => set('reglas', r)} editable={editable} />}
            {tab === 'skills' && (
              <SkillsTab catalog={skillsCatalog} selected={form.skillSlugs} onChange={(s) => set('skillSlugs', s)} editable={editable} />
            )}
            {tab === 'conocimiento' && (
              <ConocimientoTab
                areas={knowledgeAreas}
                failed={knowledgeAreasFailed}
                levels={form.knowledgeLevels}
                onChange={(l) => set('knowledgeLevels', l)}
                editable={editable}
              />
            )}
            {tab === 'mcp' && (
              <Section
                title="Herramientas"
                hint="Por conector: sin acceso, todas las de lectura o selección personalizada. Escritura interna y efecto externo se conceden tool a tool."
              >
                <AgentMcpGrantEditor
                  grants={form.mcpGrants}
                  readOnly={!editable}
                  onChange={editable ? (g) => set('mcpGrants', g) : undefined}
                />
              </Section>
            )}
            {tab === 'acceso' && agent && (
              <Section
                title="Quién puede usarlo"
                hint="Roles o usuarios con permiso de uso o de edición. Este apartado se guarda al momento, sin pasar por «Guardar»."
              >
                <AgentAccessEditor slug={agent.slug} canEdit={editable} />
              </Section>
            )}
            {tab === 'ejecucion' && (
              <EjecucionTab
                form={form}
                set={set}
                editable={editable}
                platformMaxTurns={platformMaxTurns}
                platformMaxRounds={platformMaxRounds}
              />
            )}
            {tab === 'presentacion' && <PresentacionTab form={form} set={set} editable={editable} />}
          </Box>
        </Box>

        {/* ── Pie de acciones */}
        {editable && (
          <Box sx={{ borderTop: `1px solid ${colors.border.subtle}`, bgcolor: colors.background.paper, flexShrink: 0 }}>
            <Stack
              direction="row"
              alignItems="center"
              spacing={2}
              sx={{ maxWidth: CONTENT_MAX_WIDTH, mx: 'auto', px: { xs: 4, md: 8 }, py: 3 }}
            >
              <FormControlLabel
                sx={{ m: 0 }}
                control={<Switch checked={form.enabled} onChange={(_, v) => set('enabled', v)} />}
                label={<Typography sx={{ fontSize: '14px' }}>Activo en bandeja</Typography>}
              />
              <Box sx={{ flex: 1 }} />
              <Typography sx={{ ...monoSx, color: dirty ? colors.warning.main : colors.text.secondary }}>
                {notice || (dirty ? 'Cambios sin guardar' : isCreate ? '' : 'Todo guardado')}
              </Typography>
              {dirty && !isCreate && (
                <CorporateButton colorVariant="cancel" onClick={() => resetFrom(JSON.parse(baseline))} disabled={saving}>
                  Descartar
                </CorporateButton>
              )}
              {isCreate && (
                <CorporateButton colorVariant="cancel" onClick={requestClose} disabled={saving}>
                  Cancelar
                </CorporateButton>
              )}
              <Tooltip title="Ctrl+S">
                <span>
                  <CorporateButton colorVariant="primary" onClick={() => void save()} loading={saving} disabled={!isCreate && !dirty}>
                    {isCreate ? 'Crear agente' : 'Guardar cambios'}
                  </CorporateButton>
                </span>
              </Tooltip>
            </Stack>
          </Box>
        )}
      </Box>

      {/* ── Menú de acciones secundarias */}
      {agent && (
        <Menu anchorEl={menuAnchor} open={Boolean(menuAnchor)} onClose={() => setMenuAnchor(null)}>
          {canEdit && (
            <MenuItem
              onClick={() =>
                void runAction(async () => {
                  const copy = await apiService.duplicateAgent(agent.slug);
                  onSaved(copy);
                  setNotice(`Duplicado como «${copy.name}»`);
                })
              }
            >
              <ListItemIcon>
                <ContentCopyOutlinedIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText>Duplicar</ListItemText>
            </MenuItem>
          )}
          {isSuperadmin && (
            <MenuItem onClick={() => void runAction(() => apiService.downloadAgentBundle(agent.slug))}>
              <ListItemIcon>
                <DownloadOutlinedIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText primary="Exportar .txt" secondary="Agente, skills y conocimiento para revisar" />
            </MenuItem>
          )}
          {isSuperadmin && !archived && (
            <MenuItem
              onClick={() => {
                setMenuAnchor(null);
                setPatchOpen(true);
              }}
            >
              <ListItemIcon>
                <UploadFileOutlinedIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText primary="Aplicar parche" secondary="CWP_AGENT_PATCH en JSON" />
            </MenuItem>
          )}
          {canEdit && <Divider />}
          {canEdit && !archived && (
            <MenuItem
              onClick={() => {
                setMenuAnchor(null);
                setConfirm('archive');
              }}
            >
              <ListItemIcon>
                <ArchiveOutlinedIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText>Archivar</ListItemText>
            </MenuItem>
          )}
          {canEdit && archived && (
            <MenuItem onClick={() => void runAction(async () => onSaved(await apiService.restoreAgent(agent.slug)))}>
              <ListItemIcon>
                <UnarchiveOutlinedIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText>Restaurar</ListItemText>
            </MenuItem>
          )}
          {canEdit && (
            <MenuItem
              onClick={() => {
                setMenuAnchor(null);
                setConfirm('delete');
              }}
              sx={{ color: colors.accent.light }}
            >
              <ListItemIcon sx={{ color: 'inherit' }}>
                <DeleteOutlineIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText>Eliminar de forma permanente</ListItemText>
            </MenuItem>
          )}
        </Menu>
      )}

      <FormDiscardConfirmDialog
        open={confirmClose}
        onCancel={() => setConfirmClose(false)}
        onConfirm={() => {
          setConfirmClose(false);
          onClose();
        }}
      />

      {agent && (
        <>
          <CorporateConfirmDialog
            open={confirm === 'archive'}
            onClose={() => setConfirm(null)}
            title="Archivar agente"
            intent="discard"
            confirmColor="primary"
            confirmLabel="Archivar"
            loading={busy}
            onConfirm={() =>
              void runAction(async () => {
                onSaved(await apiService.archiveAgent(agent.slug));
                setConfirm(null);
              })
            }
          >
            ¿Archivar «{agent.name}»? Deja de aparecer en la bandeja. Ciclos y conversaciones se conservan y podrás restaurarlo.
          </CorporateConfirmDialog>
          <CorporateConfirmDialog
            open={confirm === 'delete'}
            onClose={() => setConfirm(null)}
            title="Eliminar de forma permanente"
            intent="delete"
            confirmLabel="Eliminar"
            loading={busy}
            hint="Se pierden conversaciones e historial de ciclos. No se puede deshacer."
            onConfirm={() =>
              void runAction(async () => {
                await apiService.deleteAgent(agent.slug);
                setConfirm(null);
                onDeleted?.(agent.slug);
                onClose();
              })
            }
          >
            ¿Eliminar «{agent.name}»?
          </CorporateConfirmDialog>
          <AgentBundlePatchDialog
            slug={agent.slug}
            open={patchOpen}
            onClose={() => setPatchOpen(false)}
            onApplied={async () => {
              try {
                const updated = await apiService.getAgent(agent.slug);
                onSaved(updated);
                resetFrom({ ...formFromAgent(updated), mcpGrants: grantsFromAgent(updated) });
              } catch {
                setError('El parche se aplicó, pero no se pudo recargar la ficha.');
              }
            }}
          />
        </>
      )}
    </Dialog>
  );
}

// ─────────────────────────── piezas ───────────────────────────

const monoSx = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '11px',
  letterSpacing: '0.08em',
  textTransform: 'uppercase' as const,
  color: colors.text.secondary,
};

function Section({
  title,
  hint,
  aside,
  children,
}: {
  title: string;
  hint?: React.ReactNode;
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <Box sx={{ mb: 8 }}>
      <Stack direction="row" alignItems="flex-end" spacing={3} sx={{ mb: 4 }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography sx={{ fontSize: '18px', color: colors.text.primary }}>{title}</Typography>
          {hint && (
            <Typography sx={{ fontSize: '13px', color: colors.text.secondary, mt: 1, maxWidth: 760, lineHeight: 1.5 }}>{hint}</Typography>
          )}
        </Box>
        {aside}
      </Stack>
      {children}
    </Box>
  );
}

type SetFn = <K extends keyof FormState>(key: K, value: FormState[K]) => void;

function Field(props: React.ComponentProps<typeof TextField>) {
  return <TextField size="small" fullWidth InputLabelProps={{ shrink: true }} {...props} />;
}

function GeneralTab({
  form,
  set,
  editable,
  isCreate,
  knownDeployments,
  platformDefaultDeployment,
  slug,
}: {
  form: FormState;
  set: SetFn;
  editable: boolean;
  isCreate: boolean;
  knownDeployments: string[];
  platformDefaultDeployment: string;
  slug: string;
}) {
  const custom = form.llmCustomMode || (Boolean(form.llmDeployment) && !knownDeployments.includes(form.llmDeployment));
  const llmValue = custom ? LLM_CUSTOM : form.llmDeployment || LLM_PLATFORM;
  return (
    <>
      <Section title="Identidad" hint="Nombre visible, icono y persona responsable del agente.">
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '96px 1fr' }, gap: 4 }}>
          <Field label="Icono" value={form.icon} onChange={(e) => set('icon', e.target.value)} disabled={!editable} />
          <Field label="Nombre" value={form.name} onChange={(e) => set('name', e.target.value)} disabled={!editable} autoFocus={isCreate} />
        </Box>
        <Box sx={{ mt: 4 }}>
          <ResponsiblePicker
            userId={form.ownerUserId}
            displayLabel={form.ownerLabel}
            onUserIdChange={(ownerUserId) => set('ownerUserId', ownerUserId)}
            label="Responsable"
            required={isCreate}
          />
          {!isCreate && !form.ownerUserId && (
            <Typography sx={{ fontSize: '12px', color: colors.warning.main, mt: 1 }}>
              Sin usuario responsable en CWP{form.ownerLabel ? ` (figura «${form.ownerLabel}»)` : ''}. Asigna uno cuando esa persona tenga cuenta.
            </Typography>
          )}
        </Box>
      </Section>

      <Section title="Sonny" hint="Su avatar de matriz de puntos. Sale del identificador del agente y reacciona a lo que hace en el chat, en Mi inbox y en el mapa de procesos.">
        <SonnyCard
          slug={slug}
          variante={form.sonnyVariante}
          onChange={(v) => set('sonnyVariante', v)}
          editable={editable}
        />
      </Section>
      <Section title="Modelo de IA" hint="Chat y ciclos de este agente usarán este modelo. El predeterminado es el de Ajustes.">
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 4 }}>
          <Field
            select
            label="Modelo"
            value={llmValue}
            disabled={!editable}
            onChange={(e) => {
              const v = String(e.target.value);
              if (v === LLM_PLATFORM) set('llmDeployment', '');
              if (v === LLM_CUSTOM) set('llmCustomMode', true);
              else set('llmCustomMode', false);
              if (v !== LLM_PLATFORM && v !== LLM_CUSTOM) set('llmDeployment', v);
            }}
          >
            <MenuItem value={LLM_PLATFORM}>Predeterminado de plataforma{platformDefaultDeployment ? ` (${platformDefaultDeployment})` : ''}</MenuItem>
            {knownDeployments.map((n) => (
              <MenuItem key={n} value={n}>
                {n}
              </MenuItem>
            ))}
            <MenuItem value={LLM_CUSTOM}>Otro modelo (nombre exacto)</MenuItem>
          </Field>
          {custom && (
            <Field
              label="Nombre del modelo"
              value={form.llmDeployment}
              onChange={(e) => set('llmDeployment', e.target.value)}
              disabled={!editable}
              helperText="Tal como aparece en «ollama list»."
            />
          )}
        </Box>
      </Section>

      <Section title="Alcance y sugerencias">
        <Stack direction="row" spacing={1} sx={{ mb: 4 }}>
          {ALCANCE_OPTIONS.map((opt) => {
            const on = form.alcance.includes(opt);
            return (
              <Chip
                key={opt}
                label={opt}
                clickable={editable}
                variant={on ? 'filled' : 'outlined'}
                color={on ? 'primary' : 'default'}
                onClick={
                  editable
                    ? () => set('alcance', on ? form.alcance.filter((a) => a !== opt) : [...form.alcance, opt])
                    : undefined
                }
              />
            );
          })}
          {form.alcance
            .filter((a) => !ALCANCE_OPTIONS.includes(a))
            .map((a) => (
              <Chip key={a} label={a} variant="outlined" onDelete={editable ? () => set('alcance', form.alcance.filter((x) => x !== a)) : undefined} />
            ))}
        </Stack>
        <Typography sx={{ ...monoSx, mb: 1.5 }}>Sugerencias de chat</Typography>
        <Box
          component={TextareaAutosize}
          minRows={3}
          value={form.suggestionsText}
          disabled={!editable}
          onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => set('suggestionsText', e.target.value)}
          placeholder={'¿Qué piezas hay en curso?\nPrepara el brief de la semana'}
          sx={ruleTextSx}
        />
        <Typography sx={{ fontSize: '12px', color: colors.text.secondary, mt: 1 }}>
          Una por línea (máximo 6). Aparecen como atajos al abrir el chat.
        </Typography>
      </Section>
    </>
  );
}

function textStats(text: string) {
  const chars = text.length;
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  const tokens = Math.round(chars / 3.6);
  return `${chars.toLocaleString('es-ES')} caracteres · ${words.toLocaleString('es-ES')} palabras · ~${tokens.toLocaleString('es-ES')} tokens`;
}

function MisionTab({ form, set, editable }: { form: FormState; set: SetFn; editable: boolean }) {
  return (
    <Section
      title="Misión e instrucciones"
      hint="Qué debe lograr el agente y cómo debe comportarse. Es la parte principal de su system prompt."
      aside={<Typography sx={monoSx}>{textStats(form.mission)}</Typography>}
    >
      <Box
        component="textarea"
        value={form.mission}
        onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => set('mission', e.target.value)}
        disabled={!editable}
        placeholder="Describe el propósito del agente…"
        spellCheck={false}
        sx={longTextSx}
      />
    </Section>
  );
}

const textAreaBase = {
  display: 'block',
  width: '100%',
  boxSizing: 'border-box' as const,
  bgcolor: colors.background.paper,
  color: colors.text.primary,
  border: `1px solid ${colors.border.strong}`,
  borderRadius: '10px',
  outline: 'none',
  resize: 'vertical' as const,
  '&:focus': { borderColor: colors.text.secondary },
  '&:disabled': { color: colors.text.secondary },
  '&::placeholder': { color: colors.text.disabled },
};

const longTextSx = {
  ...textAreaBase,
  fontFamily: typography.fontFamilyMono,
  fontSize: '13px',
  lineHeight: 1.7,
  p: '20px 24px',
  height: 'max(360px, calc(100vh - 400px))',
};

const ruleTextSx = {
  ...textAreaBase,
  fontFamily: typography.fontFamily,
  fontSize: '14px',
  lineHeight: 1.55,
  p: '9px 14px',
  resize: 'none' as const,
};

function ReglasTab({ reglas, onChange, editable }: { reglas: string[]; onChange: (r: string[]) => void; editable: boolean }) {
  const [focusIndex, setFocusIndex] = useState(-1);
  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= reglas.length) return;
    const next = [...reglas];
    [next[i], next[j]] = [next[j], next[i]];
    onChange(next);
  };
  return (
    <Section
      title="Reglas operativas"
      hint="Se aplican en cada respuesta y cada ciclo. Una regla por fila; el orden se respeta en el prompt."
      aside={
        editable ? (
          <CorporateButton
            size="small"
            variant="outlined"
            onClick={() => {
              setFocusIndex(reglas.length);
              onChange([...reglas, '']);
            }}
          >
            Añadir regla
          </CorporateButton>
        ) : undefined
      }
    >
      {reglas.length === 0 && <Typography sx={{ fontSize: '14px', color: colors.text.secondary }}>Sin reglas todavía.</Typography>}
      <Stack spacing={0}>
        {reglas.map((r, i) => (
          <Stack
            key={i}
            direction="row"
            spacing={2}
            alignItems="flex-start"
            sx={{ py: 2.5, borderTop: i ? `1px solid ${colors.border.subtle}` : 'none' }}
          >
            <Typography sx={{ ...monoSx, pt: '12px', width: 28, flexShrink: 0 }}>{String(i + 1).padStart(2, '0')}</Typography>
            <Box
              component={TextareaAutosize}
              minRows={1}
              value={r}
              disabled={!editable}
              autoFocus={i === focusIndex}
              onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => onChange(reglas.map((x, j) => (j === i ? e.target.value : x)))}
              placeholder="Escribe la regla…"
              sx={ruleTextSx}
            />
            {editable && (
              <Stack direction="row" sx={{ flexShrink: 0, pt: '2px' }}>
                <IconButton size="small" onClick={() => move(i, -1)} disabled={i === 0} aria-label="Subir">
                  <ArrowUpwardIcon fontSize="small" />
                </IconButton>
                <IconButton size="small" onClick={() => move(i, 1)} disabled={i === reglas.length - 1} aria-label="Bajar">
                  <ArrowDownwardIcon fontSize="small" />
                </IconButton>
                <IconButton size="small" onClick={() => onChange(reglas.filter((_, j) => j !== i))} aria-label="Quitar">
                  <CloseIcon fontSize="small" />
                </IconButton>
              </Stack>
            )}
          </Stack>
        ))}
      </Stack>
    </Section>
  );
}

function SkillsTab({
  catalog,
  selected,
  onChange,
  editable,
}: {
  catalog: SkillBrief[];
  selected: string[];
  onChange: (s: string[]) => void;
  editable: boolean;
}) {
  const [q, setQ] = useState('');
  const [onlySelected, setOnlySelected] = useState(false);
  const filtered = catalog.filter((s) => {
    if (onlySelected && !selected.includes(s.slug)) return false;
    if (!q.trim()) return true;
    const hay = `${s.name} ${s.slug} ${s.summary ?? ''} ${s.area_name ?? ''}`.toLowerCase();
    return hay.includes(q.trim().toLowerCase());
  });
  const groups = new Map<string, SkillBrief[]>();
  for (const s of filtered) {
    const g = s.area_name || s.area_path || 'Sin área';
    groups.set(g, [...(groups.get(g) ?? []), s]);
  }
  const unpublished = (st: string) => st !== 'publicado' && st !== 'prototipo';
  return (
    <Section
      title="Skills"
      hint="Capacidades que entran en el system prompt. Solo las publicadas se usan en ejecución."
      aside={<Typography sx={monoSx}>{selected.length} de {catalog.length}</Typography>}
    >
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={3} alignItems={{ sm: 'center' }} sx={{ mb: 4 }}>
        <TextField
          size="small"
          placeholder="Buscar skill…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          sx={{ flex: 1 }}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <SearchIcon fontSize="small" />
              </InputAdornment>
            ),
          }}
        />
        <FormControlLabel
          sx={{ m: 0 }}
          control={<Switch checked={onlySelected} onChange={(_, v) => setOnlySelected(v)} />}
          label={<Typography sx={{ fontSize: '14px' }}>Solo las asignadas</Typography>}
        />
      </Stack>
      {[...groups.entries()].map(([group, items]) => (
        <Box key={group} sx={{ mb: 5 }}>
          <Typography sx={{ ...monoSx, mb: 2 }}>{group}</Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 2 }}>
            {items.map((s) => {
              const on = selected.includes(s.slug);
              return (
                <Box
                  key={s.slug}
                  onClick={editable ? () => onChange(on ? selected.filter((x) => x !== s.slug) : [...selected, s.slug]) : undefined}
                  sx={{
                    display: 'flex',
                    gap: 2,
                    p: 3,
                    borderRadius: '10px',
                    border: `1px solid ${on ? colors.text.secondary : colors.border.subtle}`,
                    bgcolor: on ? colors.background.secondary : 'transparent',
                    cursor: editable ? 'pointer' : 'default',
                    '&:hover': editable ? { borderColor: colors.text.secondary } : undefined,
                  }}
                >
                  <Checkbox checked={on} disabled={!editable} size="small" sx={{ p: 0, mt: '2px' }} tabIndex={-1} />
                  <Box sx={{ minWidth: 0 }}>
                    <Typography sx={{ fontSize: '14px', color: colors.text.primary }}>
                      {s.name}
                      {unpublished(s.status) && (
                        <Typography component="span" sx={{ ...monoSx, fontSize: '10px', color: colors.warning.main, ml: 1 }}>
                          {s.status}
                        </Typography>
                      )}
                    </Typography>
                    {s.summary && (
                      <Typography sx={{ fontSize: '12px', color: colors.text.secondary, mt: 0.5, lineHeight: 1.45 }}>{s.summary}</Typography>
                    )}
                  </Box>
                </Box>
              );
            })}
          </Box>
        </Box>
      ))}
      {filtered.length === 0 && <Typography sx={{ fontSize: '14px', color: colors.text.secondary }}>Ninguna skill coincide.</Typography>}
    </Section>
  );
}

function ConocimientoTab({
  areas,
  failed,
  levels,
  onChange,
  editable,
}: {
  areas: KnowledgeArea[];
  failed: boolean;
  levels: Record<string, KnowledgeAccessLevel>;
  onChange: (l: Record<string, KnowledgeAccessLevel>) => void;
  editable: boolean;
}) {
  const setLevel = (slug: string, level: KnowledgeAccessLevel) => {
    const next = { ...levels };
    if (level === 'none') delete next[slug];
    else next[slug] = level;
    onChange(next);
  };
  return (
    <Section title="Áreas de conocimiento" hint="Lo que el agente puede consultar con sus herramientas de conocimiento. Escritura permite mantener el área.">
      {failed ? (
        <Typography sx={{ fontSize: '14px', color: colors.text.secondary }}>
          No se han podido cargar las áreas. Los accesos actuales se conservarán al guardar.
        </Typography>
      ) : areas.length === 0 ? (
        <Typography sx={{ fontSize: '14px', color: colors.text.secondary }}>No hay áreas. Créalas en Conocimiento.</Typography>
      ) : (
        <Stack>
          {areas.map((a, i) => (
            <Stack
              key={a.slug}
              direction="row"
              alignItems="center"
              spacing={3}
              sx={{ py: 3, borderTop: i ? `1px solid ${colors.border.subtle}` : 'none' }}
            >
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography sx={{ fontSize: '14px', color: colors.text.primary }}>{a.name}</Typography>
                <Typography sx={{ ...monoSx, fontSize: '10px', textTransform: 'none', letterSpacing: 0 }}>{a.path_prefix}</Typography>
              </Box>
              <TextField
                select
                size="small"
                value={levels[a.slug] ?? 'none'}
                disabled={!editable}
                onChange={(e) => setLevel(a.slug, e.target.value as KnowledgeAccessLevel)}
                sx={{ width: 160, flexShrink: 0 }}
              >
                <MenuItem value="none">Sin acceso</MenuItem>
                <MenuItem value="read">Lectura</MenuItem>
                <MenuItem value="write">Escritura</MenuItem>
              </TextField>
            </Stack>
          ))}
        </Stack>
      )}
    </Section>
  );
}

function EjecucionTab({
  form,
  set,
  editable,
  platformMaxTurns,
  platformMaxRounds,
}: {
  form: FormState;
  set: SetFn;
  editable: boolean;
  platformMaxTurns: number;
  platformMaxRounds: number;
}) {
  return (
    <>
    <Section
      title="Mensajería entre agentes"
      hint="El agente puede dejar mensajes a otros agentes o canales (enviar_mensaje) y leer el tablón. Siempre puede avisar a personas en su bandeja. El tráfico se supervisa en Supervisión → Mensajería."
    >
      <FormControlLabel
        sx={{ m: 0, mb: 5 }}
        control={<Switch checked={form.busEnabled} onChange={(_, v) => set('busEnabled', v)} disabled={!editable} />}
        label={<Typography sx={{ fontSize: '14px' }}>Puede escribir y recibir mensajes de otros agentes</Typography>}
      />
    </Section>
    <Section
      title="Modo ejecución (ciclos)"
      hint="Permite lanzar ciclos autónomos: el agente sigue su proceso y para a pedir datos, aprobaciones o esperas."
    >
      <FormControlLabel
        sx={{ m: 0, mb: 5 }}
        control={<Switch checked={form.execEnabled} onChange={(_, v) => set('execEnabled', v)} disabled={!editable} />}
        label={<Typography sx={{ fontSize: '14px' }}>Agente ejecutable (botón «Lanzar ciclo» en la bandeja)</Typography>}
      />
      {form.execEnabled && (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 4 }}>
          <Field
            type="number"
            label="Presupuesto de turnos"
            value={form.execMaxTurns}
            onChange={(e) => set('execMaxTurns', e.target.value)}
            disabled={!editable}
            helperText={`Llamadas al modelo por ciclo antes de escalar (por defecto ${platformMaxTurns}).`}
          />
          <Field
            type="number"
            label="Rondas por avance"
            value={form.execMaxRounds}
            onChange={(e) => set('execMaxRounds', e.target.value)}
            disabled={!editable}
            placeholder={String(platformMaxRounds)}
            helperText={`Vacío = lo de Ajustes (${platformMaxRounds}).`}
          />
          <Field
            multiline
            minRows={3}
            label="Aprobadores por defecto"
            value={form.execApproversText}
            onChange={(e) => set('execApproversText', e.target.value)}
            disabled={!editable}
            helperText="Uno por línea (clave de usuario)."
          />
          <Field
            label="Claves obligatorias para cerrar"
            value={form.execFinishRequiresText}
            onChange={(e) => set('execFinishRequiresText', e.target.value)}
            disabled={!editable}
            placeholder="carga_verificada, reservados_ok"
            helperText="Separadas por comas. Sin ellas el motor no deja finalizar."
          />
          <Box sx={{ gridColumn: { md: '1 / -1' } }}>
            <Field
              multiline
              minRows={3}
              label="Paradas obligatorias por tool"
              value={form.execPreconditionsText}
              onChange={(e) => set('execPreconditionsText', e.target.value)}
              disabled={!editable}
              placeholder="generar_tubo: fecha_confirmada, reservados_ok"
              helperText="Una línea por tool: «tool: clave1, clave2». El motor rechaza la llamada si faltan esas claves en el contexto del ciclo."
            />
          </Box>
        </Box>
      )}
    </Section>
    <Section
      title="Resolución perezosa de tools"
      hint="Si está activa, el agente no recibe los schemas de todos sus conectores en cada consulta: descubre las tools que necesita con buscar_tools. Útil cuando tiene muchos conectores (Mini-yo la lleva por defecto). Si está desactivada, el comportamiento es el de siempre salvo que supere las 60 tools, que se activa automáticamente."
    >
      <FormControlLabel
        sx={{ m: 0, mb: 5 }}
        control={<Switch checked={form.lazyTools} onChange={(_, v) => set('lazyTools', v)} disabled={!editable} />}
        label={<Typography sx={{ fontSize: '14px' }}>Descubrir tools con buscar_tools en vez de cargarlas todas</Typography>}
      />
    </Section>
    </>
  );
}

function PresentacionTab({ form, set, editable }: { form: FormState; set: SetFn; editable: boolean }) {
  return (
    <Section title="Presentación de respuestas" hint="Modo híbrido: prosa del modelo más tarjetas generadas desde los datos de las tools.">
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 4, mb: 5 }}>
        <Field
          select
          label="Modo"
          value={form.responseMode}
          disabled={!editable}
          onChange={(e) => set('responseMode', e.target.value as FormState['responseMode'])}
        >
          {PRESENTATION_MODES.map((m) => (
            <MenuItem key={m.value} value={m.value}>
              {m.label}
            </MenuItem>
          ))}
        </Field>
        <FormControlLabel
          sx={{ m: 0 }}
          control={<Switch checked={form.showTrace} onChange={(_, v) => set('showTrace', v)} disabled={!editable} />}
          label={<Typography sx={{ fontSize: '14px' }}>Mostrar traza MCP bajo la respuesta</Typography>}
        />
      </Box>
      <Typography sx={{ ...monoSx, mb: 2 }}>Tools con tarjeta visual</Typography>
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr 1fr' }, gap: 1 }}>
        {PRESENTATION_TOOL_OPTIONS.map((tool) => (
          <FormControlLabel
            key={tool}
            sx={{ m: 0 }}
            control={
              <Checkbox
                size="small"
                checked={form.presentationTools.includes(tool)}
                disabled={!editable}
                onChange={(_, checked) =>
                  set(
                    'presentationTools',
                    checked ? [...form.presentationTools, tool] : form.presentationTools.filter((t) => t !== tool),
                  )
                }
              />
            }
            label={<Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '12px' }}>{tool}</Typography>}
          />
        ))}
      </Box>
    </Section>
  );
}
