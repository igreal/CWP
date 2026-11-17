/**
 * Aloja un ChatPanel por pestaña: carga la sesión una vez, la mantiene
 * montada aunque la pestaña esté oculta (el stream no se corta) y
 * propaga metadatos a la tira de pestañas y al inspector.
 */
import { useEffect, useRef, useState } from 'react';
import { Alert, Box, CircularProgress } from '@mui/material';
import { apiService } from '../../services/api';
import { ChatSession, ConsultableAgent } from '../../types/inbox';
import { errorMessage } from '../../utils/errorMessage';
import { useChatTabs } from '../../contexts/ChatTabsContext';
import { ChatPanel } from '../ChatPanel';

export function ChatSessionHost({
  sessionId,
  agents,
  onSessionLoaded,
  active = true,
}: {
  sessionId: string;
  agents: ConsultableAgent[] | null;
  onSessionLoaded?: (session: ChatSession) => void;
  /** true cuando su pestaña es la visible: el cuadro de texto recibe el foco. */
  active?: boolean;
}) {
  const { updateTab } = useChatTabs();
  const [session, setSession] = useState<ChatSession | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [resetting, setResetting] = useState(false);
  const loadedRef = useRef<string | null>(null);

  useEffect(() => {
    if (loadedRef.current === sessionId) return;
    loadedRef.current = sessionId;
    let cancelled = false;
    setLoading(true);
    setError('');
    apiService
      .getChatSession(sessionId)
      .then((s) => {
        if (cancelled) return;
        setSession(s);
        updateTab(s.id, {
          agentSlug: s.agent_slug,
          agentName: s.agent_name,
          agentSonny: s.agent_sonny,
        });
        onSessionLoaded?.(s);
      })
      .catch((err) => {
        if (!cancelled) setError(errorMessage(err, 'No se pudo abrir la conversación.'));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId, updateTab, onSessionLoaded]);

  const suggestions = agents?.find((a) => a.slug === session?.agent_slug)?.suggestions ?? [];

  const handleReset = async () => {
    if (!session?.agent_slug) return;
    setResetting(true);
    try {
      const next = await apiService.createChatSession(session.agent_slug);
      setSession(next);
      updateTab(next.id, { agentSlug: next.agent_slug, agentName: next.agent_name, agentSonny: next.agent_sonny });
      onSessionLoaded?.(next);
    } catch {
      setError('No se pudo iniciar una nueva conversación.');
    } finally {
      setResetting(false);
    }
  };

  if (loading && !session) {
    return (
      <Box sx={{ flex: 1, display: 'grid', placeItems: 'center', minHeight: 0 }}>
        <CircularProgress size={22} />
      </Box>
    );
  }
  if (error && !session) {
    return (
      <Alert severity="error" sx={{ m: 2 }}>
        {error}
      </Alert>
    );
  }
  if (!session) return null;

  return (
    <ChatPanel
      session={session}
      suggestions={suggestions}
      onSessionUpdate={(s) => {
        setSession(s);
        onSessionLoaded?.(s);
      }}
      onResetSession={handleReset}
      resetting={resetting}
      variant="page"
      autoFocus={active}
    />
  );
}
