import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Divider,
  Drawer,
  FormControlLabel,
  IconButton,
  Paper,
  Switch,
  Tooltip,
  Typography,
} from '@mui/material';
import EditIcon from '@mui/icons-material/Edit';
import CloseIcon from '@mui/icons-material/Close';
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined';
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined';
import ArchiveOutlinedIcon from '@mui/icons-material/ArchiveOutlined';
import UnarchiveOutlinedIcon from '@mui/icons-material/UnarchiveOutlined';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import { apiService } from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { Agent } from '../../types/platform';
import { StatusChip, TypeChip } from '../../components/StatusChip';
import {
  CorporateButton,
  CorporateCallout,
  SectionTitle,
} from '../../components/ui';
import { cwpTokens } from '../../constants/nav';
import { formatAgentTrigger } from '../../utils/agentUtils';
import { PlatformEntityChip } from '../../components/platform/PlatformEntityChip';
import { AgentWizard } from './AgentEditWizard';
import { AgentBundlePatchDialog } from './AgentBundlePatchDialog';
import { AgentMcpGrantEditor } from './AgentMcpGrantEditor';
import { AgentAccessEditor } from './AgentAccessEditor';
import {
  activeMcpCount,
  buildMcpPayload,
  grantsFromAgent,
  McpGrantDraft,
} from './agentMcpGrants';

import { colors, typeScale } from '../../theme/designTokens';

type Props = {
  agent: Agent | null;
  open: boolean;
  canEdit: boolean;
  skillNames?: Record<string, string>;
  onClose: () => void;
  onSaved: (agent: Agent) => void;
  onDeleted?: (slug: string) => void;
};

