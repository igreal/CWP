import { Alert, Box, CircularProgress } from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ChatPanel } from '../components/ChatPanel';
import { CorporateButton } from '../components/ui';
import { apiService } from '../services/api';
import { ChatSession } from '../types/inbox';
import { colors } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';

/** Vista de conversación a pantalla completa (mismo panel que el drawer). */
export function ChatPage() {
  const { chatId } = useParams<{ chatId: string }>();
  const navigate = useNavigate();
  const [session, setSession] = useState<ChatSession | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    if (!chatId) return;
    let cancelled = false;
    setLoading(true);
    setError('');
    Promise.all([apiService.getChatSession(chatId), apiService.listConsultableAgents()])
      .then(([loaded, agents]) => {
        if (cancelled) return;
        setSession(loaded);
        const agent = agents.find((a) => a.slug === loaded.agent_slug);
        setSuggestions(agent?.suggestions ?? []);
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
  }, [chatId]);

  const handleReset = async () => {
    if (!session?.agent_slug) return;
    setResetting(true);
    setError('');
    try {
      const next = await apiService.createChatSession(session.agent_slug);
      navigate(`/app/inbox/chats/${next.id}`, { replace: true });
    } catch (err) {
      setError(errorMessage(err, 'No se pudo iniciar una nueva conversación.'));
    } finally {
      setResetting(false);
    }
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <Box
        sx={{
          px: 2.5,
          py: 1.25,
          borderBottom: `1px solid ${colors.border.subtle}`,
          bgcolor: colors.background.paper,
        }}
      >
        <CorporateButton
          colorVariant="cancel"
          size="small"
          startIcon={<ArrowBackIcon />}
          onClick={() => navigate('/app/inbox')}
        >
          Volver al inbox
        </CorporateButton>
      </Box>
      {error && (
        <Alert severity="error" sx={{ mx: 2.5, mt: 2 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}
      {loading && (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
          <CircularProgress color="secondary" />
        </Box>
      )}
      {!loading && session && (
        <Box sx={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
          <ChatPanel
            session={session}
            suggestions={suggestions}
            onSessionUpdate={setSession}
            onResetSession={handleReset}
            resetting={resetting}
            variant="page"
          />
        </Box>
      )}
    </Box>
  );
}
