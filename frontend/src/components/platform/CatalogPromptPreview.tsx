import { Box, Typography } from '@mui/material';
import { colors, typeScale } from '../../theme/designTokens';

type Props = {
  text: string;
};

export function CatalogPromptPreview({ text }: Props) {
  return (
    <Box
      sx={{
        p: 1.5,
        borderRadius: 1,
        bgcolor: colors.background.secondary,
        border: `1px solid ${colors.border.subtle}`,
        maxHeight: 280,
        overflow: 'auto',
      }}
    >
      <Typography sx={{ fontSize: typeScale.micro, fontWeight: 600, color: 'text.secondary', mb: 0.75 }}>
        Vista previa · bloque inyectado en system prompt
      </Typography>
      <Typography
        component="pre"
        sx={{
          m: 0,
          fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
          fontSize: typeScale.caption,
          lineHeight: 1.55,
          whiteSpace: 'pre-wrap',
          color: colors.ink.main,
        }}
      >
        {text}
      </Typography>
    </Box>
  );
}
