import { Box, Typography } from '@mui/material';
import { CatalogHistoryEntry } from '../../types/platform';
import { CorporateButton } from '../ui';
import { colors, typeScale } from '../../theme/designTokens';

type Props = {
  history: CatalogHistoryEntry[];
  onRollback?: (index: number) => void;
  rollingBack?: boolean;
};

export function CatalogHistoryList({ history, onRollback, rollingBack }: Props) {
  if (!history.length) {
    return (
      <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>Sin historial de versiones.</Typography>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      {history.map((entry, index) => (
        <Box
          key={`${entry.version}-${entry.at}-${index}`}
          sx={{
            p: 1.25,
            borderRadius: 1,
            border: `1px solid ${colors.border.subtle}`,
            bgcolor: colors.background.secondary,
          }}
        >
          <Typography sx={{ fontSize: typeScale.body, fontWeight: 600 }}>
            {entry.version || '—'} · {entry.action || 'cambio'}
          </Typography>
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>
            {entry.at ? new Date(entry.at).toLocaleString('es-ES') : '—'}
            {entry.by ? ` · ${entry.by}` : ''}
          </Typography>
          {onRollback && (
            <CorporateButton
              size="small"
              variant="outlined"
              sx={{ mt: 0.75 }}
              loading={rollingBack}
              onClick={() => onRollback(index)}
            >
              Restaurar borrador
            </CorporateButton>
          )}
        </Box>
      ))}
    </Box>
  );
}
