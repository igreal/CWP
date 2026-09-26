import axios from 'axios';

import { useCallback, useEffect, useState } from 'react';

import {

  Alert,

  Box,

  Chip,

  CircularProgress,

  Paper,

  ToggleButton,

  ToggleButtonGroup,

  Typography,

} from '@mui/material';

import ChatOutlinedIcon from '@mui/icons-material/ChatOutlined';

import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';

import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined';

import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutline';

import { useNavigate } from 'react-router-dom';

import { AgentChatDrawer } from '../components/AgentChatDrawer';

import { RunDrawer } from '../components/RunDrawer';

import { LaunchRunDialog } from '../components/LaunchRunDialog';

import {

  CorporateButton,

  EmptyState,

  PageContentSection,

  PageHeader,

  PageShell,

  SectionTitle,

} from '../components/ui';

import { apiService } from '../services/api';

import { ConsultableAgent, ChatSession, InboxCounts, InboxItem } from '../types/inbox';

import { colors, control, typeScale } from '../theme/designTokens';

import { pageContentAreaSx } from '../theme/surfaceStyles';

import { errorMessage } from '../utils/errorMessage';



type FilterType = 'all' | 'proc' | 'res' | 'run';



const ITEM_TYPE_LABEL: Record<string, string> = {

  proc: 'Consulta',

  res: 'Registro',

  approval: 'Aprobación',

  input: 'Petición de datos',

  escalation: 'Escalado',

  close: 'Cierre propuesto',

};



const RUN_ITEM_TYPES = ['approval', 'input', 'escalation', 'close'];



function itemTypeLabel(type: string): string {

  return ITEM_TYPE_LABEL[type] ?? type;

}



