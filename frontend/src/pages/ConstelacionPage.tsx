/**
 * Constelación de agentes (CWP 7.0 · Mi trabajo → Constelación).
 * El grafo del inbox a página completa: nodos por estado, canales y mensajes
 * recientes animados. Click en un nodo abre el chat con ese agente.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Box, CircularProgress, ToggleButton, ToggleButtonGroup } from '@mui/material';
import { AgentConstellation } from '../components/AgentConstellation';
import { AgentChatDrawer } from '../components/AgentChatDrawer';
import { PageShell } from '../components/ui/PageShell';
import { CorporateTitle } from '../components/ui/CorporateTitle';
import { apiService } from '../services/api';
import { AgentPanel, AgentPanelItem, bandejaApi, busApi, BusGraph } from '../services/busApi';
import { ChatSession, ConsultableAgent } from '../types/inbox';
import { colors } from '../theme/designTokens';
import type { ReactNode } from 'react';
import { errorMessage } from '../utils/errorMessage';

const Panel = ({ title, children, fill }: { title: ReactNode; children: ReactNode; fill?: boolean }) => (
  <Box sx={{ border: `1px solid ${colors.border.subtle}`, borderRadius: '12px', bgcolor: 'background.paper', overflow: 'hidden',
             ...(fill && { flex: '1 1 0', minHeight: 0, display: 'flex', flexDirection: 'column' }) }}>
    <Box sx={{ px: 2, py: 1.25, borderBottom: `1px solid ${colors.border.subtle}`, display: 'flex', alignItems: 'center', flexShrink: 0 }}>
      <CorporateTitle level="h3" variant="editorialSubtle" sx={{ pb: 0 }}>{title}</CorporateTitle>
    </Box>
    <Box sx={fill ? { flex: '1 1 0', minHeight: 0, p: 0.5 } : { p: 1.5 }}>{children}</Box>
  </Box>
);

const POLL_MS = 15000;
const isMiniyo = (a: { slug: string }) => a.slug === 'mini-yo' || a.slug === 'miniyo';

export function ConstelacionPage() {
  const [panel, setPanel] = useState<AgentPanel | null>(null);
  const [agents, setAgents] = useState<ConsultableAgent[]>([]);
  const [grafo, setGrafo] = useState<BusGraph | null>(null);
  const [error, setError] = useState('');
  const [session, setSession] = useState<ChatSession | null>(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [horas, setHoras] = useState(24);
  const wrapRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState<{ w: number; h: number }>({ w: 880, h: 560 });

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      const { width, height } = e.contentRect;
      setSize({ w: Math.max(400, Math.floor(width)), h: Math.max(320, Math.floor(height)) });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const load = useCallback(async () => {
    try {
      const [p, a, g] = await Promise.all([
        bandejaApi.panel(),
        apiService.listConsultableAgents(),
        busApi.graph().catch(() => null),
      ]);
      setPanel(p); setAgents(a); setGrafo(g);
    } catch (e) {
      setError(errorMessage(e, 'No se pudo cargar la constelación.'));
    }
  }, []);

  useEffect(() => {
    void load();
    const id = window.setInterval(load, POLL_MS);
    return () => window.clearInterval(id);
  }, [load]);

  const nodes: { slug: string; nombre: string; estado: string; icono?: string | null; sonny?: string | null }[] =
    (panel?.agentes ?? []).filter((a: AgentPanelItem) => !isMiniyo(a)).map((a) => ({
      slug: a.slug, nombre: a.nombre, estado: a.estado, icono: a.icono, sonny: a.sonny,
    }));

  const msgs = horas >= 24 ? (grafo?.mensajes ?? [])
    : (grafo?.mensajes ?? []).filter((m) =>
        Date.now() - new Date(m.en).getTime() < horas * 3600_000);

  const openChat = async (slug: string) => {
    try {
      const s = await apiService.createChatSession(slug);
      setSession(s);
      setSuggestions(agents.find((a: ConsultableAgent) => a.slug === slug)?.suggestions ?? []);
      setChatOpen(true);
    } catch (e) {
      setError(errorMessage(e, 'No se pudo abrir el chat.'));
    }
  };

  return (
    <PageShell fullHeight>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 1.5, flexShrink: 0 }}>
        <CorporateTitle level="h2" variant="editorialSubtle"
          sx={{ pb: 0.5, borderBottom: `2px solid ${colors.primary.main}` }}>
          Constelación de agentes
        </CorporateTitle>
        <ToggleButtonGroup size="small" exclusive value={horas}
          onChange={(_, v: number | null) => v && setHoras(v)}
          sx={{ ml: 'auto', '& .MuiToggleButton-root': { py: 0.25, px: 1 } }}>
          <ToggleButton value={1}>1 h</ToggleButton>
          <ToggleButton value={8}>8 h</ToggleButton>
          <ToggleButton value={24}>24 h</ToggleButton>
        </ToggleButtonGroup>
      </Box>
      {error && <Box sx={{ color: 'error.main', mb: 1 }}>{error}</Box>}
      {!panel ? <CircularProgress /> : (
        <Panel title={`Agentes · ${nodes.length}`} fill>
          <Box ref={wrapRef} sx={{ height: '100%', minHeight: 0 }}>
            <AgentConstellation
              nodes={nodes}
              channels={grafo?.canales ?? []}
              messages={msgs}
              onAgentClick={(slug) => void openChat(slug)}
              height={size.h}
              width={size.w}
            />
          </Box>
        </Panel>
      )}
      <AgentChatDrawer
        open={chatOpen}
        session={session}
        suggestions={suggestions}
        onClose={() => setChatOpen(false)}
        onSessionUpdate={setSession}
      />
    </PageShell>
  );
}
