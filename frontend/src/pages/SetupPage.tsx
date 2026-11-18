import { Box, Button, CircularProgress, Divider, TextField, Typography, Alert } from '@mui/material';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { AuthSplitLayout } from '../components/AuthSplitLayout';
import { colors } from '../theme/palette';
import type { SonnyMood } from '../components/sonny/Sonny';

/** Wizard de primer arranque: BD limpia → crea primera empresa + admin. */
export default function SetupPage() {
  const nav = useNavigate();
  const [f, setF] = useState({ empresa: '', slug: '', admin_email: '', admin_name: '', password: '' });
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);
  const [focus, setFocus] = useState<string | null>(null);
  const up = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });

  const mood: SonnyMood = loading ? 'pensando' : err ? 'fallo' : focus === 'password' ? 'no_mira' : focus ? 'escuchando' : 'disponible';

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setLoading(true);
    try {
      await api('/api/setup', { method: 'POST', body: JSON.stringify(f) });
      nav('/login');
    } catch (e2: any) {
      setErr(e2.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthSplitLayout sonnyMood={mood}>
      <Typography sx={{ fontWeight: 300, fontSize: '28px', color: colors.text.strong, letterSpacing: '-0.01em' }}>
        Configuración inicial
      </Typography>
      <Typography variant="body2" color="text.secondary">
        La plataforma está vacía. Crea la primera empresa y su administrador.
      </Typography>

      {err && <Alert severity="error">{err}</Alert>}

      <Box component="form" onSubmit={submit} sx={{ display: 'flex', flexDirection: 'column', gap: 2, mt: 1 }}>
        <TextField fullWidth label="Empresa" value={f.empresa} onChange={up('empresa')} onFocus={() => setFocus('empresa')} onBlur={() => setFocus(null)} size="small" />
        <TextField
          fullWidth
          label="Slug"
          value={f.slug}
          onChange={up('slug')}
          onFocus={() => setFocus('slug')}
          onBlur={() => setFocus(null)}
          size="small"
          helperText="Identificador corto, p. ej. «miempresa»"
        />
        <Divider sx={{ my: 0.5 }}>administrador</Divider>
        <TextField fullWidth label="Nombre" value={f.admin_name} onChange={up('admin_name')} onFocus={() => setFocus('nombre')} onBlur={() => setFocus(null)} size="small" />
        <TextField fullWidth label="Email" type="email" value={f.admin_email} onChange={up('admin_email')} onFocus={() => setFocus('email')} onBlur={() => setFocus(null)} autoComplete="username" size="small" />
        <TextField fullWidth label="Contraseña" type="password" value={f.password} onChange={up('password')} onFocus={() => setFocus('password')} onBlur={() => setFocus(null)} autoComplete="new-password" size="small" />
        <Button
          fullWidth
          type="submit"
          variant="contained"
          disabled={loading || !f.empresa || !f.slug || !f.admin_email || !f.password}
          sx={{ height: 48, mt: 1, borderRadius: '999px', boxShadow: 'none', '&:hover': { boxShadow: 'none' } }}
        >
          {loading ? <CircularProgress size={22} color="inherit" /> : 'Inicializar plataforma'}
        </Button>
      </Box>
    </AuthSplitLayout>
  );
}