export function InboxPage() {

  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState('');

  const [items, setItems] = useState<InboxItem[]>([]);

  const [counts, setCounts] = useState<InboxCounts>({ total: 0, proc: 0, res: 0 });

  const [agents, setAgents] = useState<ConsultableAgent[]>([]);

  const [filter, setFilter] = useState<FilterType>('all');

  const [chatOpen, setChatOpen] = useState(false);

  const [session, setSession] = useState<ChatSession | null>(null);

  const [suggestions, setSuggestions] = useState<string[]>([]);

  const [openingAgentSlug, setOpeningAgentSlug] = useState<string | null>(null);

  const [resetting, setResetting] = useState(false);

  const [launchAgent, setLaunchAgent] = useState<ConsultableAgent | null>(null);

  const [runDrawerOpen, setRunDrawerOpen] = useState(false);

  const [activeRunId, setActiveRunId] = useState<string | null>(null);



  const load = useCallback(async (options?: { silent?: boolean }) => {

    if (!options?.silent) {

      setLoading(true);

    }

    setError('');

    try {

      const [summary, agentList] = await Promise.all([

        apiService.getInboxSummary(),

        apiService.listConsultableAgents(),

      ]);

      setItems(summary.items);

      setCounts(summary.counts);

      setAgents(agentList);

    } catch (err) {

      if (!options?.silent) {

        setError(errorMessage(err, 'No se pudo cargar el inbox.'));

      }

    } finally {

      if (!options?.silent) {

        setLoading(false);

      }

    }

  }, []);



  useEffect(() => {

    load();

  }, [load]);



  const openChat = async (agentSlug: string, inboxItemSlug?: string) => {

    setOpeningAgentSlug(agentSlug);

    setError('');

    try {

      const agent = agents.find((a) => a.slug === agentSlug);

      if (!inboxItemSlug && session?.agent_slug === agentSlug) {

        setSuggestions(agent?.suggestions ?? []);

        setChatOpen(true);

        return;

      }

      const newSession = await apiService.createChatSession(agentSlug, inboxItemSlug);

      setSession(newSession);

      setSuggestions(agent?.suggestions ?? []);

      setChatOpen(true);

    } catch (err) {

      if (axios.isAxiosError(err) && err.response?.status === 401) {

        setError('Tu sesión ha expirado. Cierra sesión e inicia sesión de nuevo.');

      } else {

        setError(errorMessage(err, 'No se pudo abrir el chat.'));

      }

    } finally {

      setOpeningAgentSlug(null);

    }

  };



  const handleItemClick = (item: InboxItem) => {

    if (item.run_id) {

      setActiveRunId(item.run_id);

      setRunDrawerOpen(true);

      return;

    }

    if (item.agent_slug) {

      openChat(item.agent_slug, item.slug);

    }

  };



  const handleRunLaunched = (run: { id: string }) => {

    setLaunchAgent(null);

    navigate(`/app/inbox/runs/${run.id}`);

  };



  const handleResetChat = async () => {

    if (!session?.agent_slug) return;

    setResetting(true);

    setError('');

    try {

      const agent = agents.find((a) => a.slug === session.agent_slug);

      const newSession = await apiService.createChatSession(session.agent_slug);

      setSession(newSession);

      setSuggestions(agent?.suggestions ?? []);

      await load({ silent: true });

    } catch (err) {

      if (axios.isAxiosError(err) && err.response?.status === 401) {

        setError('Tu sesión ha expirado. Cierra sesión e inicia sesión de nuevo.');

      } else {

        setError(errorMessage(err, 'No se pudo iniciar una nueva conversación.'));

      }

    } finally {

      setResetting(false);

    }

  };



  const filtered = items.filter(

    (i) =>

      filter === 'all' ||

      (filter === 'run' ? RUN_ITEM_TYPES.includes(i.item_type) : i.item_type === filter),

  );

  const runCount = items.filter((i) => RUN_ITEM_TYPES.includes(i.item_type)).length;

  const stripWelcome = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();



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

        eyebrow="Mi trabajo"

        title="Mi inbox"

        subtitle="Inicia una consulta con un agente o revisa el historial de actividad trazada."

      />



      {error && (

        <Alert severity="error" sx={{ mb: 2 }}>

          {error}

        </Alert>

      )}



      <Box sx={pageContentAreaSx}>

        {agents.length > 0 && (

          <PageContentSection>

            <SectionTitle

              title="Agentes disponibles"

              subtitle="Elige un agente para iniciar una consulta nueva."

              mb={1.5}

            />

            <Box

              sx={{

                display: 'grid',

                gridTemplateColumns: { xs: '1fr', md: 'repeat(2, minmax(0, 1fr))' },

                gap: 2,

              }}

            >

              {agents.map((agent) => (

                <Paper

                  key={agent.slug}

                  elevation={0}

                  sx={{

                    p: { xs: 2.5, sm: 3 },

                    border: `1px solid ${colors.border.subtle}`,

                    borderRadius: `${control.radiusPanel}px`,

                    bgcolor: colors.background.paper,

                    height: '100%',

                  }}

                >

                  <Box

                    sx={{

                      display: 'flex',

                      flexDirection: { xs: 'column', sm: 'row' },

                      alignItems: { xs: 'stretch', sm: 'flex-start' },

                      gap: 2.5,

                      height: '100%',

                    }}

                  >

                    <Box

                      sx={{

                        width: 56,

                        height: 56,

                        borderRadius: 2,

                        bgcolor: colors.background.secondary,

                        display: 'flex',

                        alignItems: 'center',

                        justifyContent: 'center',

                        fontSize: 28,

                        flexShrink: 0,

                      }}

                    >

                      {agent.icon ?? '🤖'}

                    </Box>

                    <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 2 }}>

                      <Box>

                        <Typography sx={{ fontWeight: 700, fontSize: { xs: 18, sm: 20 }, lineHeight: 1.3, mb: 0.75 }}>

                          {agent.name}

                        </Typography>

                        <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary', lineHeight: 1.55 }}>

                          {stripWelcome(agent.welcome_html)}

                        </Typography>

                      </Box>

                      <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap' }}>

                        <CorporateButton

                          colorVariant="primary"

                          size="large"

                          startIcon={<ChatOutlinedIcon />}

                          onClick={() => openChat(agent.slug)}

                          loading={openingAgentSlug === agent.slug}

                          disabled={

                            (openingAgentSlug !== null && openingAgentSlug !== agent.slug) ||

                            launchAgent !== null

                          }

                          sx={{ alignSelf: { xs: 'stretch', sm: 'flex-start' }, minWidth: { sm: 200 } }}

                        >

                          Iniciar consulta

                        </CorporateButton>

                        {agent.executable && (

                          <CorporateButton

                            colorVariant="cancel"

                            size="large"

                            startIcon={<PlayCircleOutlineIcon />}

                            onClick={() => setLaunchAgent(agent)}

                            disabled={openingAgentSlug !== null || launchAgent !== null}

                            sx={{ alignSelf: { xs: 'stretch', sm: 'flex-start' } }}

                          >

                            Lanzar ciclo

                          </CorporateButton>

                        )}

                      </Box>

                    </Box>

                  </Box>

                </Paper>

              ))}

            </Box>

          </PageContentSection>

        )}



        <PageContentSection>

          <SectionTitle

            title="Actividad reciente"

            subtitle="Consultas previas y registros del sistema. Pulsa una fila para reabrir la conversación asociada."

            mb={1.5}

          />



          <ToggleButtonGroup

            size="small"

            value={filter}

            exclusive

            onChange={(_, v) => v && setFilter(v)}

            sx={{ flexWrap: 'wrap', mb: 2 }}

          >

            <ToggleButton value="all">Todo ({counts.total})</ToggleButton>

            <ToggleButton value="proc">Consultas ({counts.proc})</ToggleButton>

            <ToggleButton value="res">Registros ({counts.res})</ToggleButton>

            <ToggleButton value="run">Ciclos ({runCount})</ToggleButton>

          </ToggleButtonGroup>



          <Paper sx={{ border: `1px solid ${colors.border.subtle}`, overflow: 'hidden', borderRadius: `${control.radiusPanel}px` }}>

            {filtered.length === 0 ? (

              <EmptyState

                icon={<HistoryOutlinedIcon />}

                title="Sin actividad en esta vista"

                description={

                  filter === 'all'

                    ? 'Cuando consultes a un agente, las sesiones aparecerán aquí.'

                    : 'No hay elementos de este tipo. Prueba otro filtro o inicia una consulta nueva.'

                }

              />

            ) : (

              filtered.map((item, index) => (

                <Box

                  key={item.id}

                  onClick={() => handleItemClick(item)}

                  sx={{

                    display: 'flex',

                    gap: 2,

                    px: 2.5,

                    py: 2,

                    cursor: item.agent_slug ? 'pointer' : 'default',

                    borderBottom: index < filtered.length - 1 ? `1px solid ${colors.border.subtle}` : 'none',

                    opacity: item.resolved ? 0.85 : 1,

                    transition: 'background-color 0.15s ease',

                    '&:hover': item.agent_slug ? { bgcolor: colors.background.secondary } : {},

                  }}

                >

                  <Typography sx={{ fontSize: typeScale.heading, lineHeight: 1, flexShrink: 0, mt: 0.25 }}>

                    {item.icon}

                  </Typography>

                  <Box sx={{ flex: 1, minWidth: 0 }}>

                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', mb: 0.75 }}>

                      <Typography sx={{ fontWeight: 600, fontSize: typeScale.body, lineHeight: 1.35 }}>

                        {item.title}

                      </Typography>

                      <Chip

                        size="small"

                        label={itemTypeLabel(item.item_type)}

                        variant="outlined"

                        sx={{ height: 22, fontSize: typeScale.micro }}

                      />

                      {item.resolved && (

                        <Chip size="small" label="Cerrada" sx={{ height: 22, fontSize: typeScale.micro }} color="default" />

                      )}

                      {!item.resolved && item.run_id && (

                        <Chip size="small" label="Pendiente de ti" sx={{ height: 22, fontSize: typeScale.micro }} color="warning" />

                      )}

                    </Box>

                    <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary', lineHeight: 1.5, mb: 1.25 }}>

                      {item.description}

                    </Typography>

                    {item.agent_name && (

                      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>

                        <Chip

                          size="small"

                          icon={<SmartToyOutlinedIcon sx={{ fontSize: '14px !important' }} />}

                          label={item.agent_name}

                          variant="outlined"

                        />

                        <Typography

                          component="span"

                          sx={{ fontFamily: 'monospace', fontSize: typeScale.micro, color: 'text.disabled' }}

                        >

                          {item.correlation_id}

                        </Typography>

                      </Box>

                    )}

                  </Box>

                  <Typography

                    sx={{

                      fontSize: typeScale.caption,

                      color: 'text.secondary',

                      whiteSpace: 'nowrap',

                      flexShrink: 0,

                      alignSelf: 'flex-start',

                      pt: 0.25,

                    }}

                  >

                    {item.when_label}

                  </Typography>

                </Box>

              ))

            )}

          </Paper>

        </PageContentSection>

      </Box>



      <AgentChatDrawer

        open={chatOpen}

        session={session}

        suggestions={suggestions}

        onClose={() => setChatOpen(false)}

        onSessionUpdate={setSession}

        onResetSession={handleResetChat}

        onActivityChange={() => load({ silent: true })}

        resetting={resetting}

      />



      <RunDrawer

        open={runDrawerOpen}

        runId={activeRunId}

        onClose={() => setRunDrawerOpen(false)}

        onChanged={() => load({ silent: true })}

      />



      <LaunchRunDialog

        agent={launchAgent}

        open={launchAgent !== null}

        onClose={() => setLaunchAgent(null)}

        onLaunched={handleRunLaunched}

      />

    </PageShell>

  );

}


