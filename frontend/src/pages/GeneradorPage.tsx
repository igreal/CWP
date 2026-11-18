import { useState } from 'react';
import {
  Alert,
  Box,
  Chip,
  Divider,
  TextField,
  Typography,
} from '@mui/material';
import AutoFixHighIcon from '@mui/icons-material/AutoFixHigh';
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined';
import { CorporateButton, PageHeader } from '../components/ui';
import { apiService } from '../services/api';
import { errorMessage } from '../utils/errorMessage';

type Plan = {
  resumen?: string;
  notas?: string;
  agentes?: Array<Record<string, unknown>>;
};

type AplicarOut = { creados: string[]; actualizados: string[]; avisos: string[] };

export function GeneradorPage() {
  const [descripcion, setDescripcion] = useState('');
  const [ficheros, setFicheros] = useState<{ nombre: string; contenido: string }[]>([]);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [result, setResult] = useState<AplicarOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const addFiles = async (files: FileList | null) => {
    if (!files) return;
    const out: { nombre: string; contenido: string }[] = [];
    for (const f of Array.from(files).slice(0, 8)) {
      try {
        out.push({ nombre: f.name, contenido: await f.text() });
      } catch {
        /* fichero binario: se ignora */
      }
    }
    setFicheros((prev) => [...prev, ...out]);
  };

  const generar = async () => {
    setBusy(true);
    setError('');
    setPlan(null);
    setResult(null);
    try {
      const { data } = await apiService.http.post('/generador/plan', { descripcion, ficheros });
      setPlan(data);
    } catch (err) {
      setError(errorMessage(err, 'No se pudo generar el plan.'));
    } finally {
      setBusy(false);
    }
  };

  const aplicar = async () => {
    if (!plan) return;
    setBusy(true);
    setError('');
    try {
      const { data } = await apiService.http.post('/generador/aplicar', { plan });
      setResult(data);
    } catch (err) {
      setError(errorMessage(err, 'No se pudo aplicar el plan.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box sx={{ p: 3, maxWidth: 920, mx: 'auto', display: 'flex', flexDirection: 'column', gap: 2 }}>
      <PageHeader
        title="Generador de agentes"
        subtitle="Describe un proceso de negocio y el LLM propone agentes, skills y conectores. Tú revisas y aplicas."
      />

      {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}

      <TextField
        label="Descripción del proceso de negocio"
        placeholder="p. ej.: Cada viernes se reciben facturas por correo, se validan contra pedidos, se contabilizan y se archivan…"
        multiline
        minRows={5}
        value={descripcion}
        onChange={(e) => setDescripcion(e.target.value)}
        fullWidth
      />

      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <CorporateButton component="label" size="small" startIcon={<UploadFileOutlinedIcon />}>
          Adjuntar ficheros
          <input hidden type="file" multiple onChange={(e) => void addFiles(e.target.files)} />
        </CorporateButton>
        {ficheros.map((f) => (
          <Chip
            key={f.nombre}
            size="small"
            label={f.nombre}
            onDelete={() => setFicheros(ficheros.filter((x) => x.nombre !== f.nombre))}
          />
        ))}
        <Box sx={{ flex: 1 }} />
        <CorporateButton
          colorVariant="primary"
          startIcon={<AutoFixHighIcon />}
          disabled={busy || descripcion.trim().length < 20}
          onClick={() => void generar()}
        >
          {busy ? 'Generando…' : 'Generar plan'}
        </CorporateButton>
      </Box>

      {plan && (
        <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2, p: 2 }}>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>Plan propuesto</Typography>
          {plan.resumen && <Typography variant="body2" sx={{ mb: 1.5 }}>{plan.resumen}</Typography>}
          {(plan.agentes || []).map((a, i) => (
            <Box key={i} sx={{ mb: 1.5 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>
                {String(a.icono || '')} {String(a.nombre || 'Agente')}{' '}
                <Chip size="small" label={String(a.accion || 'crear')} sx={{ ml: 0.5 }} />
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {String(a.mision || '')}
              </Typography>
              <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mt: 0.5 }}>
                {(a.skills_existentes as string[] | undefined || []).map((s) => (
                  <Chip key={s} size="small" variant="outlined" label={`skill: ${s}`} />
                ))}
                {(a.skills_nuevas as { slug?: string }[] | undefined || []).map((s, j) => (
                  <Chip key={j} size="small" color="primary" variant="outlined" label={`nueva: ${s.slug || s}`} />
                ))}
                {(a.tools_mcp as { conector?: string }[] | undefined || []).map((t, j) => (
                  <Chip key={j} size="small" variant="outlined" label={`mcp: ${t.conector}`} />
                ))}
              </Box>
            </Box>
          ))}
          {plan.notas && (
            <Alert severity="info" sx={{ mt: 1 }}>{plan.notas}</Alert>
          )}
          <Divider sx={{ my: 1.5 }} />
          <CorporateButton colorVariant="primary" disabled={busy} onClick={() => void aplicar()}>
            {busy ? 'Aplicando…' : 'Aplicar plan'}
          </CorporateButton>
        </Box>
      )}

      {result && (
        <Alert severity="success">
          Agentes creados: {result.creados.join(', ') || '—'} · actualizados: {result.actualizados.join(', ') || '—'}
          {result.avisos.length > 0 && ` · Avisos: ${result.avisos.join(' | ')}`}
        </Alert>
      )}
    </Box>
  );
}
