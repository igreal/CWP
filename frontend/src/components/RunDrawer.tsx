import { Drawer } from '@mui/material';
import { useNavigate } from 'react-router-dom';
import { RunView } from './RunView';

interface RunDrawerProps {
  open: boolean;
  runId: string | null;
  onClose: () => void;
  onChanged?: () => void;
}

export function RunDrawer({ open, runId, onClose, onChanged }: RunDrawerProps) {
  const navigate = useNavigate();

  return (
    <Drawer anchor="right" open={open} onClose={onClose} PaperProps={{ sx: { width: { xs: '100%', sm: 560 } } }}>
      <RunView
        runId={runId}
        onChanged={onChanged}
        onClose={onClose}
        onFullscreen={() => {
          if (runId) {
            onClose();
            navigate(`/app/inbox/runs/${runId}`);
          }
        }}
      />
    </Drawer>
  );
}
