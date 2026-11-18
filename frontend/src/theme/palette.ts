import { createTheme } from '@mui/material/styles';

/** Paleta CWP10 (RF-UX). Naranja de marca ≠ warning: semáforos separados. */
export const colors = {
  accent: { main: '#ff6a00', light: '#ffb26b' },
  surface: { warm: '#fff1e3', paper: '#ffffff' },
  text: { primary: '#3a3a3a', strong: '#111111' },
  semantic: { error: '#d32f2f', ok: '#2e7d32', warn: '#ed6c02' },
  sidebar: { bg: '#111111', text: '#ffb26b', textDim: '#8a8a8a' },
};

export const theme = createTheme({
  palette: {
    primary: { main: colors.accent.main, light: colors.accent.light },
    background: { default: '#fafafa', paper: colors.surface.paper },
    text: { primary: colors.text.primary },
    error: { main: colors.semantic.error },
    success: { main: colors.semantic.ok },
    warning: { main: colors.semantic.warn },
  },
  typography: {
    fontFamily: '"Inter", "Helvetica Neue", Arial, sans-serif',
    h6: { color: colors.text.strong, fontWeight: 700 },
  },
  components: {
    MuiButton: {
      styleOverrides: {
        containedPrimary: {
          backgroundColor: colors.accent.main,
          '&:hover': { backgroundColor: '#e65f00' },
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: { borderRadius: 12, boxShadow: '0 1px 3px rgba(17,17,17,.08)' },
      },
    },
  },
});
