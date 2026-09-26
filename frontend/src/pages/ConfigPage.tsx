import {
  Box,
  Button,
  Chip,
  CircularProgress,
  Divider,
  Paper,
  TextField,
  Typography,
} from '@mui/material';
import { useCallback, useEffect, useState } from 'react';
import { apiService } from '../services/api';
import { kirilTokens } from '../constants/nav';
import type { LlmPriceVersion, PlatformRuntime } from '../types/platform';
import { useAuth } from '../contexts/AuthContext';
import { canEditPage } from '../utils/pagePermissions';
import { errorMessage } from '../utils/errorMessage';

import { typeScale } from '../theme/designTokens';

type KnobKey =
  | 'chat_llm_max_tool_rounds'
  | 'chat_llm_max_tools_per_round'
  | 'chat_llm_max_tokens'
  | 'chat_llm_tool_result_max_chars'
  | 'runs_max_rounds_per_advance'
  | 'runs_max_rounds_per_advance_min'
  | 'runs_max_rounds_per_advance_max'
  | 'runs_default_max_turns'
  | 'runs_control_reminder_rounds_before_limit'
  | 'runs_control_text_only_extra_rounds'
  | 'cycle_tool_result_max_chars'
  | 'runs_close_grace_hours'
  | 'knowledge_read_max_chars';

type KnobField = { key: KnobKey; label: string; hint: string };

const CHAT_KNOBS: KnobField[] = [
  {
    key: 'chat_llm_max_tool_rounds',
    label: 'Rondas de tools por mensaje',
    hint: 'Cuántas veces el chat puede llamar tools antes de responder.',
  },
  {
    key: 'chat_llm_max_tools_per_round',
    label: 'Tools por ronda',
    hint: 'Máximo de tools en un mismo turno del modelo.',
  },
  {
    key: 'chat_llm_max_tokens',
    label: 'Tokens de respuesta',
    hint: 'Tope de tokens que puede generar el modelo en chat.',
  },
  {
    key: 'chat_llm_tool_result_max_chars',
    label: 'Tope de un resultado de tool (chat)',
    hint: 'Caracteres que se reinyectan al modelo. El dato completo se guarda.',
  },
];

const CYCLE_KNOBS: KnobField[] = [
  {
    key: 'runs_max_rounds_per_advance',
    label: 'Rondas por avance',
    hint: 'Rondas de modelo entre dos paradas. Es el tope que aplica a todos los agentes.',
  },
  {
    key: 'runs_max_rounds_per_advance_min',
    label: 'Mínimo de rondas',
    hint: 'Suelo si alguien fija un valor por agente.',
  },
  {
    key: 'runs_max_rounds_per_advance_max',
    label: 'Máximo de rondas',
    hint: 'Techo si alguien fija un valor por agente.',
  },
  {
    key: 'runs_default_max_turns',
    label: 'Turnos por ciclo',
    hint: 'Presupuesto total de llamadas al modelo en un ciclo.',
  },
  {
    key: 'runs_control_reminder_rounds_before_limit',
    label: 'Aviso antes del tope',
    hint: 'Rondas de antelación del recordatorio. 0 = solo en la última.',
  },
  {
    key: 'runs_control_text_only_extra_rounds',
    label: 'Ronda extra',
    hint: 'Una ronda más si el último turno fue texto o escritura de producto.',
  },
  {
    key: 'cycle_tool_result_max_chars',
    label: 'Tope de un resultado de tool (ciclo)',
    hint: 'Caracteres reinyectados al modelo. El JSON completo queda en el paso.',
  },
  {
    key: 'runs_close_grace_hours',
    label: 'Gracia de cierre (horas)',
    hint: 'Tiempo para confirmar o cancelar un cierre propuesto.',
  },
  {
    key: 'knowledge_read_max_chars',
    label: 'Tope de lectura de knowledge',
    hint: 'Caracteres de un documento que ve el modelo.',
  },
];

