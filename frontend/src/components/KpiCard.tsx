import { Box, Paper, Typography } from '@mui/material';
import { kirilTokens } from '../constants/nav';

import { typeScale } from '../theme/designTokens';

interface Props {
  label: string;
  value: string | number;
  sub?: string;
}

export function KpiCard({ label, value, sub }: Props) {
  return (
    <Paper sx={{ p: 2, border: `1px solid ${kirilTokens.gray}`, borderRadius: 2 }}>
      <Typography sx={{ fontSize: typeScale.caption, color: '#7a8694', fontWeight: 600 }}>{label}</Typography>
      <Typography sx={{ fontFamily: kirilTokens.displayFamily, fontSize: typeScale.heading, fontWeight: 700, mt: 0.5 }}>
        {value}
      </Typography>
      {sub && <Typography sx={{ fontSize: typeScale.micro, color: '#9aa5b1', mt: 0.5 }}>{sub}</Typography>}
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
