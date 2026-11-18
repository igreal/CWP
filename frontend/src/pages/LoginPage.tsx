import { Box, Button, CircularProgress, TextField, Typography, Alert } from '@mui/material';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, setToken } from '../api/client';
import { AuthSplitLayout } from '../components/AuthSplitLayout';
import { colors } from '../theme/palette';
import type { SonnyMood } from '../components/sonny/Sonny';

export default function LoginPage({ onLogin }: { onLogin: (profile: string) => void }) {
  const nav = useNavigate();
  const [f, setF] = useState({ tenant_slug: '', email: '', password: '' });
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);
  const [focus, setFocus] = useState<'empresa' | 'email' | 'password' | null>(null);
  const [version, setVersion] = useState('');
  const up = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    fetch('/health')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d?.version && setVersion(d.version))
      .catch(() => {});
  }, []);

  const mood: SonnyMood = loading
    ? 'pensando'
    : err
      ? 'fallo'
      : focus === 'password'
        ? 'no_mira'
        : focus === 'email' && f.email
          ? 'escuchando'
          : 'disponible';

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setLoading(true);
    try {
      const r = await api('/api/auth/login', { method: 'POST', body: JSON.stringify(f) });
      setToken(r.token);
      onLogin(r.user.profile);
      nav('/app/inbox');
    } catch (e2: any) {
      setErr(e2.message || 'Credenciales inválidas o servicio no disponible.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthSplitLayout sonnyMood={mood}>
      <Typography sx={{ fontWeight: 300, fontSize: '28px', color: colors.text.strong, letterSpacing: '-0.01em' }}>
        Acceso a CWP
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: version ? 0 : 2 }}>
        Entra con tu email y contraseña.
      </Typography>
      {version && (
        <Typography sx={{ fontSize: 11, color: colors.text.primary, opacity: 0.5, fontFamily: '"SF Mono","Menlo",monospace' }}>
          CWP · Cognition Workers Platform · v{version}
        </Typography>
      )}

      {err && <Alert severity="error">{err}</Alert>}

      <Box component="form" onSubmit={submit} sx={{ display: 'flex', flexDirection: 'column', gap: 2, mt: 1 }}>
        <TextField
          fullWidth
          label="Empresa (slug)"
          value={f.tenant_slug}
          onChange={up('tenant_slug')}
          onFocus={() => setFocus('empresa')}
          onBlur={() => setFocus(null)}
          autoComplete="organization"
          size="small"
        />
        <TextField
          fullWidth
          label="Email"
          type="email"
          value={f.email}
          onChange={up('email')}
          onFocus={() => setFocus('email')}
          onBlur={() => setFocus(null)}
          autoComplete="username"
          size="small"
        />
        <TextField
          fullWidth
          label="Contraseña"
          type="password"
          value={f.password}
          onChange={up('password')}
          onFocus={() => setFocus('password')}
          onBlur={() => setFocus(null)}
          autoComplete="current-password"
          size="small"
        />
        <Button
          fullWidth
          type="submit"
          variant="contained"
          disabled={loading}
          sx={{ height: 48, mt: 1, borderRadius: '999px', boxShadow: 'none', '&:hover': { boxShadow: 'none' } }}
        >
          {loading ? <CircularProgress size={22} color="inherit" /> : 'Entrar'}
        </Button>
      </Box>
    </AuthSplitLayout>
  );
}
