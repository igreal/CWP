import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, Divider, Typography } from '@mui/material';
import { AuthSplitLayout } from '../components/AuthSplitLayout';
import { CorporateTextField } from '../components/ui/CorporateTextField';
import { useAuth } from '../contexts/AuthContext';
import { apiService } from '../services/api';
import { authFormStackSx } from '../theme/surfaceStyles';
import { brandAssets, colors, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';
import { validatePassword } from '../utils/passwordValidator';

export function SetupAdminPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [empresa, setEmpresa] = useState('');
  const [comercial, setComercial] = useState('');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const needs = await apiService.needsFirstAdmin();
        if (!cancelled && !needs) {
          navigate('/login', { replace: true });
        }
      } catch {
        if (!cancelled) {
          navigate('/login', { replace: true });
        }
      } finally {
        if (!cancelled) setChecking(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    const strength = validatePassword(password);
    if (!strength.isValid) {
      setError(strength.errors.join('. '));
      return;
    }
    if (password !== confirmPassword) {
      setError('Las contraseñas no coinciden.');
      return;
    }

    setLoading(true);
    try {
      // 1) primer super_admin (endurece setup hasta que existe uno)
      await apiService.createFirstAdmin({
        email,
        password,
        first_name: firstName.trim(),
        last_name: lastName.trim(),
      });
      // 2) empresa + MCPs + Mini-yo (onboarding completo)
      await apiService.http.post('/api/setup', {
        nombre_empresa: empresa,
        denominacion_comercial: comercial || null,
        email,
        password,
        nombre: firstName.trim(),
        apellidos: lastName.trim(),
      });
      await login(email, password);
      navigate('/app', { replace: true });
    } catch (err) {
      setError(
        errorMessage(err, 'No se ha podido completar el onboarding. Inténtalo de nuevo.'),
      );
    } finally {
      setLoading(false);
    }
  };

  if (checking) return null;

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
        Configurar {brandAssets.productName}
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        La plataforma nace vacía: empresa, administrador y conectores en un paso.
        Después podrás descargar el prompt para generar tus agentes (.cwpkg).
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      <Box component="form" onSubmit={handleSubmit} sx={{ ...authFormStackSx() }}>
        <Typography variant="overline" color="text.secondary">Empresa</Typography>
        <CorporateTextField
          fullWidth
          label="Nombre de la empresa"
          value={empresa}
          onChange={(e) => setEmpresa(e.target.value)}
          required
          helperText="El identificador se deriva del nombre."
        />
        <CorporateTextField
          fullWidth
          label="Denominación comercial (opcional)"
          value={comercial}
          onChange={(e) => setComercial(e.target.value)}
        />
        <Divider sx={{ my: 1 }} />
        <Typography variant="overline" color="text.secondary">Super administrador</Typography>
        <CorporateTextField
          fullWidth
          label="Nombre"
          value={firstName}
          onChange={(e) => setFirstName(e.target.value)}
          autoComplete="given-name"
          required
        />
        <CorporateTextField
          fullWidth
          label="Apellidos"
          value={lastName}
          onChange={(e) => setLastName(e.target.value)}
          autoComplete="family-name"
        />
        <CorporateTextField
          fullWidth
          label="Email corporativo"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="username"
          required
        />
        <CorporateTextField
          fullWidth
          label="Contraseña"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="new-password"
          required
          helperText="Mínimo 8 caracteres, mayúscula, minúscula, número y carácter especial."
        />
        <CorporateTextField
          fullWidth
          label="Confirmar contraseña"
          type="password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          autoComplete="new-password"
          required
        />
        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={loading || !empresa.trim()}
          sx={{ mt: 1 }}
        >
          {loading ? 'Configurando…' : 'Crear plataforma'}
        </Button>
        <Button
          href="/api/setup/prompt-cwpkg"
          variant="text"
          size="small"
          sx={{ alignSelf: 'center' }}
        >
          Descargar prompt para generar .cwpkg
        </Button>
      </Box>
    </AuthSplitLayout>
  );
}
