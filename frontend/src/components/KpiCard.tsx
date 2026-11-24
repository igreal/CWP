import { Box, Typography } from '@mui/material';

import { colors, typeScale, typography } from '../theme/designTokens';
import { cardSurfaceSx } from '../theme/surfaceStyles';

interface Props {
  label: string;
  value: string | number;
  sub?: string;
}

export function KpiCard({ label, value, sub }: Props) {
  return (
    <Box sx={{ ...cardSurfaceSx(), p: 2 }}>
      <Typography
        sx={{
          fontFamily: typography.fontFamilyMono,
          fontSize: typeScale.micro,
          letterSpacing: '0.08em',
          textTransform: 'uppercase',
          color: colors.text.secondary,
        }}
      >
        {label}
      </Typography>
      <Typography sx={{ fontFamily: typography.fontFamilyHighlight, fontSize: '28px', lineHeight: 1.15, mt: 0.75 }}>
        {value}
      </Typography>
      {sub && <Typography sx={{ fontSize: typeScale.micro, color: colors.text.disabled, mt: 0.5 }}>{sub}</Typography>}
    </Box>
  );
}

export function KpiGrid({ children }: { children: React.ReactNode }) {
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 2, mb: 3 }}>
      {children}
    </Box>
  );
}
