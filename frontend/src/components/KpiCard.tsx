import { Box, Paper, Typography } from '@mui/material';
import { cwpTokens } from '../constants/nav';

import { colors, typeScale } from '../theme/designTokens';

interface Props {
  label: string;
  value: string | number;
  sub?: string;
}

export function KpiCard({ label, value, sub }: Props) {
  return (
    <Paper sx={{ p: 2, border: `1px solid ${cwpTokens.gray}`, borderRadius: 2 }}>
      <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary, fontWeight: 600 }}>{label}</Typography>
      <Typography sx={{ fontFamily: cwpTokens.displayFamily, fontSize: typeScale.heading, fontWeight: 700, mt: 0.5 }}>
        {value}
      </Typography>
      {sub && <Typography sx={{ fontSize: typeScale.micro, color: colors.text.disabled, mt: 0.5 }}>{sub}</Typography>}
    </Paper>
  );
}

export function KpiGrid({ children }: { children: React.ReactNode }) {
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 2, mb: 3 }}>
      {children}
    </Box>
  );
}
