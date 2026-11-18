import { Alert, Box, CircularProgress, Typography } from '@mui/material';
import StopCircleOutlinedIcon from '@mui/icons-material/StopCircleOutlined';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { apiService } from '../services/api';
import { User } from '../types';
import { RunDetail, RunFile, RunStreamEvent } from '../types/runs';
import { colors, typeScale } from '../theme/designTokens';
import { ActivityStep, applyActivityStreamEvent } from '../utils/activityStream';
import { errorMessage } from '../utils/errorMessage';
import { isPlatformAdmin } from '../utils/pagePermissions';
import { CorporateButton } from './ui';
import { RunFilePreviewDialog } from './run/RunFilePreview';
import { RunThreadOverlay } from './run/runThreadModel';
import { RunThreadShell } from './run/RunThreadShell';
import {
  canMessageRun,
  formatDateTime,
  isActiveRun,
  parsePayload,
  RUN_STATUS_LABEL,
  type RunBusyAction,
} from './run/runShared';

function shortUserLabel(user: User | null): string {
  if (!user) return 'Una persona';
  if (user.first_name && user.last_name) {
    return `${user.first_name[0].toUpperCase()}. ${user.last_name.replace(/\./g, '').trim()}`;
  }
  return user.display_name || 'Una persona';
}

function nextStepSeq(run: RunDetail): number {
  return Math.max(0, ...(run.steps ?? []).map((step) => step.seq)) + 1;
}

function withOptimisticStep(
  run: RunDetail,
  step: RunDetail['steps'][number],
  status: string,
): RunDetail {
  return {
    ...run,
    status,
    waiting_on: status === 'running' ? null : run.waiting_on,
    updated_at: step.created_at,
    steps: [...(run.steps ?? []), step],
  };
}

export { RUN_STATUS_LABEL };

export type RunViewLayout = 'drawer' | 'expediente';

interface RunViewProps {
  runId: string | null;
  layout?: RunViewLayout;
  onChanged?: () => void;
  onClose?: () => void;
  onFullscreen?: () => void;
}

