import { useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import { Alert, Box, Button, Paper, Typography, useMediaQuery, useTheme } from '@mui/material';
import { CorporateTextField } from '../components/ui/CorporateTextField';
import { authFormStackSx, authPaperPaddingSx } from '../theme/surfaceStyles';
import { brandAssets, colors, logoPaths, typography } from '../theme/designTokens';
import { createAuthPaperStyles } from '../theme/utils';
import { apiService } from '../services/api';

export function RecoverPasswordPage() {
  const theme = useTheme();
  const isDesktop = useMediaQuery(theme.breakpoints.up('md'));
  const [email, setEmail] = useState('');
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await apiService.requestPasswordReset(email);
      setSent(true);
    } catch {
      setError('No se ha podido enviar la solicitud. Inténtalo de nuevo.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        bgcolor: colors.background.secondary,
        p: { xs: 2, md: 4 },
      }}
    >
      <Paper elevation={0} sx={{ width: '100%', maxWidth: 440, ...createAuthPaperStyles(theme) }}>
        <Box sx={{ ...authPaperPaddingSx() }}>
          {!isDesktop && (
            <Box component="img" src={logoPaths.horizontal} alt={brandAssets.productName} sx={{ height: 32, width: 'auto', mb: 2 }} />
          )}
          <Typography
            sx={{
              fontFamily: typography.fontFamilyDisplay,
              fontWeight: typography.fontWeight.bold,
              fontSize: typography.fontSize.h2,
              color: colors.text.primary,
              letterSpacing: '-0.02em',
              mb: 0.5,
            }}
          >
            Recuperar contraseña
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
            Te enviaremos un enlace si el correo está registrado en {brandAssets.productName}.
          </Typography>
          {error && (
            <Alert severity="error" sx={{ mb: 2 }}>
              {error}
            </Alert>
          )}
          {sent ? (
            <Alert severity="success" sx={{ mb: 2 }}>
              Si el correo está registrado, recibirás un enlace para restablecer la contraseña.
            </Alert>
          ) : (
            <Box component="form" onSubmit={handleSubmit} sx={{ ...authFormStackSx() }}>
              <CorporateTextField
                fullWidth
                label="Email corporativo"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="username"
              />
              <Button
                fullWidth
                type="submit"
                variant="contained"
                disabled={loading || !email}
                sx={{
                  py: 1.15,
                  fontFamily: typography.fontFamilyDisplay,
                  fontWeight: typography.fontWeight.semibold,
                  boxShadow: 'none',
                  '&:hover': { boxShadow: 'none', bgcolor: colors.primary.light },
                }}
              >
                {loading ? 'Enviando…' : 'Enviar enlace'}
              </Button>
            </Box>
          )}
          <Typography variant="body2" sx={{ mt: 2 }}>
            <Box component={RouterLink} to="/login" sx={{ color: colors.primary.main, textDecoration: 'none' }}>
              Volver al acceso
            </Box>
          </Typography>
        </Box>
      </Paper>
    </Box>
  );
}