export function AgentDetailDrawer({
  agent,
  open,
  canEdit,
  skillNames = {},
  onClose,
  onSaved,
  onDeleted,
}: Props) {
  const { user } = useAuth();
  const isSuperadmin = Boolean(user?.is_superadmin);
  const [mcpGrants, setMcpGrants] = useState<McpGrantDraft[]>([]);
  const [savingMcp, setSavingMcp] = useState<string | null>(null);
  const [savingEnabled, setSavingEnabled] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [patchOpen, setPatchOpen] = useState(false);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [archiveOpen, setArchiveOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!agent) return;
    setMcpGrants(grantsFromAgent(agent));
    setError('');
    setWizardOpen(false);
    setPatchOpen(false);
    setArchiveOpen(false);
    setDeleteOpen(false);
  }, [agent]);

  const authorizedMcpCount = useMemo(() => activeMcpCount(mcpGrants), [mcpGrants]);

  const persistMcpGrants = async (next: McpGrantDraft[]) => {
    if (!agent || !canEdit || agent.status === 'archivado') return;
    const previous = mcpGrants;
    setMcpGrants(next);
    setSavingMcp('all');
    setError('');
    try {
      const updated = await apiService.updateAgent(agent.slug, { mcp_grants: buildMcpPayload(next) });
      onSaved(updated);
      setMcpGrants(grantsFromAgent(updated));
    } catch (err: unknown) {
      setMcpGrants(previous);
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : 'No se pudo actualizar el acceso MCP.');
    } finally {
      setSavingMcp(null);
    }
  };

  const handleEnabledToggle = async (enabled: boolean) => {
    if (!agent || !canEdit || agent.status === 'archivado') return;
    setSavingEnabled(true);
    setError('');
    try {
      const updated = await apiService.updateAgent(agent.slug, { enabled });
      onSaved(updated);
    } catch {
      setError('No se pudo cambiar el estado del agente.');
    } finally {
      setSavingEnabled(false);
    }
  };

  const handleArchive = async () => {
    if (!agent || !canEdit) return;
    setArchiving(true);
    setError('');
    try {
      const updated = await apiService.archiveAgent(agent.slug);
      onSaved(updated);
      setArchiveOpen(false);
    } catch {
      setError('No se pudo archivar el agente.');
      setArchiveOpen(false);
    } finally {
      setArchiving(false);
    }
  };

  const handleRestore = async () => {
    if (!agent || !canEdit) return;
    setArchiving(true);
    setError('');
    try {
      onSaved(await apiService.restoreAgent(agent.slug));
    } catch {
      setError('No se pudo restaurar el agente.');
    } finally {
      setArchiving(false);
    }
  };

  const handleDelete = async () => {
    if (!agent || !canEdit) return;
    setDeleting(true);
    setError('');
    try {
      await apiService.deleteAgent(agent.slug);
      onDeleted?.(agent.slug);
      setDeleteOpen(false);
      onClose();
    } catch (err: unknown) {
      const status = (err as { response?: { status?: number; data?: { detail?: string } } })?.response
        ?.status;
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      if (status === 409) {
        setError(
          typeof detail === 'string'
            ? detail
            : 'No se puede eliminar: el agente tiene un ciclo ejecutándose ahora mismo. Espera a que termine o aborta ese ciclo y vuelve a intentarlo.',
        );
      } else {
        setError('No se pudo eliminar el agente.');
      }
      setDeleteOpen(false);
    } finally {
      setDeleting(false);
    }
  };

  const handleWizardSaved = (updated: Agent) => {
    onSaved(updated);
    setMcpGrants(grantsFromAgent(updated));
  };

  const handleExportBundle = async () => {
    if (!agent || !isSuperadmin) return;
    setExporting(true);
    setError('');
    try {
      await apiService.downloadAgentBundle(agent.slug);
    } catch {
      setError('No se pudo descargar la configuración del agente.');
    } finally {
      setExporting(false);
    }
  };

  if (!agent) return null;

  const archived = agent.status === 'archivado';
  const canMutate = canEdit && !archived;
  const displayEnabled = agent.enabled;

  return (
    <>
      <Drawer
        anchor="right"
        open={open && !wizardOpen && !patchOpen}
        onClose={onClose}
        ModalProps={{ keepMounted: true }}
        PaperProps={{
          sx: {
            width: { xs: '100vw', sm: 560, md: 620 },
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
            borderBottom: `1px solid ${cwpTokens.gray}`,
            display: 'flex',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 1,
            flexShrink: 0,
          }}
        >
          <Box sx={{ minWidth: 0, flex: 1, pr: 1 }}>
            <Typography
              sx={{
                fontSize: typeScale.title,
                fontWeight: 700,
                color: cwpTokens.blue,
                lineHeight: 1.35,
                wordBreak: 'break-word',
              }}
            >
              {agent.icon} {agent.name}
            </Typography>
            <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', mt: 1 }}>
              <TypeChip type={agent.type} />
              <StatusChip status={agent.status} />
              {!displayEnabled && !archived && <Chip size="small" label="Pausado" />}
              <Chip
                size="small"
                variant="outlined"
                label={
                  agent.llm_deployment
                    ? `Modelo: ${agent.llm_deployment}`
                    : 'Modelo: predeterminado'
                }
              />
            </Box>
          </Box>
          <Box sx={{ display: 'flex', gap: 0.5, flexShrink: 0, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
            {isSuperadmin && (
              <>
                <Tooltip title="Descarga un .txt con agente, skills y knowledge para revisarlo o pedir cambios">
                  <span>
                    <CorporateButton
                      size="small"
                      variant="outlined"
                      startIcon={<DownloadOutlinedIcon />}
                      loading={exporting}
                      onClick={() => void handleExportBundle()}
                    >
                      Exportar .txt
                    </CorporateButton>
                  </span>
                </Tooltip>
                <Tooltip title="Aplica un CWP_AGENT_PATCH (JSON) sobre el estado actual. No escribe knowledge.">
                  <span>
                    <CorporateButton
                      size="small"
                      variant="outlined"
                      startIcon={<UploadFileOutlinedIcon />}
                      disabled={archived}
                      onClick={() => setPatchOpen(true)}
                    >
                      Aplicar parche
                    </CorporateButton>
                  </span>
                </Tooltip>
              </>
            )}
            {canMutate && (
              <CorporateButton
                size="small"
                variant="outlined"
                startIcon={<EditIcon />}
                onClick={() => setWizardOpen(true)}
              >
                Editar
              </CorporateButton>
            )}
            {canEdit && (
              <CorporateButton
                size="small"
                variant="outlined"
                disabled={savingEnabled}
                onClick={async () => {
                  setSavingEnabled(true);
                  setError('');
                  try {
                    const copy = await apiService.duplicateAgent(agent.slug);
                    onSaved(copy);
                  } catch {
                    setError('No se ha podido duplicar el agente.');
                  } finally {
                    setSavingEnabled(false);
                  }
                }}
              >
                Duplicar
              </CorporateButton>
            )}
            <IconButton size="small" onClick={onClose} aria-label="Cerrar">
              <CloseIcon fontSize="small" />
            </IconButton>
          </Box>
        </Box>

        <Box sx={{ flex: 1, overflowY: 'auto', overflowX: 'hidden', px: 3, py: 2.5 }}>
          {error && (
            <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>
              {error}
            </Alert>
          )}

          {archived && (
            <CorporateCallout variant="info" sx={{ mb: 2.5 }}>
              Este agente está archivado: no aparece en el registro ni en la bandeja. Los ciclos y
              las conversaciones se conservan.
            </CorporateCallout>
          )}

          {canMutate && (
            <Paper
              variant="outlined"
              sx={{
                p: 1.5,
                mb: 2.5,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                borderColor: cwpTokens.gray,
              }}
            >
              <FormControlLabel
                sx={{ m: 0 }}
                control={
                  <Switch
                    checked={displayEnabled}
                    disabled={savingEnabled}
                    onChange={(_, v) => handleEnabledToggle(v)}
                  />
                }
                label={
                  <Typography sx={{ fontSize: typeScale.body, fontWeight: 500 }}>
                    Activo en bandeja
                  </Typography>
                }
              />
              {savingEnabled && <CircularProgress size={18} />}
            </Paper>
          )}

          <SectionTitle title="Quién puede usarlo" mb={1} />
          <CorporateCallout variant="info" sx={{ mb: 1.5 }}>
            Asigna roles o usuarios con permiso de uso o de edición. Sin asignaciones, solo super admin y rol admin de plataforma lo ven en el inbox.
          </CorporateCallout>
          <AgentAccessEditor slug={agent.slug} canEdit={canMutate} />

          <SectionTitle title="Acceso MCP" mb={1} />
          <CorporateCallout variant="info" sx={{ mb: 1.5 }}>
            {canMutate
              ? 'Por conector: sin acceso, todas las tools o personalizado (elige tools concretas).'
              : `${authorizedMcpCount} conector(es) autorizado(s) para consultas en vivo.`}
          </CorporateCallout>

          <Box sx={{ mb: 3 }}>
            <AgentMcpGrantEditor
              grants={mcpGrants}
              readOnly={!canMutate}
              savingSlug={savingMcp}
              onChange={canMutate ? persistMcpGrants : undefined}
            />
          </Box>

          <Divider sx={{ mb: 2.5 }} />

          <SectionTitle title="Ejecución" mb={1} />
          <Typography sx={{ fontSize: typeScale.body, color: colors.text.primary, mb: 2.5, lineHeight: 1.6 }}>
            {(() => {
              const cc = (agent.checkpoint_config ?? {}) as Record<string, unknown>;
              if (cc.type !== 'autonomous') return 'Solo consulta (sin ciclos).';
              const turns = Number(cc.max_turns);
              const rounds = Number(cc.max_rounds_per_advance);
              const turnsLabel = Number.isFinite(turns) && turns > 0 ? `${turns} turnos` : 'turnos de plataforma';
              const roundsLabel =
                Number.isFinite(rounds) && rounds > 0
                  ? `${rounds} rondas/avance`
                  : 'rondas/avance de Ajustes';
              return `Ciclos autónomos · ${turnsLabel} · ${roundsLabel}`;
            })()}
          </Typography>

          <SectionTitle title="Misión" mb={1} />
          <Typography
            sx={{
              fontSize: typeScale.body,
              whiteSpace: 'pre-wrap',
              color: colors.text.primary,
              mb: 2.5,
              lineHeight: 1.6,
              wordBreak: 'break-word',
            }}
          >
            {agent.mission || '—'}
          </Typography>

          <SectionTitle title="Reglas" mb={1} />
          <Box component="ul" sx={{ m: 0, pl: 2.25, mb: 2.5 }}>
            {(agent.reglas ?? []).length === 0 ? (
              <Typography sx={{ fontSize: typeScale.body, color: colors.text.primary }}>—</Typography>
            ) : (
              agent.reglas.map((r) => (
                <Typography
                  component="li"
                  key={r}
                  sx={{ fontSize: typeScale.body, color: colors.text.primary, mb: 0.75, lineHeight: 1.55, wordBreak: 'break-word' }}
                >
                  {r}
                </Typography>
              ))
            )}
          </Box>

          <SectionTitle title="Conocimiento" mb={1} />
          <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mb: 2.5 }}>
            {(agent.knowledge_grants ?? []).length === 0 ? (
              <Typography sx={{ fontSize: typeScale.body, color: colors.text.primary }}>—</Typography>
            ) : (
              agent.knowledge_grants.map((g) => (
                <PlatformEntityChip
                  key={g.area_slug}
                  kind="knowledge"
                  slug={g.area_slug}
                  label={`${g.area_name} · ${g.access_level === 'write' ? 'escritura' : 'lectura'}`}
                />
              ))
            )}
          </Box>

          <SectionTitle title="Capacidades" mb={1} />
          <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mb: 2 }}>
            {agent.skill_slugs.length === 0 ? (
              <Typography sx={{ fontSize: typeScale.body, color: colors.text.primary }}>—</Typography>
            ) : (
              agent.skill_slugs.map((s) => (
                <PlatformEntityChip key={s} kind="skill" slug={s} label={skillNames[s]} />
              ))
            )}
          </Box>

          <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary, mb: canEdit ? 2 : 0 }}>
            Disparo: {formatAgentTrigger(agent.trigger_config)}
          </Typography>

          {canEdit && (
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mt: 1 }}>
              {!archived && (
                <CorporateButton
                  variant="outlined"
                  startIcon={<ArchiveOutlinedIcon />}
                  onClick={() => setArchiveOpen(true)}
                >
                  Archivar agente
                </CorporateButton>
              )}
              {archived && (
                <CorporateButton
                  variant="outlined"
                  startIcon={<UnarchiveOutlinedIcon />}
                  loading={archiving}
                  onClick={() => void handleRestore()}
                >
                  Restaurar agente
                </CorporateButton>
              )}
              <CorporateButton
                variant="outlined"
                colorVariant="destructiveFilled"
                startIcon={<DeleteOutlineIcon />}
                onClick={() => setDeleteOpen(true)}
              >
                Eliminar de forma permanente
              </CorporateButton>
            </Box>
          )}
        </Box>
      </Drawer>

      <AgentWizard
        mode="edit"
        agent={agent}
        open={wizardOpen}
        onClose={() => setWizardOpen(false)}
        onSaved={handleWizardSaved}
      />

      <AgentBundlePatchDialog
        slug={agent.slug}
        open={patchOpen}
        onClose={() => setPatchOpen(false)}
        onApplied={async () => {
          try {
            const updated = await apiService.getAgent(agent.slug);
            handleWizardSaved(updated);
          } catch {
            setError('El parche se aplicó, pero no se pudo recargar la ficha.');
          }
        }}
      />

      <Dialog open={archiveOpen} onClose={() => !archiving && setArchiveOpen(false)}>
        <DialogTitle>Archivar agente</DialogTitle>
        <DialogContent>
          <DialogContentText>
            ¿Archivar «{agent.name}»? Dejará de aparecer en el registro y en la bandeja. Los ciclos y
            las conversaciones se conservan y podrás restaurarlo más tarde.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <CorporateButton onClick={() => setArchiveOpen(false)} disabled={archiving}>
            Cancelar
          </CorporateButton>
          <CorporateButton colorVariant="primary" onClick={handleArchive} loading={archiving}>
            Archivar
          </CorporateButton>
        </DialogActions>
      </Dialog>

      <Dialog open={deleteOpen} onClose={() => !deleting && setDeleteOpen(false)}>
        <DialogTitle>Eliminar de forma permanente</DialogTitle>
        <DialogContent>
          <DialogContentText>
            ¿Eliminar «{agent.name}»? Se perderán conversaciones y el historial de ciclos. Si solo
            quieres dejar de verlo, archívalo. Esta acción no se puede deshacer.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <CorporateButton onClick={() => setDeleteOpen(false)} disabled={deleting}>
            Cancelar
          </CorporateButton>
          <CorporateButton colorVariant="primary" onClick={handleDelete} loading={deleting}>
            Eliminar
          </CorporateButton>
        </DialogActions>
      </Dialog>
    </>
  );
}