export function RunView({ runId, layout = 'drawer', onChanged, onClose, onFullscreen }: RunViewProps) {
  const { user, access } = useAuth();
  const canDownloadTrace = isPlatformAdmin(user, access);
  const [run, setRun] = useState<RunDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState<RunBusyAction | null>(null);
  const [error, setError] = useState('');
  const [inputValues, setInputValues] = useState<Record<string, string>>({});
  const [inputFiles, setInputFiles] = useState<Record<string, File | null>>({});
  const [approvalComment, setApprovalComment] = useState('');
  const [messageText, setMessageText] = useState('');
  const [messageFiles, setMessageFiles] = useState<File[]>([]);
  const [preview, setPreview] = useState<RunFile | null>(null);
  const [activitySteps, setActivitySteps] = useState<ActivityStep[]>([]);
  const [liveFiles, setLiveFiles] = useState<RunFile[]>([]);
  const [liveNotes, setLiveNotes] = useState<{ text: string; agentName: string }[]>([]);
  const actionGenRef = useRef(0);
  const busyRef = useRef<RunBusyAction | null>(null);

  const load = useCallback(async () => {
    if (!runId) return;
    const gen = actionGenRef.current;
    setLoading(true);
    setError('');
    try {
      const next = await apiService.getRun(runId);
      if (gen !== actionGenRef.current || busyRef.current) return;
      setRun(next);
    } catch {
      if (gen !== actionGenRef.current) return;
      setError('No se pudo cargar la ejecución.');
    } finally {
      if (gen === actionGenRef.current) setLoading(false);
    }
  }, [runId]);

  useEffect(() => {
    actionGenRef.current += 1;
    busyRef.current = null;
    setBusyAction(null);
    setInputValues({});
    setInputFiles({});
    setApprovalComment('');
    setMessageText('');
    setMessageFiles([]);
    setPreview(null);
    setActivitySteps([]);
    setLiveFiles([]);
    setLiveNotes([]);
    load();
  }, [load]);

  const refresh = useCallback(async () => {
    if (!runId || busyRef.current) return;
    const gen = actionGenRef.current;
    try {
      const next = await apiService.getRun(runId);
      if (gen !== actionGenRef.current || busyRef.current) return;
      setRun(next);
    } catch {
      // Silencioso: el siguiente tick o el botón Actualizar lo reintentan.
    }
  }, [runId]);

  useEffect(() => {
    if (!run || !isActiveRun(run.status) || busyAction) return;
    const intervalMs = run.status === 'running' ? 3500 : 15000;
    const timer = setInterval(refresh, intervalMs);
    return () => clearInterval(timer);
  }, [run, busyAction, refresh]);

  const clearComposer = () => {
    setInputValues({});
    setInputFiles({});
    setApprovalComment('');
    setMessageText('');
    setMessageFiles([]);
  };

  const handleStreamEvent = (event: RunStreamEvent) => {
    setActivitySteps((prev) => applyActivityStreamEvent(prev, event));
    if (event.type === 'file_created') {
      setLiveFiles((prev) => (prev.some((file) => file.id === event.file.id) ? prev : [...prev, event.file]));
    }
    if (event.type === 'note' && event.text.trim()) {
      setLiveNotes((prev) => [...prev, { text: event.text, agentName: event.agent_name || 'Agente' }]);
    }
    if (event.type === 'done') {
      setRun(event.run);
    }
  };

  const applyAction = async (
    key: RunBusyAction,
    action: () => Promise<RunDetail>,
    failMessage: string,
    optimistic?: RunDetail,
  ) => {
    actionGenRef.current += 1;
    const gen = actionGenRef.current;
    busyRef.current = key;
    setBusyAction(key);
    setError('');
    setActivitySteps([]);
    setLiveFiles([]);
    setLiveNotes([]);
    if (optimistic) setRun(optimistic);
    try {
      const updated = await action();
      if (gen !== actionGenRef.current) return;
      setRun(updated);
      clearComposer();
      onChanged?.();
    } catch (err: unknown) {
      if (gen !== actionGenRef.current) return;
      setError(errorMessage(err, failMessage));
      if (!runId) return;
      try {
        const next = await apiService.getRun(runId);
        if (gen === actionGenRef.current) setRun(next);
      } catch {
        // El usuario puede pulsar Actualizar.
      }
    } finally {
      if (gen !== actionGenRef.current) return;
      busyRef.current = null;
      setBusyAction(null);
      setActivitySteps([]);
      setLiveFiles([]);
      setLiveNotes([]);
    }
  };

  const handleSendInputs = () => {
    if (!run) return;
    const requests = run.waiting_on?.requests ?? [];
    const textValues: Record<string, unknown> = {};
    const fileEntries: { key: string; file: File }[] = [];
    for (const req of requests) {
      if (req.tipo === 'fichero') {
        const file = inputFiles[req.key];
        if (file) fileEntries.push({ key: req.key, file });
        continue;
      }
      const raw = inputValues[req.key];
      if (raw && raw.trim()) textValues[req.key] = parsePayload(raw);
    }
    if (Object.keys(textValues).length === 0 && fileEntries.length === 0) {
      setError('Rellena al menos uno de los datos pedidos.');
      return;
    }
    const keys = [...Object.keys(textValues), ...fileEntries.map((entry) => entry.key)];
    const allFilled = requests.length > 0 && requests.every((req) => keys.includes(req.key));
    const now = new Date().toISOString();
    applyAction(
      'inputs',
      async () => {
        const values: Record<string, unknown> = { ...textValues };
        for (const entry of fileEntries) {
          const uploaded = await apiService.uploadRunFile(run.id, entry.file, entry.key);
          values[entry.key] = uploaded.ref;
        }
        return apiService.provideRunInputsStream(run.id, values, handleStreamEvent);
      },
      'No se pudieron enviar los datos.',
      withOptimisticStep(
        run,
        {
          seq: nextStepSeq(run),
          kind: 'input',
          title: `datos aportados: ${keys.join(', ')}`,
          created_at: now,
          detail: { keys, by: shortUserLabel(user) },
        },
        allFilled ? 'running' : run.status,
      ),
    );
  };

  const handleDownload = (file: RunFile) => {
    if (!run) return;
    apiService.downloadRunFile(run.id, file.id, file.filename).catch(() => {
      setError('No se pudo descargar el fichero.');
    });
  };

  const handleDownloadTrace = () => {
    if (!run) return;
    const filename = `trazabilidad-${run.correlation_id}.txt`;
    apiService.downloadRunTrace(run.id, filename).catch(() => {
      setError('No se pudo descargar la trazabilidad del ciclo.');
    });
  };

  const handleApproval = (verdict: 'ok' | 'no_ok') => {
    if (!run?.waiting_on?.approval_id) return;
    const label = shortUserLabel(user);
    const now = new Date().toISOString();
    const comment = approvalComment.trim() || undefined;
    applyAction(
      verdict === 'ok' ? 'approve' : 'reject',
      () =>
        apiService.resolveRunApprovalStream(
          run.id,
          run.waiting_on!.approval_id!,
          verdict,
          undefined,
          comment,
          handleStreamEvent,
        ),
      'No se pudo resolver la aprobación.',
      {
        ...withOptimisticStep(
          run,
          {
            seq: nextStepSeq(run),
            kind: 'approval',
            title: verdict === 'ok' ? `aprobación OK` : `aprobación rechazada`,
            created_at: now,
            detail: { verdict, by: label, comment },
          },
          verdict === 'ok' ? 'running' : 'escalated',
        ),
        waiting_on:
          verdict === 'ok'
            ? null
            : { type: 'escalated', reason: `aprobación rechazada por ${label}` },
      },
    );
  };

  const handleSendMessage = () => {
    if (!run) return;
    const text = messageText.trim();
    const files = [...messageFiles];
    if (!text && files.length === 0) {
      setError('Escribe un mensaje o adjunta un fichero.');
      return;
    }
    const now = new Date().toISOString();
    applyAction(
      'message',
      () => apiService.sendRunMessageStream(run.id, text || undefined, files, handleStreamEvent),
      'No se pudo enviar el mensaje.',
      withOptimisticStep(
        run,
        {
          seq: nextStepSeq(run),
          kind: 'user_message',
          title: text || `mensaje de ${shortUserLabel(user)}`,
          created_at: now,
          detail: { text, files: [], by: shortUserLabel(user) },
        },
        'running',
      ),
    );
  };

  const overlay: RunThreadOverlay | undefined = busyAction
    ? { activity: activitySteps, files: liveFiles, notes: liveNotes, lockWorking: true }
    : undefined;

  const isActive = Boolean(run && isActiveRun(run.status));
  const canMessage = Boolean(run && canMessageRun(run.status));

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0, flex: 1 }}>
      {error && (
        <Alert severity="error" sx={{ mx: 2.5, mt: 1.5, mb: 0 }}>
          {error}
        </Alert>
      )}
      {loading && !run && (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 6, flex: 1 }}>
          <CircularProgress size={28} />
        </Box>
      )}
      {run && (
        <RunThreadShell
          run={run}
          layout={layout}
          onClose={onClose}
          onFullscreen={onFullscreen}
          onDownloadTrace={canDownloadTrace ? handleDownloadTrace : undefined}
          actions={{
            busyAction,
            inputValues,
            onInputValue: (key, value) => setInputValues((prev) => ({ ...prev, [key]: value })),
            inputFiles,
            onInputFile: (key, file) => setInputFiles((prev) => ({ ...prev, [key]: file })),
            approvalComment,
            onApprovalComment: setApprovalComment,
            messageText,
            onMessageText: setMessageText,
            messageFiles,
            onAddMessageFiles: (chosen) => setMessageFiles((prev) => [...prev, ...chosen]),
            onRemoveMessageFile: (idx) => setMessageFiles((prev) => prev.filter((_, i) => i !== idx)),
            canMessage,
            onSendInputs: handleSendInputs,
            onApproval: handleApproval,
            overlay,
            onResume: () =>
              applyAction(
                'resume',
                () => apiService.resumeRunStream(run.id, handleStreamEvent),
                'No se pudo reanudar.',
                { ...run, status: 'running', waiting_on: null, updated_at: new Date().toISOString() },
              ),
            onPause: () => applyAction('pause', () => apiService.pauseRun(run.id), 'No se pudo detener el ciclo.'),
            onRetry: () =>
              applyAction(
                'retry',
                () => apiService.retryRunStream(run.id, handleStreamEvent),
                'No se pudo reintentar.',
                { ...run, status: 'running', waiting_on: null, updated_at: new Date().toISOString() },
              ),
            onConfirmClose: () => applyAction('close', () => apiService.closeRun(run.id), 'No se pudo cerrar el ciclo.'),
            onSendMessage: handleSendMessage,
            onOpenFile: setPreview,
          }}
          footer={
            <Box
              sx={{
                display: 'flex',
                gap: 1.5,
                px: 2.5,
                py: 1.5,
                borderTop: `1px solid ${colors.border.subtle}`,
                justifyContent: 'space-between',
                bgcolor: colors.background.paper,
              }}
            >
              <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', alignSelf: 'center' }}>
                Turnos: {run.turns_used}/{run.max_turns} · Actualizado {formatDateTime(run.updated_at)}
              </Typography>
              <Box sx={{ display: 'flex', gap: 1 }}>
                <CorporateButton
                  colorVariant="cancel"
                  size="small"
                  onClick={load}
                  disabled={busyAction != null || loading}
                >
                  Actualizar
                </CorporateButton>
                {isActive && (
                  <CorporateButton
                    colorVariant="cancel"
                    size="small"
                    startIcon={<StopCircleOutlinedIcon />}
                    onClick={() => applyAction('abort', () => apiService.abortRun(run.id), 'No se pudo abortar.')}
                    loading={busyAction === 'abort'}
                    disabled={busyAction != null && busyAction !== 'abort'}
                  >
                    Abortar ciclo
                  </CorporateButton>
                )}
              </Box>
            </Box>
          }
        />
      )}
      {run && (
        <RunFilePreviewDialog
          open={Boolean(preview)}
          runId={run.id}
          file={preview}
          onClose={() => setPreview(null)}
          onDownload={handleDownload}
          onError={setError}
        />
      )}
    </Box>
  );
}
