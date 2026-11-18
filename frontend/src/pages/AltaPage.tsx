import {
  Alert,
  Box,
  Button,
  Checkbox,
  CircularProgress,
  FormControlLabel,
  MenuItem,
  Paper,
  TextField,
  Typography,
} from '@mui/material';
import CheckIcon from '@mui/icons-material/Check';
import { useEffect, useMemo, useRef, useState } from 'react';
import { CwpLogo } from '../components/CwpLogo';
import { ThemeMenuButton } from '../components/ThemeMenuButton';
import { brandAssets, colors, typography } from '../theme/designTokens';
import { PlanInfo, PlatformInfo, Template, formatEuros, formatTokens, platformApi } from '../services/platformApi';
import { errorMessage } from '../utils/errorMessage';

function slugify(v: string): string {
  return v
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40);
}

/** Página pública: planes y alta de empresa (dominio raíz de la plataforma). */
export function AltaPage() {
  const [info, setInfo] = useState<PlatformInfo | null>(null);
  const [plans, setPlans] = useState<PlanInfo[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [plan, setPlan] = useState('');
  const [form, setForm] = useState({ empresa: '', slug: '', nombre: '', apellidos: '', email: '', password: '', plantilla: '' });
  const [slugTouched, setSlugTouched] = useState(false);
  const [slugState, setSlugState] = useState<{ ok: boolean; msg: string } | null>(null);
  const [acepta, setAcepta] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState<{ url: string; dias: number } | null>(null);
  const formRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    platformApi.info().then(setInfo).catch(() => setInfo(null));
    platformApi
      .plans()
      .then((p) => {
        setPlans(p);
        const qp = new URLSearchParams(window.location.search).get('plan');
        setPlan(qp && p.some((x) => x.code === qp) ? qp : p[Math.min(1, p.length - 1)]?.code || '');
      })
      .catch(() => setPlans([]));
    platformApi.templates().then(setTemplates).catch(() => setTemplates([]));
  }, []);

  useEffect(() => {
    if (!slugTouched) setForm((f) => ({ ...f, slug: slugify(f.empresa) }));
  }, [form.empresa, slugTouched]);

  useEffect(() => {
    if (form.slug.length < 3) {
      setSlugState(null);
      return;
    }
    const id = setTimeout(() => {
      platformApi
        .slugAvailable(form.slug)
        .then((r) => setSlugState({ ok: r.available, msg: r.available ? 'Disponible' : r.reason || 'No disponible' }))
        .catch(() => setSlugState(null));
    }, 350);
    return () => clearTimeout(id);
  }, [form.slug]);

  const domain = info?.base_domain || window.location.host;
  const selected = useMemo(() => plans.find((p) => p.code === plan), [plans, plan]);

  const submit = async () => {
    setError('');
    setBusy(true);
    try {
      const r = await platformApi.signup({
        empresa: form.empresa.trim(),
        slug: form.slug,
        nombre: form.nombre.trim(),
        apellidos: form.apellidos.trim() || undefined,
        email: form.email.trim(),
        password: form.password,
        plan,
        plantilla: form.plantilla || undefined,
        acepta_condiciones: acepta,
      });
      if (r.checkout_url) {
        window.location.href = r.checkout_url;
        return;
      }
      setDone({ url: r.url, dias: r.prueba_dias });
    } catch (e) {
      setError(errorMessage(e, 'No se pudo completar el alta.'));
    } finally {
      setBusy(false);
    }
  };

  const valid =
    form.empresa.trim().length >= 2 &&
    form.slug.length >= 3 &&
    slugState?.ok !== false &&
    form.nombre.trim() &&
    /.+@.+\..+/.test(form.email) &&
    form.password.length >= 8 &&
    plan &&
    acepta;

  return (
    <Box sx={{ minHeight: '100vh', bgcolor: colors.background.default }}>
      <Box sx={{ display: 'flex', alignItems: 'center', px: { xs: 2, md: 8 }, py: 3, gap: 2 }}>
        <CwpLogo height={26} />
        <Box sx={{ flex: 1 }} />
        <ThemeMenuButton />
        <Button href="/login">Acceder</Button>
      </Box>

      <Box sx={{ maxWidth: 1100, mx: 'auto', px: { xs: 2, md: 4 }, pb: 10 }}>
        <Typography sx={{ fontFamily: typography.fontFamilyDisplay, fontWeight: 300, fontSize: { xs: 30, md: 44 }, mt: 4, lineHeight: 1.15 }}>
          Tu empresa, con un equipo de agentes de IA gobernados
        </Typography>
        <Typography color="text.secondary" sx={{ mt: 2, maxWidth: 720, fontSize: 17 }}>
          {brandAssets.productName} organiza tu organigrama, tus procesos y un equipo de agentes que trabajan con tu
          correo, tus hojas, tus documentos y tu contabilidad, siempre con aprobación humana y auditoría completa.
        </Typography>

        {info && !info.signup_enabled && (
          <Alert severity="info" sx={{ mt: 4 }}>
            El alta online no está abierta todavía. Escríbenos y te daremos acceso.
          </Alert>
        )}

        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: `repeat(${Math.max(plans.length, 1)}, 1fr)` }, gap: 2, mt: 6 }}>
          {plans.map((p) => {
            const active = p.code === plan;
            return (
              <Paper
                key={p.code}
                variant="outlined"
                onClick={() => setPlan(p.code)}
                sx={{ p: 3, cursor: 'pointer', borderWidth: active ? 2 : 1, borderColor: active ? 'primary.main' : undefined }}
              >
                <Typography variant="h6">{p.name}</Typography>
                <Typography sx={{ fontSize: 32, fontWeight: 300, my: 1 }}>
                  {formatEuros(p.price_month_cents, p.currency)}
                  <Typography component="span" color="text.secondary">
                    {' '}
                    /mes
                  </Typography>
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ minHeight: 44 }}>
                  {p.description}
                </Typography>
                {[
                  `${p.max_users ?? 'Usuarios ilimitados'}${p.max_users ? ' usuarios' : ''}`,
                  `${p.max_agents ?? 'Agentes ilimitados'}${p.max_agents ? ' agentes de IA' : ''}`,
                  `${formatTokens(p.monthly_tokens)} tokens de IA al mes`,
                  p.trial_days ? `${p.trial_days} días de prueba` : null,
                ]
                  .filter(Boolean)
                  .map((f) => (
                    <Box key={f as string} sx={{ display: 'flex', gap: 1, alignItems: 'center', mt: 1 }}>
                      <CheckIcon fontSize="small" color="primary" />
                      <Typography variant="body2">{f}</Typography>
                    </Box>
                  ))}
                <Button
                  fullWidth
                  variant={active ? 'contained' : 'outlined'}
                  sx={{ mt: 3 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    setPlan(p.code);
                    formRef.current?.scrollIntoView({ behavior: 'smooth' });
                  }}
                  disabled={info ? !info.signup_enabled : false}
                >
                  Empezar
                </Button>
              </Paper>
            );
          })}
        </Box>

        {info?.signup_enabled && (
          <Paper ref={formRef} variant="outlined" sx={{ p: { xs: 2, md: 4 }, mt: 6, maxWidth: 720, mx: 'auto' }}>
            {done ? (
              <Box sx={{ textAlign: 'center', py: 4 }}>
                <Typography variant="h5">¡Empresa creada!</Typography>
                <Typography color="text.secondary" sx={{ my: 2 }}>
                  {done.dias ? `Tienes ${done.dias} días de prueba. ` : ''}Entra con tu email y contraseña en la dirección de tu
                  empresa:
                </Typography>
                <Button variant="contained" href={done.url}>
                  {done.url.replace(/\/login$/, '')}
                </Button>
              </Box>
            ) : (
              <>
                <Typography variant="h5" sx={{ mb: 3 }}>
                  Crea tu empresa{selected ? ` · plan ${selected.name}` : ''}
                </Typography>
                {error && (
                  <Alert severity="error" sx={{ mb: 2 }}>
                    {error}
                  </Alert>
                )}
                <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
                  <TextField
                    label="Nombre de la empresa"
                    value={form.empresa}
                    onChange={(e) => setForm({ ...form, empresa: e.target.value })}
                    sx={{ gridColumn: '1 / -1' }}
                  />
                  <TextField
                    label="Dirección de acceso"
                    value={form.slug}
                    onChange={(e) => {
                      setSlugTouched(true);
                      setForm({ ...form, slug: slugify(e.target.value) });
                    }}
                    sx={{ gridColumn: '1 / -1' }}
                    InputProps={{ endAdornment: <Typography color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>.{domain}</Typography> }}
                    error={slugState?.ok === false}
                    helperText={slugState?.msg || 'Letras minúsculas, números y guiones.'}
                  />
                  <TextField label="Tu nombre" value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} />
                  <TextField label="Apellidos" value={form.apellidos} onChange={(e) => setForm({ ...form, apellidos: e.target.value })} />
                  <TextField label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} autoComplete="email" />
                  <TextField
                    label="Contraseña"
                    type="password"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    autoComplete="new-password"
                    helperText="Mínimo 8 caracteres, con mayúsculas, números y símbolos."
                  />
                  {templates.length > 1 && (
                    <TextField
                      select
                      label="Empezar con"
                      value={form.plantilla}
                      onChange={(e) => setForm({ ...form, plantilla: e.target.value })}
                      sx={{ gridColumn: '1 / -1' }}
                      SelectProps={{ displayEmpty: true }}
                      InputLabelProps={{ shrink: true }}
                      helperText="Una plantilla crea el organigrama, los procesos, los agentes y el conocimiento de tu sector."
                    >
                      {templates.map((t) => (
                        <MenuItem key={t.code || 'vacia'} value={t.code}>
                          {t.name}
                        </MenuItem>
                      ))}
                    </TextField>
                  )}
                </Box>
                <FormControlLabel
                  sx={{ mt: 2 }}
                  control={<Checkbox checked={acepta} onChange={(e) => setAcepta(e.target.checked)} />}
                  label="Acepto las condiciones del servicio y la política de privacidad."
                />
                <Button fullWidth size="large" variant="contained" sx={{ mt: 2 }} disabled={!valid || busy} onClick={submit}>
                  {busy ? <CircularProgress size={22} color="inherit" /> : info?.stripe && selected?.price_month_cents ? 'Continuar al pago' : 'Crear empresa'}
                </Button>
                {info?.stripe && selected?.trial_days ? (
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1, textAlign: 'center' }}>
                    No se cobra nada durante los {selected.trial_days} días de prueba. Puedes cancelar cuando quieras.
                  </Typography>
                ) : null}
              </>
            )}
          </Paper>
        )}
      </Box>
    </Box>
  );
}
