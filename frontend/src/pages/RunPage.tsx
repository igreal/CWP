import { Box } from '@mui/material';
import { useNavigate, useParams } from 'react-router-dom';
import { RunView } from '../components/RunView';

/** Ciclo a pantalla completa. El drawer de la bandeja usa el mismo hilo, más estrecho. */
export function RunPage() {
  const { runId } = useParams<{ runId: string }>();
  const navigate = useNavigate();

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <RunView runId={runId ?? null} layout="expediente" onClose={() => navigate('/app/inbox')} />
    </Box>
  );
}
