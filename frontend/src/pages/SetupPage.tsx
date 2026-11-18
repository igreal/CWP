import { Box, Button, Card, CardContent, TextField, Typography } from '@mui/material';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { colors } from '../theme/palette';

/** Wizard de primer arranque: BD limpia → crea primera empresa + admin. */
export default function SetupPage() {
  const nav = useNavigate();
  const [f, setF] = useState({ empresa: '', slug: '', admin_email: '', admin_name: '', password: '' });
  const [err, setErr] = useState('');
  const up = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <Box sx={{ minHeight: '100vh', display: 'grid', placeItems: 'center', bgcolor: colors.surface.warm }}>
      <Card sx={{ width: 420 }}>
        <CardContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, p: 4 }}>
          <Typography variant="h6">Configuración inicial de CWP10</Typography>
          <Typography variant="body2" color="text.secondary">
            La plataforma está vacía. Crea la primera empresa y su administrador.
          </Typography>
          <TextField label="Empresa" value={f.empresa} onChange={up('empresa')} size="small" />
          <TextField label="Slug" value={f.slug} onChange={up('slug')} size="small" />
          <TextField label="Email admin" value={f.admin_email} onChange={up('admin_email')} size="small" />
          <TextField label="Nombre admin" value={f.admin_name} onChange={up('admin_name')} size="small" />
          <TextField label="Contraseña" type="password" value={f.password} onChange={up('password')} size="small" />
          {err && <Typography color="error" variant="body2">{err}</Typography>}
          <Button variant="contained" onClick={async () => {
            try { await api('/api/setup', { method: 'POST', body: JSON.stringify(f) }); nav('/login'); }
            catch (e: any) { setErr(e.message); }
          }}>Inicializar</Button>
        </CardContent>
      </Card>
    </Box>
  );
}
