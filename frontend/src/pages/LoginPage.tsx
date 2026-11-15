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
  magic_invalid: 'El enlace de acceso no es válido. Solicita uno nuevo.',
  magic_expired: 'El enlace de acceso ha caducado o ya se usó. Solicita uno nuevo.',
  magic_inactive: 'La cuenta está desactivada. Contacta con un administrador.',
  magic_not_member: 'Tu cuenta no pertenece a esta empresa.',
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
  const [focus, setFocus] = useState<'email' | 'password' | null>(null);
  const [appVersion, setAppVersion] = useState('');
  const [magicMode, setMagicMode] = useState(false);
  const [magicSent, setMagicSent] = useState<{ devLink?: string } | null>(null);
  const [magicLoading, setMagicLoading] = useState(false);

  useEffect(() => {
    fetch('/health')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d?.version && setAppVersion(d.version))
      .catch(() => {});
  }, []);
  const [oauthLoading, setOauthLoading] = useState(false);
  const [oauthEnabled, setOauthEnabled] = useState(false);
  const [empresas, setEmpresas] = useState<{ slug: string; nombre: string; url: string }[]>([]);

  useEffect(() => {
    apiService
      .getMicrosoftOAuthStatus()
      .then(setOauthEnabled)
      .catch(() => setOauthEnabled(false));
  }, []);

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
    setEmpresas([]);
    setLoading(true);
    try {
      await login(email, password);
      navigate('/app', { replace: true });
    } catch (err) {
      const resp = (err as { response?: { status?: number; data?: { detail?: unknown } } }).response;
      const detail = resp?.data?.detail as { message?: string; empresas?: { slug: string; nombre: string; url: string }[] } | string | undefined;
      if (resp && (resp.status === 409 || resp.status === 403) && detail && typeof detail === 'object') {
        setEmpresas(detail.empresas || []);
        setError(detail.message || 'No perteneces a esta empresa.');
      } else if (resp?.status === 402) {
        setError('La suscripción de esta empresa no está activa. Contacta con su responsable.');
      } else {
        setError('Credenciales inválidas o servicio no disponible.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleMagicLink = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setMagicLoading(true);
    try {
      const res = await apiService.requestMagicLink(email.trim());
      setMagicSent({ devLink: res.dev_link });
    } catch {
      setError('No se pudo enviar el enlace. Intenta más tarde.');
    } finally {
      setMagicLoading(false);
    }
  };

  return (
    <AuthSplitLayout
      sonnyMood={
        loading ? 'pensando' : focus === 'password' ? 'no_mira' : error ? 'fallo' : focus === 'email' && email ? 'escuchando' : 'disponible'
      }
    >
      <Typography
        sx={{
          fontFamily: typography.fontFamilyDisplay,
          fontWeight: 300,
          fontSize: '28px',
          color: colors.text.primary,
          letterSpacing: '-0.01em',
          mb: 1,
        }}
      >
        Acceso a {brandAssets.productName}
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: appVersion ? 1 : 6 }}>
        {oauthEnabled ? 'Entra con tu cuenta corporativa o con tu email.' : 'Entra con tu email y contraseña.'}
      </Typography>
      {appVersion && (
        <Typography sx={{ fontSize: 11, color: colors.text.tertiary, fontFamily: typography.fontFamilyMono, mb: 5 }}>
          CWP · Cognition Workers Platform · v{appVersion}
        </Typography>
      )}

      {error && (
        <Alert severity={empresas.length ? 'info' : 'error'} sx={{ mb: 2, '& .MuiAlert-message': { width: '100%', display: 'block' } }}>
          <Box>{error}</Box>
          {empresas.length > 0 && (
            <Box component="ul" sx={{ m: 0, mt: 1, pl: 2.5 }}>
              {empresas.map((e) => (
                <li key={e.slug}>
                  <Box component="a" href={e.url} sx={{ color: 'inherit', fontWeight: 600 }}>
                    {e.nombre}
                  </Box>
                </li>
              ))}
            </Box>
          )}
        </Alert>
      )}

      {oauthEnabled && (
      <>
      <Button
        fullWidth
        variant="contained"
        disabled={oauthLoading}
        onClick={handleMicrosoftLogin}
        startIcon={oauthLoading ? undefined : <MicrosoftGlyph />}
        sx={{
          py: 1.15,
          mb: 2.5,
          borderRadius: '999px',
          boxShadow: 'none',
          '&:hover': { boxShadow: 'none', bgcolor: colors.primary.dark },
        }}
      >
        {oauthLoading ? (
          <CircularProgress size={22} color="inherit" />
        ) : (
          'Continuar con Microsoft'
        )}
      </Button>

      <Divider sx={{ mb: 2.5, color: colors.text.tertiary, fontSize: 12 }}>o con email</Divider>
      </>
      )}

      {magicSent ? (
        <Box>
          <Alert severity="success" sx={{ mb: 2 }}>
            Revisa tu correo: si el email está registrado te llega un enlace de acceso (caduca en 15 min).
          </Alert>
          {magicSent.devLink && (
            <Alert severity="info" sx={{ mb: 2 }}>
              <Typography variant="body2" sx={{ mb: 1 }}>Entorno sin SMTP — enlace de desarrollo:</Typography>
              <Box component="a" href={magicSent.devLink} sx={{ wordBreak: 'break-all', color: 'inherit', fontWeight: 600 }}>
                {magicSent.devLink}
              </Box>
            </Alert>
          )}
          <Button
            fullWidth
            variant="text"
            onClick={() => { setMagicSent(null); setMagicMode(false); }}
            sx={{ mt: 1 }}
          >
            Volver al acceso
          </Button>
        </Box>
      ) : magicMode ? (
        <Box component="form" onSubmit={handleMagicLink} sx={{ ...authFormStackSx() }}>
          <Typography variant="body2" color="text.secondary">
            Te enviamos un enlace de un solo uso para entrar sin contraseña.
          </Typography>
          <CorporateTextField
            fullWidth
            label="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            onFocus={() => setFocus('email')}
            onBlur={() => setFocus(null)}
            autoComplete="username"
          />
          <Button
            fullWidth
            type="submit"
            variant="contained"
            disabled={magicLoading || !email.trim()}
            sx={{
              height: 48,
              mt: 2,
              borderRadius: '999px',
              boxShadow: 'none',
              '&:hover': { boxShadow: 'none', bgcolor: colors.primary.dark },
            }}
          >
            {magicLoading ? 'Enviando…' : 'Enviarme enlace'}
          </Button>
          <Typography variant="body2" sx={{ textAlign: 'center' }}>
            <Box
              component="button"
              type="button"
              onClick={() => setMagicMode(false)}
              sx={{
                background: 'none',
                border: 'none',
                p: 0,
                cursor: 'pointer',
                font: 'inherit',
                color: colors.text.secondary,
                '&:hover': { color: colors.text.primary },
              }}
            >
              Entrar con contraseña
            </Box>
          </Typography>
        </Box>
      ) : (
      <Box component="form" onSubmit={handleSubmit} sx={{ ...authFormStackSx() }}>
        <CorporateTextField
          fullWidth
          label="Email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          onFocus={() => setFocus('email')}
          onBlur={() => setFocus(null)}
          autoComplete="username"
        />
        <CorporateTextField
          fullWidth
          label="Contraseña"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onFocus={() => setFocus('password')}
          onBlur={() => setFocus(null)}
          autoComplete="current-password"
        />
        <Typography variant="body2" sx={{ textAlign: 'right' }}>
          <Box
            component={RouterLink}
            to="/recuperar-password"
            sx={{ color: colors.text.secondary, textDecoration: 'none', '&:hover': { color: colors.text.primary } }}
          >
            ¿Olvidaste la contraseña?
          </Box>
        </Typography>
        <Button
          fullWidth
          type="submit"
          variant="contained"
          disabled={loading || oauthLoading}
          sx={{
            height: 48,
            mt: 2,
            borderRadius: '999px',
            boxShadow: 'none',
            '&:hover': { boxShadow: 'none', bgcolor: colors.primary.dark },
          }}
        >
          {loading ? 'Entrando…' : 'Entrar'}
        </Button>
        <Typography variant="body2" sx={{ textAlign: 'center' }}>
          <Box
            component="button"
            type="button"
            onClick={() => setMagicMode(true)}
            sx={{
              background: 'none',
              border: 'none',
              p: 0,
              cursor: 'pointer',
              font: 'inherit',
              color: colors.text.secondary,
              '&:hover': { color: colors.text.primary },
            }}
          >
            Entrar con enlace de acceso
          </Box>
        </Typography>
      </Box>
      )}
    </AuthSplitLayout>
  );
}
