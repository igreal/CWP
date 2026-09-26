import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, Typography } from '@mui/material';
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
      await apiService.createFirstAdmin({
        email,
        password,
        first_name: firstName.trim(),
        last_name: lastName.trim(),
      });
      await login(email, password);
      navigate('/app', { replace: true });
    } catch (err) {
      setError(
        errorMessage(err, 'No se ha podido crear el administrador. Inténtalo de nuevo.'),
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
        Crear administrador
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        No hay administrador en {brandAssets.productName}. Crea el primer usuario con acceso
        completo a la plataforma.
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      <Box component="form" onSubmit={handleSubmit} sx={{ ...authFormStackSx() }}>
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
          required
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
          fullWidth
          type="submit"
          variant="contained"
          disabled={loading || !firstName || !lastName || !email || !password || !confirmPassword}
          sx={{
            py: 1.15,
            borderRadius: '4.8px',
            fontFamily: typography.fontFamilyDisplay,
            fontWeight: typography.fontWeight.semibold,
            boxShadow: 'none',
            '&:hover': { boxShadow: 'none', bgcolor: colors.primary.light },
          }}
        >
          {loading ? 'Creando…' : 'Crear administrador'}
        </Button>
      </Box>
    </AuthSplitLayout>
  );
}
