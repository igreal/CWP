import { useEffect, useState } from 'react';
import { Link as RouterLink, useNavigate, useLocation } from 'react-router-dom';
import { Box, Button, CircularProgress, Divider, Typography, Alert } from '@mui/material';
import { AuthSplitLayout } from '../components/AuthSplitLayout';
import { useAuth } from '../contexts/AuthContext';
import { CorporateTextField } from '../components/ui/CorporateTextField';
import { apiService } from '../services/api';
import { authFormStackSx } from '../theme/surfaceStyles';
import { brandAssets, colors, typography } from '../theme/designTokens';

const IS_DEMO = import.meta.env.VITE_DEMO_MODE === 'true';

const OAUTH_ERROR_MESSAGES: Record<string, string> = {
  access_denied: 'El acceso con Microsoft fue cancelado o denegado.',
  invalid_state: 'La sesión de Microsoft expiró. Inténtalo de nuevo.',
  missing_code: 'Microsoft no devolvió un código de autorización.',
  microsoft_error: 'No se pudo completar el inicio de sesión con Microsoft.',
  domain_blocked: 'Esa cuenta no pertenece a un dominio autorizado.',
  account_disabled: 'La cuenta está desactivada. Contacta con un administrador.',
  user_not_provisioned: 'Tu cuenta aún no está dada de alta en CWP.',
  role_missing: 'No hay un rol por defecto para cuentas nuevas. Contacta con un administrador.',
};

const MicrosoftGlyph: React.FC = () => (
  <Box
    component="span"
    sx={{
      display: 'grid',
      gridTemplateColumns: 'repeat(2, 8px)',
      gridTemplateRows: 'repeat(2, 8px)',
      gap: '2px',
      mr: 1,
    }}
  >
    <Box sx={{ width: 8, height: 8, bgcolor: '#f25022', borderRadius: 0.5 }} />
    <Box sx={{ width: 8, height: 8, bgcolor: '#7fba00', borderRadius: 0.5 }} />
    <Box sx={{ width: 8, height: 8, bgcolor: '#00a4ef', borderRadius: 0.5 }} />
    <Box sx={{ width: 8, height: 8, bgcolor: '#ffb900', borderRadius: 0.5 }} />
  </Box>
);

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState(IS_DEMO ? 'admin@cognitionworkers.com' : '');
  const [password, setPassword] = useState(IS_DEMO ? 'CwpAdmin2026#' : '');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [oauthLoading, setOauthLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const needs = await apiService.needsFirstAdmin();
        if (!cancelled && needs) {
          navigate('/setup', { replace: true });
        }
      } catch {
        // Si el backend no responde, se deja el login habitual.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [navigate]);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const oauthError = params.get('oauth_error');
    if (!oauthError) return;
    setError(OAUTH_ERROR_MESSAGES[oauthError] || 'No se pudo iniciar sesión con Microsoft.');
    navigate('/login', { replace: true });
  }, [location.search, navigate]);

  const handleMicrosoftLogin = async () => {
    setError('');
    setOauthLoading(true);
    try {
      const { authorization_url } = await apiService.getMicrosoftOAuthUrl();
      window.location.href = authorization_url;
    } catch {
      setOauthLoading(false);
      setError('No se pudo iniciar el acceso con Microsoft.');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(email, password);
      navigate('/app', { replace: true });
    } catch {
      setError('Credenciales inválidas o servicio no disponible.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthSplitLayout>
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
        Acceso a {brandAssets.productName}
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Entra con tu cuenta corporativa de Microsoft.
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      <Button
        fullWidth
        variant="contained"
        disabled={oauthLoading}
        onClick={handleMicrosoftLogin}
        startIcon={oauthLoading ? undefined : <MicrosoftGlyph />}
        sx={{
          py: 1.15,
          mb: 2.5,
          borderRadius: '4.8px',
          fontFamily: typography.fontFamilyDisplay,
          fontWeight: typography.fontWeight.semibold,
          boxShadow: 'none',
          '&:hover': { boxShadow: 'none', bgcolor: colors.primary.light },
        }}
      >
        {oauthLoading ? (
          <CircularProgress size={22} color="inherit" />
        ) : (
          'Continuar con Microsoft'
        )}
      </Button>

      <Divider sx={{ mb: 2.5, color: colors.text.tertiary, fontSize: 12 }}>o con email</Divider>

      <Box component="form" onSubmit={handleSubmit} sx={{ ...authFormStackSx() }}>
        <CorporateTextField
          fullWidth
          label="Email corporativo"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="username"
        />
        <CorporateTextField
          fullWidth
          label="Contraseña"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="current-password"
        />
        <Typography variant="body2" sx={{ textAlign: 'right' }}>
          <Box
            component={RouterLink}
            to="/recuperar-password"
            sx={{ color: colors.primary.main, textDecoration: 'none' }}
          >
            ¿Olvidaste la contraseña?
          </Box>
        </Typography>
        <Button
          fullWidth
          type="submit"
          variant="outlined"
          disabled={loading || oauthLoading}
          sx={{
            py: 1.15,
            borderRadius: '4.8px',
            fontFamily: typography.fontFamilyDisplay,
            fontWeight: typography.fontWeight.semibold,
            boxShadow: 'none',
            '&:hover': { boxShadow: 'none' },
          }}
        >
          {loading ? 'Entrando…' : 'Entrar'}
        </Button>
      </Box>
    </AuthSplitLayout>
  );
}
