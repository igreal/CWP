import { Box, Button, Card, CardContent, TextField, Typography } from '@mui/material';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, setToken } from '../api/client';
import { colors } from '../theme/palette';

export default function LoginPage({ onLogin }: { onLogin: (profile: string) => void }) {
  const nav = useNavigate();
  const [f, setF] = useState({ tenant_slug: '', email: '', password: '' });
  const [err, setErr] = useState('');
  const up = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <Box sx={{ minHeight: '100vh', display: 'grid', placeItems: 'center', bgcolor: colors.surface.warm }}>
      <Card sx={{ width: 380 }}>
        <CardContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, p: 4 }}>
          <Typography variant="h6">CWP10</Typography>
          <TextField label="Empresa (slug)" value={f.tenant_slug} onChange={up('tenant_slug')} size="small" />
          <TextField label="Email" value={f.email} onChange={up('email')} size="small" />
          <TextField label="Contraseña" type="password" value={f.password} onChange={up('password')} size="small" />
          {err && <Typography color="error" variant="body2">{err}</Typography>}
          <Button variant="contained" onClick={async () => {
            try {
              const r = await api('/api/auth/login', { method: 'POST', body: JSON.stringify(f) });
              setToken(r.token); onLogin(r.user.profile); nav('/app/inbox');
            } catch (e: any) { setErr(e.message); }
          }}>Entrar</Button>
        </CardContent>
      </Card>
    </Box>
  );
}