const ALL_KNOBS = [...CHAT_KNOBS, ...CYCLE_KNOBS];

function knobsFromRuntime(rt: PlatformRuntime): Record<KnobKey, string> {
  return Object.fromEntries(ALL_KNOBS.map((field) => [field.key, String(rt[field.key])])) as Record<
    KnobKey,
    string
  >;
}

function FlagRow({ label, value, hint }: { label: string; value: boolean | string | number; hint?: string }) {
  const display =
    typeof value === 'boolean' ? (
      <Chip size="small" label={value ? 'Activo' : 'Inactivo'} color={value ? 'success' : 'default'} />
    ) : (
      <Typography sx={{ fontFamily: 'monospace', fontSize: typeScale.body }}>{String(value)}</Typography>
    );
  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 2, py: 1.25 }}>
      <Box>
        <Typography sx={{ fontSize: typeScale.body, fontWeight: 600 }}>{label}</Typography>
        {hint && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mt: 0.25 }}>{hint}</Typography>
        )}
      </Box>
      {display}
    </Box>
  );
}

function KnobEditor({
  fields,
  values,
  disabled,
  onChange,
}: {
  fields: KnobField[];
  values: Record<KnobKey, string>;
  disabled: boolean;
  onChange: (key: KnobKey, value: string) => void;
}) {
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 1.5, mt: 1.5 }}>
      {fields.map((field) => (
        <TextField
          key={field.key}
          size="small"
          type="number"
          label={field.label}
          value={values[field.key] ?? ''}
          onChange={(e) => onChange(field.key, e.target.value)}
          helperText={field.hint}
          disabled={disabled}
          inputProps={{ min: 0 }}
        />
      ))}
    </Box>
  );
}

