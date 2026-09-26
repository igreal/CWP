import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  FormControlLabel,
  List,
  ListItemButton,
  ListItemText,
  Paper,
  Switch,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';

import { apiService } from '../services/api';
import { Agent, AgentBrief } from '../types/platform';
import { CorporateButton, PageHeader, PageShell } from '../components/ui';
import { StatusChip, TypeChip } from '../components/StatusChip';
import { kirilTokens } from '../constants/nav';
import { useAuth } from '../contexts/AuthContext';
import { AgentDetailDrawer } from './admin/AgentDetailDrawer';
import { AgentWizard } from './admin/AgentEditWizard';

function canEditAgents(user: ReturnType<typeof useAuth>['user'], access: ReturnType<typeof useAuth>['access']) {
  return Boolean(
    user?.is_superadmin ||
      user?.is_platform_admin ||
      access?.permisos.admin ||
      access?.permission_names?.includes('EDIT_PAGE_AGENTES'),
  );
}

export function AgentesPage() {
  const { user, access } = useAuth();
  const canEdit = canEditAgents(user, access);
  const [searchParams, setSearchParams] = useSearchParams();

  const [agents, setAgents] = useState<AgentBrief[]>([]);
  const [skillNames, setSkillNames] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<Agent | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [showArchived, setShowArchived] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const reloadAgents = useCallback(
    (includeArchived = showArchived) =>
      apiService
        .listAgents({ includeArchived })
        .then(setAgents)
        .catch(() => setError('No se pudo cargar el registro de agentes.')),
    [showArchived],
  );

  const openDetail = useCallback(async (slug: string) => {
    try {
      setSelected(await apiService.getAgent(slug));
    } catch {
      setError('No se pudo cargar la ficha del agente.');
    }
  }, []);

  useEffect(() => {
    apiService
      .listSkills()
      .then((items) => setSkillNames(Object.fromEntries(items.map((s) => [s.slug, s.name]))))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    reloadAgents().finally(() => setLoading(false));
  }, [reloadAgents]);

  useEffect(() => {
    const slug = searchParams.get('slug');
    if (slug) openDetail(slug);
  }, [searchParams, openDetail]);

  const closeDetail = () => {
    setSelected(null);
    if (searchParams.get('slug')) {
      searchParams.delete('slug');
      setSearchParams(searchParams, { replace: true });
    }
  };

  const handleSaved = (agent: Agent) => {
    if (agent.status === 'archivado' && !showArchived) {
      setAgents((prev) => prev.filter((a) => a.slug !== agent.slug));
      closeDetail();
      return;
    }
    setSelected(agent);
    setAgents((prev) => {
      const exists = prev.some((a) => a.slug === agent.slug);
      const brief: AgentBrief = {
        slug: agent.slug,
        name: agent.name,
        icon: agent.icon,
        type: agent.type,
        mode: agent.mode,
        status: agent.status,
        enabled: agent.enabled,
        owner: agent.owner,
        alcance: agent.alcance,
      };
      if (exists) {
        return prev.map((a) => (a.slug === agent.slug ? brief : a));
      }
      return [...prev, brief].sort((a, b) => a.name.localeCompare(b.name));
    });
  };

  const handleCreated = (agent: Agent) => {
    handleSaved(agent);
    setSelected(agent);
  };

  const handleDeleted = (slug: string) => {
    setAgents((prev) => prev.filter((a) => a.slug !== slug));
    setSelected(null);
  };

  if (loading) {
    return (
      <PageShell>
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
          <CircularProgress color="primary" />
        </Box>
      </PageShell>
    );
  }

  return (
    <PageShell>
      <PageHeader
        title="Agentes"
        subtitle="Configura misión, reglas, contexto y permisos MCP por agente."
        actions={
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            <FormControlLabel
              sx={{ m: 0 }}
              control={
                <Switch
                  checked={showArchived}
                  onChange={(_, checked) => setShowArchived(checked)}
                />
              }
              label="Mostrar archivados"
            />
            {canEdit && (
              <CorporateButton colorVariant="primary" startIcon={<AddIcon />} onClick={() => setCreateOpen(true)}>
                Nuevo agente
              </CorporateButton>
            )}
          </Box>
        }
      />
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      <Paper sx={{ border: `1px solid ${kirilTokens.gray}`, overflow: 'hidden' }}>
        <List disablePadding>
          {agents.map((a) => (
            <ListItemButton key={a.slug} onClick={() => openDetail(a.slug)} divider>
              <ListItemText
                primary={
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <span>{a.icon}</span>
                    <Typography fontWeight={600}>{a.name}</Typography>
                    <TypeChip type={a.type} />
                    <StatusChip status={a.status} />
                    {!a.enabled && a.status !== 'archivado' && <Chip size="small" label="Pausado" />}
                  </Box>
                }
                secondary={`${a.alcance.join(' + ') || '—'} · ${a.mode === 'reactive' ? 'Reactivo' : 'Proactivo'} · ${a.owner || '—'}`}
              />
            </ListItemButton>
          ))}
        </List>
      </Paper>

      <AgentDetailDrawer
        agent={selected}
        open={!!selected}
        canEdit={canEdit}
        skillNames={skillNames}
        onClose={closeDetail}
        onSaved={handleSaved}
        onDeleted={handleDeleted}
      />

      <AgentWizard
        mode="create"
        agent={null}
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onSaved={handleCreated}
      />
    </PageShell>
  );
}
