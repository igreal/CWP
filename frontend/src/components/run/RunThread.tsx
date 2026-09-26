import AttachFileIcon from '@mui/icons-material/AttachFile';
import { Box, CircularProgress, TextField, Typography } from '@mui/material';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { colors, kirilTokens, typography, typeScale } from '../../theme/designTokens';
import { growingMultilineFieldSx } from '../../theme/interactiveControls';
import { RunDetail, RunFile, RunWaitingRequest } from '../../types/runs';
import { KnowledgeMarkdown } from '../knowledge/KnowledgeMarkdown';
import { CorporateButton } from '../ui';
import { FileTypeGlyph } from './RunFileCard';
import { formatDateTime, fileTypeMeta, formatBytes, type RunBusyAction } from './runShared';
import { RunThreadOverlay, ThreadItem, buildRunThread, threadNeedsComposer } from './runThreadModel';

function ThreadMarkdown({ source }: { source?: string }) {
  if (!source?.trim()) return null;
  return <KnowledgeMarkdown source={source} variant="bubble" />;
}

export type RunThreadActions = {
  actorLabel?: string;
  busyAction: RunBusyAction | null;
  inputValues: Record<string, string>;
  onInputValue: (key: string, value: string) => void;
  inputFiles: Record<string, File | null>;
  onInputFile: (key: string, file: File | null) => void;
  approvalComment: string;
  onApprovalComment: (value: string) => void;
  messageText: string;
  onMessageText: (value: string) => void;
  onSendInputs: () => void;
  onApproval: (verdict: 'ok' | 'no_ok') => void;
  onResume?: () => void;
  onPause?: () => void;
  onRetry?: () => void;
  onConfirmClose?: () => void;
  onSendMessage?: () => void;
  canMessage?: boolean;
  messageFiles?: File[];
  onAddMessageFiles?: (files: File[]) => void;
  onRemoveMessageFile?: (index: number) => void;
  onOpenFile: (file: RunFile) => void;
  overlay?: RunThreadOverlay;
};

function dayKey(iso: string): string {
  return iso.slice(0, 10);
}

function dayLabel(iso: string): string {
  const date = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
  return date.toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long' });
}

