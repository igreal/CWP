import {
  Box,
  Button,
  Chip,
  CircularProgress,
  IconButton,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import AttachFileIcon from '@mui/icons-material/AttachFile';
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward';
import CloseIcon from '@mui/icons-material/Close';
import OpenInFullIcon from '@mui/icons-material/OpenInFull';
import RestartAltIcon from '@mui/icons-material/RestartAlt';
import { type MutableRefObject, useEffect, useMemo, useRef, useState } from 'react';
import { apiService } from '../services/api';
import { ChatMessage, ChatSession, ChatStreamEvent, ChatUsage } from '../types/inbox';
import type { OpenApp } from '../types/workspace';
import { cwpTokens } from '../constants/nav';
import { colors, typeScale } from '../theme/designTokens';
import { CorporateConfirmDialog } from './ui/dialog';
import { ChatContentBlocks } from './ChatContentBlocks';
import { hydrateChatHtml } from '../utils/chatMarkdown';
import { ActivityStep, applyActivityStreamEvent } from '../utils/activityStream';
import { Sonny, useSonnyMood, type SonnyMood } from './sonny/Sonny';

export interface ChatPanelProps {
  session: ChatSession;
  suggestions: string[];
  onSessionUpdate: (session: ChatSession) => void;
  onResetSession?: () => void;
  onActivityChange?: () => void;
  resetting?: boolean;
  variant?: 'drawer' | 'page';
  /** El cuadro de texto recibe el foco cuando es true (abrir o volver al chat). */
  autoFocus?: boolean;
  onClose?: () => void;
  onFullscreen?: () => void;
  /** CWP10 · lienzo: eventos del stream, abrir pantallas y enviar mensajes desde una pantalla. */
  onStreamEvent?: (event: ChatStreamEvent) => void;
  onOpenApp?: (app: OpenApp) => void;
  onEditFile?: (fileId: string, filename: string) => void;
  sendRef?: MutableRefObject<((text: string) => void) | null>;
}

/** 12 345 → «12,3 mil» · 1 234 567 → «1,23 M». Pensado para leer de un vistazo. */
function formatTokens(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toLocaleString('es-ES', { maximumFractionDigits: 2 })} M`;
  if (n >= 10_000) return `${(n / 1_000).toLocaleString('es-ES', { maximumFractionDigits: 1 })} mil`;
  return n.toLocaleString('es-ES');
}

function tokensTooltip(label: string, b?: { prompt_tokens: number; completion_tokens: number; total_tokens: number }) {
  if (!b) return label;
  return `${label}: ${b.total_tokens.toLocaleString('es-ES')} tokens (entrada ${b.prompt_tokens.toLocaleString('es-ES')} · salida ${b.completion_tokens.toLocaleString('es-ES')})`;
}

function formatTime(iso: string) {
  const d = new Date(iso);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function statusChip(status: string) {
  if (status === 'complete') return <Chip size="small" label="Completado" color="success" />;
  if (status === 'running') return <Chip size="small" label="En conversación" color="warning" />;
  return <Chip size="small" label="Nuevo chat" sx={{ bgcolor: colors.background.button, color: colors.text.primary, border: `1px solid ${colors.border.strong}` }} />;
}

const PENDING_USER_ID = '__pending_user__';

const bubbleMarkdownSx = {
  '& p': { m: 0, mb: 0.75, '&:last-of-type': { mb: 0 } },
  '& h3, & h4': {
    m: 0,
    mb: 0.75,
    mt: 1,
    fontSize: typeScale.body,
    fontWeight: 700,
    fontFamily: cwpTokens.displayFamily,
    '&:first-of-type': { mt: 0 },
  },
  '& ul, & ol': { m: 0, mb: 0.75, pl: 2.25 },
  '& li': { mb: 0.25 },
  '& code': {
    fontFamily: 'monospace',
    fontSize: typeScale.caption,
    bgcolor: colors.background.secondary,
    px: 0.5,
    borderRadius: 0.5,
  },
  '& pre': {
    m: 0,
    mb: 0.75,
    p: 1,
    overflow: 'auto',
    bgcolor: colors.background.secondary,
    borderRadius: 1,
    fontSize: typeScale.caption,
  },
  '& pre code': { bgcolor: 'transparent', px: 0 },
  '& .chat-md-table': {
    overflowX: 'auto',
    my: 1,
    border: `1px solid ${cwpTokens.gray}`,
    borderRadius: 1,
  },
  '& table': {
    width: '100%',
    borderCollapse: 'collapse',
    fontSize: typeScale.caption,
    my: 0,
  },
  '& th, & td': {
    borderBottom: `1px solid ${cwpTokens.gray}`,
    px: 1.25,
    py: 0.7,
    textAlign: 'left',
    verticalAlign: 'top',
  },
  '& th': {
    fontWeight: 700,
    bgcolor: colors.background.secondary,
  },
  '& tr:last-of-type td': {
    borderBottom: 'none',
  },
  '& .mono': { fontFamily: 'monospace', fontSize: typeScale.caption },
  '& .chat-mcp-trace': { mt: 1, display: 'flex', flexWrap: 'wrap', gap: 0.5 },
  '& .tool': {
    fontSize: typeScale.micro,
    px: 0.75,
    py: 0.25,
    borderRadius: 1,
    bgcolor: colors.background.secondary,
    color: cwpTokens.teal,
    fontFamily: 'monospace',
  },
  '& .pill.p-amber': {
    fontSize: typeScale.micro,
    px: 0.75,
    py: 0.25,
    borderRadius: 1,
    bgcolor: colors.warning.light,
    color: colors.warning.dark,
  },
  '& .pii-mask': {
    bgcolor: colors.warning.light,
    px: 0.5,
    borderRadius: 0.5,
    fontSize: typeScale.caption,
  },
};

function ChatMessageBubble({
  msg,
  session,
  isPending,
  wide,
  onOpenApp,
  onEditFile,
}: {
  msg: ChatMessage;
  session: ChatSession;
  isPending: boolean;
  wide: boolean;
  onOpenApp?: (app: OpenApp) => void;
  onEditFile?: (fileId: string, filename: string) => void;
}) {
  return (
    <Box
      sx={{
        mb: 1.5,
        display: 'flex',
        alignItems: 'flex-start',
        gap: 1,
        justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start',
      }}
    >
      {msg.role === 'agent' && (
        <Sonny seed={session.agent_sonny || session.agent_slug} size={32} still title={null} sx={{ mt: 0.5 }} />
      )}
      <Box
        sx={{
          maxWidth: wide ? 880 : '88%',
          width: msg.role === 'agent' && wide ? '100%' : undefined,
          px: 1.75,
          py: 1.25,
          borderRadius: 2,
          fontSize: typeScale.body,
          lineHeight: 1.55,
          opacity: isPending ? 0.92 : 1,
          animation: 'cwp-fade-up 240ms cubic-bezier(0.16,1,0.3,1) both',
          bgcolor:
            msg.role === 'user' ? colors.background.button : msg.role === 'system' ? colors.background.secondary : colors.background.paper,
          color: colors.text.primary,
          border: `1px solid ${msg.role === 'user' ? colors.border.strong : colors.border.subtle}`,
          ...(msg.role === 'user' ? {} : bubbleMarkdownSx),
        }}
      >
        {msg.role === 'user' ? (
          <>
            <Typography
              component="div"
              sx={{
                fontSize: typeScale.body,
                lineHeight: 1.55,
                whiteSpace: 'pre-wrap',
                color: 'inherit',
              }}
            >
              {msg.content_html}
            </Typography>
            {msg.content_blocks && msg.content_blocks.length > 0 && (
              <ChatContentBlocks
                blocks={msg.content_blocks}
                onDownloadFile={(fileId, filename) => {
                  apiService.downloadChatFile(session.id, fileId, filename).catch(() => {});
                }}
                onOpenApp={onOpenApp}
                onEditFile={onEditFile}
              />
            )}
          </>
        ) : (
          <>
            <Box dangerouslySetInnerHTML={{ __html: hydrateChatHtml(msg.content_html) }} />
            {msg.content_blocks && msg.content_blocks.length > 0 && (
              <ChatContentBlocks
                blocks={msg.content_blocks}
                onDownloadFile={(fileId, filename) => {
                  apiService.downloadChatFile(session.id, fileId, filename).catch(() => {});
                }}
                onOpenApp={onOpenApp}
                onEditFile={onEditFile}
              />
            )}
          </>
        )}
        <Typography
          sx={{
            fontSize: typeScale.micro,
            opacity: 0.75,
            mt: 0.5,
            textAlign: 'right',
            color: 'inherit',
          }}
        >
          {isPending ? 'Enviando…' : formatTime(msg.created_at)}
        </Typography>
      </Box>
    </Box>
  );
}

export function ChatPanel({
  session,
  suggestions,
  onSessionUpdate,
  onResetSession,
  onActivityChange,
  resetting = false,
  variant = 'drawer',
  autoFocus = true,
  onClose,
  onFullscreen,
  onStreamEvent,
  onOpenApp,
  onEditFile,
  sendRef,
}: ChatPanelProps) {
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [pendingUserText, setPendingUserText] = useState<string | null>(null);
  const [activitySteps, setActivitySteps] = useState<ActivityStep[]>([]);
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);
  const [pendingFiles, setPendingFiles] = useState<File[]>([]);
  const [lastUsage, setLastUsage] = useState<ChatUsage | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const isPage = variant === 'page';
  // Sonny: piensa al enviar, usa herramientas, habla al llegar la respuesta y vuelve a reposo.
  const sonny = useSonnyMood();
  const talkTimer = useRef<number>();
  useEffect(() => () => window.clearTimeout(talkTimer.current), []);

  // Consumo de tokens visible siempre: sesión y total del agente.
  useEffect(() => {
    let alive = true;
    setLastUsage(null);
    apiService
      .getChatUsage(session.id)
      .then((u) => alive && setLastUsage(u))
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [session.id]);

  useEffect(() => {
    setInput('');
    setSendError(null);
    setPendingUserText(null);
    setActivitySteps([]);
    setPendingFiles([]);
    window.clearTimeout(talkTimer.current);
    sonny.dispatch({ type: 'reposo' });
  }, [session.id]);

  const displayMessages = useMemo((): ChatMessage[] => {
    if (!pendingUserText) return session.messages;
    const pending: ChatMessage = {
      id: PENDING_USER_ID,
      role: 'user',
      content_html: pendingUserText,
      content_blocks: [],
      trace: [],
      out_scope: false,
      created_at: new Date().toISOString(),
    };
    return [...session.messages, pending];
  }, [session, pendingUserText]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [displayMessages, sending, activitySteps]);

  // Cursor en el cuadro de texto al abrir el chat o al volver a su pestaña
  // (los paneles quedan montados ocultos; el foco llega cuando autoFocus pasa a true).
  useEffect(() => {
    if (autoFocus && !sending) inputRef.current?.focus();
  }, [autoFocus, session.id, sending]);

  const handleSend = async (text?: string) => {
    const msg = (text ?? input).trim();
    const files = pendingFiles;
    if ((!msg && files.length === 0) || sending) return;
    setInput('');
    setPendingFiles([]);
    setSendError(null);
    setPendingUserText(msg || files.map((f) => f.name).join(', '));
    setActivitySteps([]);
    window.clearTimeout(talkTimer.current);
    sonny.dispatch({ type: 'enviado' });
    setSending(true);
    try {
      const result = await apiService.sendChatMessageStream(session.id, msg, (event) => {
        setActivitySteps((prev) => applyActivityStreamEvent(prev, event));
        onStreamEvent?.(event);
        if (event.type === 'tool_start') sonny.dispatch({ type: 'tool_call', name: String(event.tool ?? '') });
        else if (event.type === 'tool_done') sonny.dispatch({ type: 'tool_result', ok: event.ok !== false });
        else if (event.type === 'llm_start') sonny.dispatch({ type: 'enviado' });
      }, files);
      onSessionUpdate(result.session);
      if (result.usage) setLastUsage(result.usage);
      else apiService.getChatUsage(session.id).then(setLastUsage).catch(() => undefined);
      onActivityChange?.();
      const words = (result.agent_message?.content_html || '').replace(/<[^>]+>/g, ' ').split(/\s+/).length;
      sonny.dispatch({ type: 'token' });
      talkTimer.current = window.setTimeout(() => sonny.dispatch({ type: 'fin' }), Math.min(4200, 1200 + words * 25));
    } catch (err) {
      const isAbort = err instanceof DOMException && err.name === 'AbortError';
      const abortReason = isAbort ? err.message : '';
      setSendError(
        abortReason === 'CHAT_IDLE_TIMEOUT'
          ? 'La consulta se detuvo por falta de actividad (90 s sin progreso). Puede que una fuente MCP esté bloqueada; inténtalo de nuevo.'
          : abortReason === 'CHAT_MAX_DURATION'
            ? 'La consulta superó el límite de 5 minutos. Prueba una pregunta más concreta.'
            : isAbort
              ? 'La conexión con el servidor se interrumpió. Inténtalo de nuevo.'
              : err instanceof Error
                ? err.message
                : 'No se pudo enviar el mensaje. Inténtalo de nuevo.',
      );
      setInput(msg);
      if (files.length) setPendingFiles(files);
      sonny.dispatch({ type: 'error' });
    } finally {
      setPendingUserText(null);
      setActivitySteps([]);
      setSending(false);
    }
  };

  // Una pantalla del lienzo (ui/message) habla con el agente como si escribiera el usuario.
  useEffect(() => {
    if (!sendRef) return undefined;
    sendRef.current = (text: string) => void handleSend(text);
    return () => {
      sendRef.current = null;
    };
  });

  const sonnyMood: SonnyMood = sonny.mood === 'disponible' && input.trim() ? 'escuchando' : sonny.mood;
  const sonnySeed = session.agent_sonny || session.agent_slug;

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0 }}>
      <Box
        sx={{
          px: isPage ? 2.5 : 2,
          py: 1.5,
          borderBottom: `1px solid ${cwpTokens.gray}`,
          display: 'flex',
          alignItems: 'center',
          gap: 1,
        }}
      >
        <Sonny seed={sonnySeed} mood={sonnyMood} size={isPage ? 44 : 38} />
        <Typography sx={{ fontFamily: cwpTokens.displayFamily, fontWeight: 700, flex: 1 }}>
          Chat · {session.agent_name}
        </Typography>
        {onResetSession && (
          <Tooltip title="Nueva conversación">
            <span>
              <IconButton
                onClick={() => setResetConfirmOpen(true)}
                size="small"
                aria-label="Nueva conversación"
                disabled={sending || resetting}
              >
                <RestartAltIcon />
              </IconButton>
            </span>
          </Tooltip>
        )}
        {onFullscreen && (
          <Tooltip title="Vista completa">
            <IconButton onClick={onFullscreen} size="small" aria-label="Vista completa">
              <OpenInFullIcon />
            </IconButton>
          </Tooltip>
        )}
        {onClose && (
          <IconButton onClick={onClose} size="small" aria-label="Cerrar chat">
            <CloseIcon />
          </IconButton>
        )}
      </Box>

      <Box
        sx={{
          px: isPage ? 2.5 : 2,
          py: 1,
          borderBottom: `1px solid ${cwpTokens.gray}`,
          display: 'flex',
          flexWrap: 'wrap',
          gap: 1,
          alignItems: 'center',
          fontSize: typeScale.caption,
        }}
      >
        <Typography component="span" sx={{ fontFamily: 'monospace', fontSize: typeScale.caption }}>
          {session.correlation_id}
        </Typography>
        {statusChip(session.status)}
        <Tooltip title={tokensTooltip('Tokens consumidos en esta sesión', lastUsage?.total)}>
          <Chip
            size="small"
            label={`Sesión: ${lastUsage ? formatTokens(lastUsage.total.total_tokens) : '…'} tokens`}
            sx={{ bgcolor: colors.background.button, color: colors.text.primary, border: `1px solid ${colors.border.strong}`, fontVariantNumeric: 'tabular-nums' }}
          />
        </Tooltip>
        <Tooltip title={tokensTooltip(`Tokens consumidos en total por ${session.agent_name} (todas sus sesiones y tareas)`, lastUsage?.agente)}>
          <Chip
            size="small"
            label={`Total agente: ${lastUsage?.agente ? formatTokens(lastUsage.agente.total_tokens) : '…'} tokens`}
            sx={{ bgcolor: colors.background.button, color: colors.text.primary, border: `1px solid ${colors.border.strong}`, fontVariantNumeric: 'tabular-nums' }}
          />
        </Tooltip>
        {session.asset_ctx ? (
          <Chip size="small" label={`Contexto: ${session.asset_ctx}`} sx={{ bgcolor: colors.background.button, color: colors.text.primary, border: `1px solid ${colors.border.strong}` }} />
        ) : (
          <Typography sx={{ fontSize: typeScale.caption, color: colors.text.disabled }}>Sin contexto de sesión</Typography>
        )}
      </Box>

      <Box
        sx={{
          flex: 1,
          overflow: 'auto',
          px: isPage ? 2.5 : 2,
          py: 2,
          bgcolor: colors.background.secondary,
        }}
      >
        <Box sx={isPage ? { maxWidth: 920, mx: 'auto' } : undefined}>
          {displayMessages.map((msg) => (
            <ChatMessageBubble
              key={msg.id}
              msg={msg}
              session={session}
              isPending={msg.id === PENDING_USER_ID}
              wide={isPage}
              onOpenApp={onOpenApp}
              onEditFile={onEditFile}
            />
          ))}
          {sending && activitySteps.length > 0 && (
            <Box
              sx={{
                mb: 1.5,
                px: 1.5,
                py: 1.25,
                bgcolor: colors.background.paper,
                border: `1px solid ${cwpTokens.gray}`,
                borderRadius: 2,
                boxShadow: 'none',
              }}
            >
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 0.75 }}>
                <Sonny seed={sonnySeed} mood={sonnyMood} size={24} title={null} />
                <Typography sx={{ fontSize: typeScale.caption, fontWeight: 600, color: cwpTokens.teal }}>
                  Trabajando en tu consulta
                </Typography>
              </Box>
              {activitySteps.map((step) => (
                <Box
                  key={step.id}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 1,
                    py: 0.35,
                    color: step.status === 'error' ? colors.error.main : colors.text.secondary,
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
            </Box>
          )}
          {sending && activitySteps.length === 0 && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25, color: colors.text.secondary, fontSize: typeScale.body, mt: 0.5 }}>
              <Sonny seed={sonnySeed} mood="pensando" size={24} title={null} />
              Iniciando consulta
              <span className="cwp-typing" aria-hidden>
                <i /><i /><i />
              </span>
            </Box>
          )}
          <div ref={messagesEndRef} />
        </Box>
      </Box>

      {suggestions.length > 0 && (
        <Box
          sx={{
            px: isPage ? 2.5 : 2,
            py: 1,
            display: 'flex',
            flexWrap: 'wrap',
            gap: 0.75,
            borderTop: `1px solid ${cwpTokens.gray}`,
          }}
        >
          {suggestions.map((s) => (
            <Button
              key={s}
              size="small"
              variant="outlined"
              onClick={() => handleSend(s)}
              disabled={sending || resetting}
              sx={{ textTransform: 'none', fontSize: typeScale.micro, borderColor: cwpTokens.gray }}
            >
              {s}
            </Button>
          ))}
        </Box>
      )}

      {lastUsage && !sending && lastUsage.turno.total_tokens > 0 && (
        <Typography
          sx={{
            px: isPage ? 2.5 : 2,
            pb: 0.5,
            fontSize: typeScale.caption,
            color: colors.text.secondary,
          }}
        >
          ⚡ Esta respuesta: {lastUsage.turno.total_tokens.toLocaleString('es-ES')} tokens
          {' · sesión: '}
          {lastUsage.total.total_tokens.toLocaleString('es-ES')} tokens
        </Typography>
      )}
      {sendError && (
        <Box sx={{ px: isPage ? 2.5 : 2, py: 1, bgcolor: colors.warning.light, borderTop: `1px solid ${cwpTokens.gray}` }}>
          <Typography sx={{ fontSize: typeScale.caption, color: colors.warning.main }}>{sendError}</Typography>
        </Box>
      )}

      <Box
        sx={{
          p: isPage ? 2.5 : 2,
          borderTop: `1px solid ${cwpTokens.gray}`,
          display: 'flex',
          flexDirection: 'column',
          gap: 1,
        }}
      >
        {pendingFiles.length > 0 && (
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
            {pendingFiles.map((file, idx) => (
              <Chip
                key={`${file.name}-${idx}`}
                size="small"
                label={file.name}
                onDelete={sending ? undefined : () => setPendingFiles((prev) => prev.filter((_, i) => i !== idx))}
              />
            ))}
          </Box>
        )}
        <Box
          sx={{
            display: 'flex',
            gap: 1,
            alignItems: 'flex-end',
            maxWidth: isPage ? 920 : undefined,
            mx: isPage ? 'auto' : undefined,
            width: '100%',
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            style={{ display: 'none' }}
            onChange={(e) => {
              const next = Array.from(e.target.files ?? []);
              if (next.length) {
                setPendingFiles((prev) => [...prev, ...next].slice(0, 10));
              }
              e.target.value = '';
            }}
          />
          <Tooltip title="Adjuntar ficheros">
            <span>
              <IconButton
                size="small"
                aria-label="Adjuntar ficheros"
                disabled={sending || resetting}
                onClick={() => fileInputRef.current?.click()}
              >
                <AttachFileIcon fontSize="small" />
              </IconButton>
            </span>
          </Tooltip>
          <TextField
            fullWidth
            multiline
            minRows={2}
            maxRows={5}
            inputRef={inputRef}
            placeholder="Escribe tu mensaje…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending || resetting}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            sx={{
              flex: 1,
              minWidth: 0,
              '& .MuiOutlinedInput-notchedOutline legend': {
                width: 0,
                maxWidth: 0.01,
                padding: 0,
                fontSize: 0,
                lineHeight: 0,
              },
              '& .MuiOutlinedInput-root': {
                alignItems: 'flex-start',
                overflow: 'hidden',
                height: 'auto !important',
                minHeight: 56,
                maxHeight: 'none !important',
                py: 1,
              },
              '& .MuiOutlinedInput-input, & .MuiOutlinedInput-inputMultiline': {
                minHeight: '0 !important',
                height: 'auto !important',
                overflowY: 'auto !important',
                resize: 'none',
                lineHeight: 1.45,
                fontSize: typeScale.body,
                wordBreak: 'break-word',
                boxSizing: 'border-box',
                maxHeight: '7.5rem',
                py: 0.5,
                px: 1.5,
              },
            }}
          />
          <Tooltip title="Enviar (Enter)">
            <span>
              <IconButton
                onClick={() => handleSend()}
                disabled={sending || resetting || (!input.trim() && pendingFiles.length === 0)}
                aria-label="Enviar mensaje"
                sx={{
                  width: 40,
                  height: 40,
                  borderRadius: '10px',
                  bgcolor: colors.primary.main,
                  color: colors.primary.contrastText,
                  transition: 'transform 140ms cubic-bezier(0.16,1,0.3,1), background-color 140ms ease-out',
                  '&:hover': { bgcolor: colors.primary.dark, transform: 'translateY(-1px)' },
                  '&.Mui-disabled': { bgcolor: colors.background.button, color: colors.text.disabled },
                }}
              >
                <ArrowUpwardIcon fontSize="small" />
              </IconButton>
            </span>
          </Tooltip>
        </Box>
      </Box>

      {onResetSession && (
        <CorporateConfirmDialog
          open={resetConfirmOpen}
          onClose={() => setResetConfirmOpen(false)}
          title="Nueva conversación"
          intent="discard"
          confirmLabel="Empezar de nuevo"
          onConfirm={() => {
            setResetConfirmOpen(false);
            onResetSession();
          }}
          loading={resetting}
        >
          Se cerrará la conversación actual y se abrirá una sesión nueva con el mismo agente. El historial
          actual seguirá disponible en tu inbox.
        </CorporateConfirmDialog>
      )}
    </Box>
  );
}
