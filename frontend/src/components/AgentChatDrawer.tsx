import { Drawer } from '@mui/material';
import { useNavigate } from 'react-router-dom';
import { ChatSession } from '../types/inbox';
import { ChatPanel } from './ChatPanel';

interface AgentChatDrawerProps {
  open: boolean;
  session: ChatSession | null;
  suggestions: string[];
  onClose: () => void;
  onSessionUpdate: (session: ChatSession) => void;
  onResetSession?: () => void;
  onActivityChange?: () => void;
  resetting?: boolean;
}

export function AgentChatDrawer({
  open,
  session,
  suggestions,
  onClose,
  onSessionUpdate,
  onResetSession,
  onActivityChange,
  resetting = false,
}: AgentChatDrawerProps) {
  const navigate = useNavigate();

  if (!session) return null;

  return (
    <Drawer anchor="right" open={open} onClose={onClose} PaperProps={{ sx: { width: { xs: '100%', sm: 640 } } }}>
      <ChatPanel
        session={session}
        suggestions={suggestions}
        onSessionUpdate={onSessionUpdate}
        onResetSession={onResetSession}
        onActivityChange={onActivityChange}
        resetting={resetting}
        variant="drawer"
        onClose={onClose}
        onFullscreen={() => {
          onClose();
          navigate(`/app/inbox/chats/${session.id}`);
        }}
      />
    </Drawer>
  );
}