function timeLabel(iso: string): string {
  if (!iso) return '';
  const date = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`;
}

function ThreadFileChip({ file, onOpen }: { file: RunFile; onOpen: (file: RunFile) => void }) {
  return (
    <Box
      component="button"
      type="button"
      onClick={() => onOpen(file)}
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        mt: 0.75,
        px: 1,
        py: 0.75,
        width: '100%',
        textAlign: 'left',
        border: `1px solid ${colors.border.subtle}`,
        borderRadius: 1,
        bgcolor: colors.background.paper,
        cursor: 'pointer',
        '&:hover': { borderColor: colors.primary.main, bgcolor: colors.background.secondary },
      }}
    >
      <FileTypeGlyph filename={file.filename} contentType={file.content_type} size="sm" />
      <Box sx={{ minWidth: 0 }}>
        <Typography noWrap title={file.filename} sx={{ fontSize: typeScale.body, fontWeight: 600 }}>
          {file.filename}
        </Typography>
        <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary' }}>
          {fileTypeMeta(file.filename, file.content_type).label} · {formatBytes(file.size_bytes)}
        </Typography>
      </Box>
    </Box>
  );
}

function Bubble({
  align,
  children,
  accent = false,
}: {
  align: 'left' | 'right';
  children: ReactNode;
  accent?: boolean;
}) {
  return (
    <Box sx={{ display: 'flex', justifyContent: align === 'right' ? 'flex-end' : 'flex-start', mb: 1.5 }}>
      <Box
        sx={{
          maxWidth: 640,
          width: align === 'left' ? '100%' : undefined,
          px: 1.75,
          py: 1.25,
          borderRadius: 2,
          bgcolor: accent ? colors.background.cremaHover : align === 'right' ? colors.primary.main : colors.background.paper,
          color: align === 'right' && !accent ? colors.primary.contrastText : colors.text.primary,
          border: align === 'right' && !accent ? 'none' : `1px solid ${colors.border.subtle}`,
        }}
      >
        {children}
      </Box>
    </Box>
  );
}

function Meta({ at, label }: { at: string; label?: string }) {
  return (
    <Typography sx={{ fontSize: typeScale.micro, opacity: 0.7, mt: 0.75 }}>
      {label ? `${label} · ` : ''}
      {timeLabel(at)}
    </Typography>
  );
}

function PendingInputCard({
  item,
  actions,
}: {
  item: Extract<ThreadItem, { kind: 'pending_input' }>;
  actions: RunThreadActions;
}) {
  return (
    <Box
      sx={{
        mb: 1.5,
        p: 2,
        borderRadius: 2,
        border: `1px solid ${colors.warning.main}`,
        bgcolor: colors.warning.light,
      }}
    >
      <Typography sx={{ fontWeight: 700, fontSize: typeScale.body, mb: 0.5 }}>{item.title}</Typography>
      {item.body && (
        <Box sx={{ mb: 1.5 }}>
          <ThreadMarkdown source={item.body} />
        </Box>
      )}
      {item.requests.map((req) => (
        <RequestField key={req.key} req={req} actions={actions} />
      ))}
      <CorporateButton
        colorVariant="primary"
        onClick={actions.onSendInputs}
        loading={actions.busyAction === 'inputs'}
        disabled={actions.busyAction != null && actions.busyAction !== 'inputs'}
      >
        Enviar y continuar
      </CorporateButton>
    </Box>
  );
}

function RequestField({ req, actions }: { req: RunWaitingRequest; actions: RunThreadActions }) {
  if (req.tipo === 'fichero') {
    const chosen = actions.inputFiles[req.key];
    return (
      <Box sx={{ mb: 1.5 }}>
        <Typography sx={{ fontSize: typeScale.body, mb: 0.75 }}>{req.prompt}</Typography>
        <input
          type="file"
          id={`thread-file-${req.key}`}
          style={{ display: 'none' }}
          onChange={(e) => actions.onInputFile(req.key, e.target.files?.[0] ?? null)}
        />
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
          <CorporateButton
            colorVariant="cancel"
            size="small"
            startIcon={<AttachFileIcon />}
            onClick={() => document.getElementById(`thread-file-${req.key}`)?.click()}
          >
            {chosen ? 'Cambiar fichero' : 'Elegir fichero'}
          </CorporateButton>
          {chosen ? (
            <Typography sx={{ fontSize: typeScale.body, fontWeight: 600 }} noWrap title={chosen.name}>
              {chosen.name}
            </Typography>
          ) : (
            <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>Ningún fichero seleccionado</Typography>
          )}
        </Box>
      </Box>
    );
  }
  return (
    <Box sx={{ mb: 1.5 }}>
      <Typography sx={{ fontSize: typeScale.body, mb: 0.75 }}>{req.prompt}</Typography>
      <TextField
        fullWidth
        size="small"
        multiline
        minRows={2}
        maxRows={6}
        placeholder={`Valor para «${req.key}»`}
        value={actions.inputValues[req.key] ?? ''}
        onChange={(e) => actions.onInputValue(req.key, e.target.value)}
        sx={growingMultilineFieldSx(10)}
      />
    </Box>
  );
}

function PendingApprovalCard({
  item,
  actions,
}: {
  item: Extract<ThreadItem, { kind: 'pending_approval' }>;
  actions: RunThreadActions;
}) {
  return (
    <Box
      sx={{
        mb: 1.5,
        p: 2,
        borderRadius: 2,
        border: `1px solid ${colors.warning.main}`,
        bgcolor: colors.warning.light,
      }}
    >
      <Typography sx={{ fontWeight: 700, fontSize: typeScale.body, mb: 0.5 }}>{item.title}</Typography>
      {item.approvalTo.length > 0 && (
        <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mb: 1 }}>Decide: {item.approvalTo.join(', ')}</Typography>
      )}
      {item.body && (
        <Box sx={{ mb: 1 }}>
          <ThreadMarkdown source={item.body} />
        </Box>
      )}
      {item.contextHtml && (
        <Box sx={{ mb: 1.5 }}>
          <ThreadMarkdown source={item.contextHtml} />
        </Box>
      )}
      {item.propuesta && (
        <Box
          sx={{
            mb: 1.5,
            px: 1.25,
            py: 1,
            borderRadius: 1,
            border: `1px solid ${colors.border.subtle}`,
            bgcolor: colors.background.paper,
          }}
        >
          <Typography sx={{ fontSize: typeScale.micro, fontWeight: 700, color: 'text.secondary', mb: 0.5 }}>
            Si apruebas, queda en el ciclo
          </Typography>
          <Typography sx={{ fontSize: typeScale.body, lineHeight: 1.5, whiteSpace: 'pre-wrap' }}>{item.propuesta}</Typography>
        </Box>
      )}
      {item.files.map((file) => (
        <ThreadFileChip key={file.id} file={file} onOpen={actions.onOpenFile} />
      ))}
      <TextField
        fullWidth
        size="small"
        label="Comentario (opcional)"
        value={actions.approvalComment}
        onChange={(e) => actions.onApprovalComment(e.target.value)}
        sx={{ mt: 1.5, mb: 1.5 }}
      />
      <Box sx={{ display: 'flex', gap: 1.5 }}>
        <CorporateButton
          colorVariant="primary"
          onClick={() => actions.onApproval('ok')}
          loading={actions.busyAction === 'approve'}
          disabled={actions.busyAction != null && actions.busyAction !== 'approve'}
        >
          Aprobar
        </CorporateButton>
        <CorporateButton
          colorVariant="cancel"
          onClick={() => actions.onApproval('no_ok')}
          loading={actions.busyAction === 'reject'}
          disabled={actions.busyAction != null && actions.busyAction !== 'reject'}
        >
          Rechazar
        </CorporateButton>
      </Box>
    </Box>
  );
}

function ThreadEvent({ item, actions }: { item: ThreadItem; actions: RunThreadActions }) {
  if (item.kind === 'system') {
    return (
      <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', textAlign: 'center', my: 1.5, textTransform: 'capitalize' }}>
        {item.title}
        {item.at ? ` · ${timeLabel(item.at)}` : ''}
      </Typography>
    );
  }

  if (item.kind === 'agent_note') {
    return (
      <Bubble align="left">
        <Typography sx={{ fontFamily: typography.fontFamilyDisplay, fontSize: typeScale.caption, fontWeight: 700, mb: 0.5 }}>
          {item.title}
        </Typography>
        <ThreadMarkdown source={item.body} />
        <Meta at={item.at} />
      </Bubble>
    );
  }

  if (item.kind === 'tools') {
    return (
      <Box sx={{ mb: 1.5, px: 1.5, py: 1.1, bgcolor: colors.background.paper, border: `1px solid ${kirilTokens.gray}`, borderRadius: 2 }}>
        <Typography sx={{ fontSize: typeScale.caption, fontWeight: 600, color: colors.primary.main, mb: 0.5 }}>{item.title}</Typography>
        {item.tools.map((tool) => (
          <Typography key={tool.title} sx={{ fontSize: typeScale.caption, color: 'text.secondary', lineHeight: 1.45 }}>
            {tool.ok ? '✓' : '✗'} {tool.title}
            {tool.durationMs != null ? ` · ${tool.durationMs} ms` : ''}
            {tool.simulated ? ' · simulado' : ''}
          </Typography>
        ))}
        {item.files?.map((file) => (
          <ThreadFileChip key={file.id} file={file} onOpen={actions.onOpenFile} />
        ))}
      </Box>
    );
  }

  if (item.kind === 'agent_file') {
    return (
      <Bubble align="left">
        <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, lineHeight: 1.45 }}>{item.title}</Typography>
        {item.files.map((file) => (
          <ThreadFileChip key={file.id} file={file} onOpen={actions.onOpenFile} />
        ))}
        <Meta at={item.at} />
      </Bubble>
    );
  }

  if (item.kind === 'tool_error') {
    return (
      <Box sx={{ mb: 1.5, px: 1.5, py: 1.1, bgcolor: colors.error.light, border: `1px solid ${colors.error.main}`, borderRadius: 2 }}>
        <Typography sx={{ fontSize: typeScale.body, fontWeight: 700, color: colors.error.dark }}>{item.title}</Typography>
        {item.body && <Typography sx={{ fontSize: typeScale.caption, mt: 0.5 }}>{item.body}</Typography>}
      </Box>
    );
  }

  if (item.kind === 'human_input' || item.kind === 'human_message' || item.kind === 'human_approval') {
    return (
      <Bubble align="right" accent={item.kind === 'human_approval' && item.verdict === 'no_ok'}>
        <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, lineHeight: 1.45 }}>{item.title}</Typography>
        {item.body && (
          <Typography sx={{ fontSize: typeScale.caption, mt: 0.5, whiteSpace: 'pre-wrap', opacity: 0.92 }}>{item.body}</Typography>
        )}
        {item.kind !== 'human_approval' &&
          item.files.map((file) => <ThreadFileChip key={file.id} file={file} onOpen={actions.onOpenFile} />)}
        <Meta at={item.at} />
      </Bubble>
    );
  }

  if (item.kind === 'pending_input') return <PendingInputCard item={item} actions={actions} />;
  if (item.kind === 'pending_approval') return <PendingApprovalCard item={item} actions={actions} />;

  if (item.kind === 'working') {
    const activity = item.activity ?? [];
    return (
      <Box sx={{ mb: 1.5, px: 1.5, py: 1.25, bgcolor: colors.background.paper, border: `1px solid ${kirilTokens.gray}`, borderRadius: 2 }}>
        <Typography sx={{ fontSize: typeScale.caption, fontWeight: 600, color: colors.primary.main, mb: 0.75 }}>
          {activity.length > 0 ? 'Trabajando en el ciclo' : item.title}
        </Typography>
        {activity.length === 0 && (
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <CircularProgress size={12} thickness={5} color="secondary" />
            <Typography sx={{ fontSize: typeScale.body, fontWeight: 700 }}>{item.title}</Typography>
          </Box>
        )}
        {activity.map((step) => (
          <Box
            key={step.id}
            sx={{
              display: 'flex',
              alignItems: 'center',
              gap: 1,
              py: 0.35,
              color: step.status === 'error' ? colors.error.dark : colors.text.secondary,
            }}
          >
            {step.status === 'running' ? (
              <CircularProgress size={11} color="secondary" />
            ) : (
              <Typography component="span" sx={{ fontSize: typeScale.caption, width: 14, textAlign: 'center' }}>
                {step.status === 'done' ? '✓' : '✗'}
              </Typography>
            )}
            <Typography sx={{ fontSize: typeScale.caption, lineHeight: 1.45 }}>{step.label}</Typography>
          </Box>
        ))}
        {item.body && activity.length === 0 && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mt: 0.5 }}>{item.body}</Typography>
        )}
        {actions.onPause && (
          <Box sx={{ mt: 1.25 }}>
            <CorporateButton
              colorVariant="cancel"
              size="small"
              onClick={actions.onPause}
              loading={actions.busyAction === 'pause'}
              disabled={actions.busyAction != null && actions.busyAction !== 'pause'}
            >
              Detener para escribirle
            </CorporateButton>
          </Box>
        )}
      </Box>
    );
  }

  if (item.kind === 'sleeping' || item.kind === 'pending_close' || item.kind === 'result' || item.kind === 'failed') {
    const tone =
      item.kind === 'failed' ? colors.error : item.kind === 'result' ? colors.success : colors.info;
    return (
      <Box sx={{ mb: 1.5, p: 2, borderRadius: 2, border: `1px solid ${tone.main}`, bgcolor: tone.light }}>
        <Typography sx={{ fontWeight: 700, fontSize: typeScale.body, mb: 0.5 }}>{item.title}</Typography>
        {item.body && <ThreadMarkdown source={item.body} />}
        {item.kind === 'failed' &&
          item.files?.map((file) => (
            <ThreadFileChip key={file.id} file={file} onOpen={actions.onOpenFile} />
          ))}
        {item.kind === 'sleeping' && item.wakeAt && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mt: 1 }}>
            Se reanuda {formatDateTime(item.wakeAt)}
          </Typography>
        )}
        {item.kind === 'pending_close' && (
          <Box sx={{ mt: 1.5, display: 'flex', gap: 1 }}>
            {actions.onConfirmClose && (
              <CorporateButton
                colorVariant="primary"
                onClick={actions.onConfirmClose}
                loading={actions.busyAction === 'close'}
                disabled={actions.busyAction != null && actions.busyAction !== 'close'}
              >
                Cerrar ciclo
              </CorporateButton>
            )}
          </Box>
        )}
        {item.kind === 'sleeping' && actions.onResume && (
          <Box sx={{ mt: 1.5 }}>
            <CorporateButton
              colorVariant="cancel"
              onClick={actions.onResume}
              loading={actions.busyAction === 'resume'}
              disabled={actions.busyAction != null && actions.busyAction !== 'resume'}
            >
              Reanudar ahora
            </CorporateButton>
          </Box>
        )}
        {item.kind === 'failed' && actions.onRetry && (
          <Box sx={{ mt: 1.5 }}>
            <CorporateButton
              colorVariant="primary"
              onClick={actions.onRetry}
              loading={actions.busyAction === 'retry'}
              disabled={actions.busyAction != null && actions.busyAction !== 'retry'}
            >
              Reintentar
            </CorporateButton>
          </Box>
        )}
      </Box>
    );
  }

  return null;
}

function Composer({ run, actions }: { run: RunDetail; actions: RunThreadActions }) {
  const primary = threadNeedsComposer(run.status);
  const [open, setOpen] = useState(primary);
  useEffect(() => {
    setOpen(primary);
  }, [primary, run.status]);

  if (!actions.onSendMessage) return null;
  if (!primary && !actions.canMessage) return null;
  if (!open) {
    return (
      <Typography
        component="button"
        onClick={() => setOpen(true)}
        sx={{
          border: 'none',
          background: 'none',
          padding: 0,
          cursor: 'pointer',
          fontSize: typeScale.caption,
          fontWeight: 600,
          fontFamily: 'inherit',
          color: colors.link.main,
        }}
      >
        ¿Necesitas decirle otra cosa al agente? Escríbele
      </Typography>
    );
  }

  const files = actions.messageFiles ?? [];
  return (
    <Box sx={{ pt: 1, borderTop: `1px solid ${colors.border.subtle}` }}>
      <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mb: 1 }}>
        {run.status === 'pending_close'
          ? 'Tu mensaje cancela el cierre propuesto y el agente sigue con tu indicación.'
          : 'El agente recibirá el mensaje y decidirá cómo continuar.'}
      </Typography>
      <TextField
        fullWidth
        size="small"
        multiline
        minRows={2}
        maxRows={6}
        placeholder="Escribe al agente…"
        value={actions.messageText}
        onChange={(e) => actions.onMessageText(e.target.value)}
        sx={growingMultilineFieldSx(8)}
      />
      {files.length > 0 && actions.onRemoveMessageFile && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, mt: 1 }}>
          {files.map((file, idx) => (
            <Typography key={`${file.name}-${idx}`} sx={{ fontSize: typeScale.caption }}>
              {file.name}{' '}
              <Typography
                component="button"
                onClick={() => actions.onRemoveMessageFile?.(idx)}
                sx={{
                  border: 'none',
                  background: 'none',
                  padding: 0,
                  cursor: 'pointer',
                  color: colors.link.main,
                  fontSize: typeScale.caption,
                  fontWeight: 600,
                }}
              >
                Quitar
              </Typography>
            </Typography>
          ))}
        </Box>
      )}
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', gap: 1, mt: 1 }}>
        {actions.onAddMessageFiles && (
          <>
            <input
              type="file"
              id="run-thread-message-files"
              multiple
              style={{ display: 'none' }}
              onChange={(e) => {
                const chosen = Array.from(e.target.files ?? []);
                if (chosen.length > 0) actions.onAddMessageFiles?.(chosen);
                e.target.value = '';
              }}
            />
            <CorporateButton
              colorVariant="cancel"
              size="small"
              startIcon={<AttachFileIcon />}
              onClick={() => document.getElementById('run-thread-message-files')?.click()}
            >
              Adjuntar
            </CorporateButton>
          </>
        )}
        <CorporateButton
          colorVariant="primary"
          size="small"
          onClick={actions.onSendMessage}
          loading={actions.busyAction === 'message'}
          disabled={actions.busyAction != null && actions.busyAction !== 'message'}
        >
          Enviar
        </CorporateButton>
      </Box>
    </Box>
  );
}

export function RunThread({ run, actions }: { run: RunDetail; actions: RunThreadActions }) {
  const items = buildRunThread(run, actions.overlay);
  const endRef = useRef<HTMLDivElement>(null);
  const activityKey = (actions.overlay?.activity ?? []).map((step) => `${step.id}:${step.status}`).join('|');
  const liveFilesKey = (actions.overlay?.files ?? []).map((file) => file.id).join('|');

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [items.length, run.status, run.updated_at, activityKey, liveFilesKey]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: 0, flex: 1 }}>
      <Box sx={{ flex: 1, minHeight: 0, overflowY: 'auto', px: { xs: 2, md: 3 }, py: 2 }}>
        <Box sx={{ maxWidth: 760, mx: 'auto' }}>
          {items.map((item, index) => {
            const prev = items[index - 1];
            const showDay = !prev || dayKey(prev.at) !== dayKey(item.at);
            return (
              <Box key={item.id}>
                {showDay && item.at && (
                  <Typography
                    sx={{
                      fontSize: typeScale.micro,
                      fontWeight: 700,
                      textTransform: 'capitalize',
                      color: colors.text.secondary,
                      textAlign: 'center',
                      my: 1.5,
                    }}
                  >
                    {dayLabel(item.at)}
                  </Typography>
                )}
                <ThreadEvent item={item} actions={actions} />
              </Box>
            );
          })}
          <div ref={endRef} />
        </Box>
      </Box>
      <Box sx={{ px: { xs: 2, md: 3 }, py: 1.5, bgcolor: colors.background.paper }}>
        <Box sx={{ maxWidth: 760, mx: 'auto' }}>
          <Composer run={run} actions={actions} />
        </Box>
      </Box>
    </Box>
  );
}