export function ConfigPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('config', user, access);
  const [runtime, setRuntime] = useState<PlatformRuntime | null>(null);
  const [knobs, setKnobs] = useState<Record<KnobKey, string> | null>(null);
  const [llmStatus, setLlmStatus] = useState<Record<string, unknown> | null>(null);
  const [prices, setPrices] = useState<LlmPriceVersion[]>([]);
  const [pingResult, setPingResult] = useState<string | null>(null);
  const [priceError, setPriceError] = useState('');
  const [knobError, setKnobError] = useState('');
  const [loading, setLoading] = useState(true);
  const [pinging, setPinging] = useState(false);
  const [savingPrice, setSavingPrice] = useState(false);
  const [savingKnobs, setSavingKnobs] = useState(false);
  const [newPrice, setNewPrice] = useState({
    deployment: 'gpt-4.1-mini',
    input_per_1m: '0.4',
    output_per_1m: '1.6',
    cached_per_1m: '0.1',
    currency: 'USD',
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [rt, llm, catalog] = await Promise.all([
        apiService.getPlatformRuntime(),
        apiService.getLlmStatus(),
        apiService.listLlmPrices(),
      ]);
      setRuntime(rt);
      setKnobs(knobsFromRuntime(rt));
      setLlmStatus(llm);
      setPrices(catalog);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handlePing = async () => {
    setPinging(true);
    setPingResult(null);
    try {
      const res = await apiService.pingLlm();
      setPingResult(res.ok ? `OK · ${res.message ?? 'respuesta recibida'}` : `Error · ${res.error ?? 'sin detalle'}`);
    } catch {
      setPingResult('Error al contactar con el LLM.');
    } finally {
      setPinging(false);
    }
  };

  const handleSaveKnobs = async () => {
    if (!knobs) return;
    setSavingKnobs(true);
    setKnobError('');
    const payload: Partial<Record<KnobKey, number>> = {};
    for (const field of ALL_KNOBS) {
      const parsed = Number(knobs[field.key]);
      if (!Number.isFinite(parsed)) {
        setKnobError(`«${field.label}» tiene que ser un número.`);
        setSavingKnobs(false);
        return;
      }
      payload[field.key] = Math.round(parsed);
    }
    try {
      const next = await apiService.updatePlatformRuntime(payload);
      setRuntime(next);
      setKnobs(knobsFromRuntime(next));
    } catch (err) {
      setKnobError(errorMessage(err, 'No se pudieron guardar los ajustes. Revisa los valores y el permiso de edición.'));
    } finally {
      setSavingKnobs(false);
    }
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 8 }}>
        <CircularProgress color="secondary" />
      </Box>
    );
  }

  return (
    <Box sx={{ maxWidth: 880, mx: 'auto', py: 1 }}>
      <Typography variant="h5" sx={{ fontFamily: kirilTokens.displayFamily, fontWeight: 700, mb: 0.5 }}>
        Ajustes de plataforma
      </Typography>
      <Typography sx={{ color: 'text.secondary', mb: 3, fontSize: typeScale.body }}>
        Los números de chat y de ciclos aplican a todos los agentes y se guardan aquí, sin reiniciar. Los
        interruptores de conexión siguen saliendo del arranque del backend.
      </Typography>

      <Paper variant="outlined" sx={{ p: 2.5, mb: 2.5 }}>
        <Typography sx={{ fontWeight: 700, fontSize: typeScale.body, mb: 1 }}>Motor conversacional</Typography>
        <Divider sx={{ mb: 1 }} />
        {runtime && (
          <>
            <FlagRow label="CHAT_LLM_ENABLED" value={runtime.chat_llm_enabled} hint="LLM (Ollama local / Azure) en inbox" />
            <FlagRow label="LLM configurado" value={runtime.azure_llm_configured} />
            <FlagRow label="MCP_LIVE_ENABLED" value={runtime.mcp_live_enabled} hint="Tools MCP reales vs desactivadas" />
            <FlagRow label="Entorno" value={runtime.environment} />
          </>
        )}
        {knobs && (
          <KnobEditor
            fields={CHAT_KNOBS}
            values={knobs}
            disabled={!canEdit || savingKnobs}
            onChange={(key, value) => setKnobs((prev) => (prev ? { ...prev, [key]: value } : prev))}
          />
        )}
        {canEdit && (
          <Button
            variant="outlined"
            size="small"
            sx={{ mt: 1.5 }}
            disabled={savingKnobs || !knobs}
            onClick={handleSaveKnobs}
          >
            {savingKnobs ? 'Guardando…' : 'Guardar ajustes de motor'}
          </Button>
        )}
        <Box sx={{ mt: 2, display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
          <Button variant="outlined" size="small" onClick={handlePing} disabled={pinging}>
            {pinging ? 'Probando…' : 'Probar LLM'}
          </Button>
          {pingResult && <Typography sx={{ fontSize: typeScale.body }}>{pingResult}</Typography>}
        </Box>
        {llmStatus && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mt: 1.5, fontFamily: 'monospace' }}>
            proveedor: {String(llmStatus.provider ?? 'azure')} · modelo: {String(llmStatus.deployment ?? '—')} · endpoint: {String(llmStatus.endpoint ?? '—')}
          </Typography>
        )}
      </Paper>

      <Paper variant="outlined" sx={{ p: 2.5, mb: 2.5 }}>
        <Typography sx={{ fontWeight: 700, fontSize: typeScale.body, mb: 1 }}>Motor de ciclos</Typography>
        <Typography sx={{ color: 'text.secondary', fontSize: typeScale.caption, mb: 1 }}>
          Default de toda la plataforma. No hace falta configurarlo agente a agente.
        </Typography>
        <Divider sx={{ mb: 1 }} />
        {knobs && (
          <KnobEditor
            fields={CYCLE_KNOBS}
            values={knobs}
            disabled={!canEdit || savingKnobs}
            onChange={(key, value) => setKnobs((prev) => (prev ? { ...prev, [key]: value } : prev))}
          />
        )}
        {knobError && (
          <Typography sx={{ color: 'error.main', fontSize: typeScale.caption, mt: 1.5 }}>{knobError}</Typography>
        )}
        {canEdit && (
          <Button
            variant="outlined"
            size="small"
            sx={{ mt: 1.5 }}
            disabled={savingKnobs || !knobs}
            onClick={handleSaveKnobs}
          >
            {savingKnobs ? 'Guardando…' : 'Guardar ajustes de motor'}
          </Button>
        )}
      </Paper>

      <Paper variant="outlined" sx={{ p: 2.5, mb: 2.5 }}>
        <Typography sx={{ fontWeight: 700, fontSize: typeScale.body, mb: 1 }}>Tarifas LLM</Typography>
        <Typography sx={{ color: 'text.secondary', fontSize: typeScale.caption, mb: 1 }}>
          USD por 1 millón de tokens. Una versión nueva cierra la anterior del mismo deployment. El coste
          histórico usa la tarifa vigente en el momento de la llamada.
        </Typography>
        <Divider sx={{ mb: 1 }} />
        {prices.filter((row) => row.active).map((row) => (
          <FlagRow
            key={row.id}
            label={row.deployment}
            value={`${row.currency} in ${row.input_per_1m} · out ${row.output_per_1m}${
              row.cached_per_1m != null ? ` · cache ${row.cached_per_1m}` : ''
            }`}
            hint={`Vigente desde ${new Date(row.effective_from).toLocaleDateString('es-ES')}`}
          />
        ))}
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 1.5, mt: 2 }}>
          <TextField
            size="small"
            label="Deployment"
            value={newPrice.deployment}
            onChange={(e) => setNewPrice((prev) => ({ ...prev, deployment: e.target.value }))}
          />
          <TextField
            size="small"
            label="Input / 1M"
            value={newPrice.input_per_1m}
            onChange={(e) => setNewPrice((prev) => ({ ...prev, input_per_1m: e.target.value }))}
          />
          <TextField
            size="small"
            label="Output / 1M"
            value={newPrice.output_per_1m}
            onChange={(e) => setNewPrice((prev) => ({ ...prev, output_per_1m: e.target.value }))}
          />
          <TextField
            size="small"
            label="Cache / 1M"
            value={newPrice.cached_per_1m}
            onChange={(e) => setNewPrice((prev) => ({ ...prev, cached_per_1m: e.target.value }))}
          />
        </Box>
        {priceError && (
          <Typography sx={{ color: 'error.main', fontSize: typeScale.caption, mt: 1 }}>{priceError}</Typography>
        )}
        <Button
          variant="outlined"
          size="small"
          sx={{ mt: 1.5 }}
          disabled={savingPrice}
          onClick={async () => {
            setSavingPrice(true);
            setPriceError('');
            try {
              await apiService.createLlmPrice({
                deployment: newPrice.deployment,
                input_per_1m: Number(newPrice.input_per_1m),
                output_per_1m: Number(newPrice.output_per_1m),
                cached_per_1m: newPrice.cached_per_1m === '' ? null : Number(newPrice.cached_per_1m),
                currency: newPrice.currency,
              });
              setPrices(await apiService.listLlmPrices());
            } catch {
              setPriceError('No se pudo guardar la tarifa. Revisa los importes y el permiso de edición.');
            } finally {
              setSavingPrice(false);
            }
          }}
        >
          {savingPrice ? 'Guardando…' : 'Publicar nueva tarifa'}
        </Button>
      </Paper>

      <Paper variant="outlined" sx={{ p: 2.5 }}>
        <Typography sx={{ fontWeight: 700, fontSize: typeScale.body, mb: 1 }}>Cache MCP (Redis)</Typography>
        <Divider sx={{ mb: 1 }} />
        {runtime && (
          <>
            <FlagRow label="MCP_TOOL_CACHE_ENABLED" value={runtime.mcp_tool_cache_enabled} />
            <FlagRow label="TTL cache (segundos)" value={runtime.mcp_tool_cache_ttl_seconds} hint="15 min = 900 s" />
          </>
        )}
      </Paper>
    </Box>
  );
}
