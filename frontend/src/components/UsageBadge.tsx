import { Box, Tooltip } from '@mui/material';
import BoltOutlinedIcon from '@mui/icons-material/BoltOutlined';
import { colors } from '../theme/palette';

/** RF-COST: tokens consumidos + acumulado del mes (+€). Reutilizable en toda interacción. */
export default function UsageBadge({ turnTokens, turnEur, monthTokens, monthEur }:
  { turnTokens?: number; turnEur?: number; monthTokens: number; monthEur: number }) {
  const fmt = (n: number) => n.toLocaleString('es-ES');
  return (
    <Tooltip title={turnTokens != null
      ? `Esta interacción: ${fmt(turnTokens)} tok · ${turnEur?.toFixed(4)} € — Mes: ${fmt(monthTokens)} tok · ${monthEur.toFixed(2)} €`
      : `Mes: ${fmt(monthTokens)} tok · ${monthEur.toFixed(2)} €`}>
      <Box sx={{
        display: 'inline-flex', alignItems: 'center', gap: .5, px: 1.2, py: .4,
        borderRadius: 8, bgcolor: colors.surface.warm, color: colors.accent.main,
        fontSize: 12, fontWeight: 600,
      }}>
        <BoltOutlinedIcon sx={{ fontSize: 14 }} />
        {turnTokens != null && `${fmt(turnTokens)} tok · `}
        Mes: {fmt(monthTokens)} tok · {monthEur.toFixed(2)} €
      </Box>
    </Tooltip>
  );
}
