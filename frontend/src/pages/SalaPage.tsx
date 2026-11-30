/**
 * Sala de discusión: tres paneles repartiendo toda la pantalla.
 *
 *   Chat (persona ↔ moderadora) · Enjambre (canal del bus en vivo) · Documento (lienzo).
 *
 * La moderadora sintetiza las rondas en el documento y narra lo esencial al chat;
 * la persona puede hablar al enjambre entero o a un miembro, y editar el
 * documento a mano como cualquier artefacto del lienzo.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  IconButton,
  Tab,
  Tabs,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import { ArrowLeft, Lock, LockOpen, Users } from '@phosphor-icons/react';
import { apiService } from '../services/api';
import { ChatSession, ChatStreamEvent } from '../types/inbox';
import { OpenApp } from '../types/workspace';
import { SalaRoom } from '../types/sala';
import { ChatPanel } from '../components/ChatPanel';
import { AgentWorkspace } from '../components/workspace/AgentWorkspace';
import { SalaSwarm } from '../components/sala/SalaSwarm';
import { SalaSplit } from '../components/sala/SalaSplit';
import { colors, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';

const CHAT_POLL_MS = 5000;
const LS_SPLIT = 'cwp_sala_split_v2';
type Pane = 'chat' | 'enjambre' | 'doc';

const mono = {
  fontFamily: typography.fontFamilyMono,
  fontSize: typography.fontSize.micro,
  letterSpacing: '0.1em',
  textTransform: 'uppercase',
} as const;

function StatusDot({ status }: { status: string }) {
  const open = status === 'abierta';
  return (
    <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75 }}>
      <Box
        sx={{
          width: 7,
          height: 7,
          borderRadius: '50%',
          bgcolor: open ? colors.success.main : colors.text.tertiary,
          boxShadow: open ? `0 0 6px ${colors.success.main}` : 'none',
        }}
      />
      <Typography sx={{ ...mono, color: open ? colors.success.main : colors.text.secondary }}>{status}</Typography>
    </Box>
  );
}

export function SalaPage() {
  const { salaId } = useParams<{ salaId: string }>();
  const navigate = useNavigate();
  const theme = useTheme();
  const wide = useMediaQuery(theme.breakpoints.up('lg'));

  const [room, setRoom] = useState<SalaRoom | null>(null);
  const [session, setSession] = useState<ChatSession | null>(null);
  const [error, setError] = useState('');
  const [pane, setPane] = useState<Pane>('chat');
  const [refreshKey, setRefreshKey] = useState(0);
  const [openApps, setOpenApps] = useState<OpenApp[]>([]);
  const [activeKey, setActiveKey] = useState('');
  const [busyStatus, setBusyStatus] = useState(false);
  const sendRef = useRef<((text: string) => void) | null>(null);
  const lastMsgId = useRef<string>('');
  const lastDocVer = useRef<number>(0);

  // Sala + sesión del chat con la moderadora.
  useEffect(() => {
    if (!salaId) return;
    let alive = true;
    apiService
      .getSala(salaId)
      .then(async (r) => {
        if (!alive) return;
        setRoom(r);
        const s = await apiService.getChatSession(r.session_id);
        if (!alive) return;
        lastMsgId.current = s.messages[s.messages.length - 1]?.id ?? '';
        setSession(s);
      })
      .catch((err) => {
        if (alive) setError(errorMessage(err, 'No se pudo abrir la sala.'));
      });
    return () => {
      alive = false;
    };
  }, [salaId]);

  // La moderadora puede escribir al chat desde sus turnos del bus (síntesis de
  // ronda): sondeo ligero que trae esos mensajes y despierta el lienzo; también
  // vigila la versión del documento para refrescarlo en vivo.
  useEffect(() => {
    if (!room?.session_id || room.status !== 'abierta') return;
    const t = window.setInterval(() => {
      if (document.hidden) return;
      apiService
        .getChatSession(room.session_id)
        .then((s) => {
          const last = s.messages[s.messages.length - 1]?.id ?? '';
          if (last !== lastMsgId.current) {
            lastMsgId.current = last;
            setSession(s);
            setRefreshKey((k) => k + 1);
          }
        })
        .catch(() => undefined);
      if (room.doc_artifact_id) {
        apiService
          .getWorkspaceArtifact(room.session_id, room.doc_artifact_id)
          .then((a) => {
            if (a.version !== lastDocVer.current) {
              lastDocVer.current = a.version;
              setRefreshKey((k) => k + 1);
            }
          })
          .catch(() => undefined);
      }
    }, CHAT_POLL_MS);
    return () => window.clearInterval(t);
  }, [room?.session_id, room?.status, room?.doc_artifact_id]);

  const openApp = useCallback((app: OpenApp) => {
    setOpenApps((prev) => (prev.some((a) => a.key === app.key) ? prev : [...prev, app]));
    setActiveKey(app.key);
  }, []);

  const onStreamEvent = useCallback((event: ChatStreamEvent) => {
    if (event.type === 'tool_done' && String(event.tool).startsWith('artefacto_')) {
      setRefreshKey((k) => k + 1);
    }
  }, []);

  const toggleStatus = async () => {
    if (!room) return;
    setBusyStatus(true);
    try {
      setRoom(await apiService.setSalaStatus(room.id, room.status === 'abierta'));
    } catch (err) {
      setError(errorMessage(err, 'No se pudo cambiar el estado de la sala.'));
    } finally {
      setBusyStatus(false);
    }
  };

  if (error && !room) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="error">{error}</Alert>
      </Box>
    );
  }
  if (!room || !session) {
    return (
      <Box sx={{ flex: 1, display: 'grid', placeItems: 'center' }}>
        <CircularProgress size={24} />
      </Box>
    );
  }

  const chatPane = (
    <ChatPanel
      session={session}
      suggestions={[]}
      onSessionUpdate={(s) => {
        lastMsgId.current = s.messages[s.messages.length - 1]?.id ?? lastMsgId.current;
        setSession(s);
        setRefreshKey((k) => k + 1);
      }}
      variant="page"
      autoFocus={pane === 'chat'}
      onStreamEvent={onStreamEvent}
      onOpenApp={openApp}
      sendRef={sendRef}
    />
  );

  const swarmPane = <SalaSwarm room={room} onRoom={setRoom} />;

  const docPane = (
    <AgentWorkspace
      sessionId={room.session_id}
      focusArtifactId={room.doc_artifact_id}
      openApps={openApps}
      activeKey={activeKey}
      onActivate={setActiveKey}
      onOpenApp={openApp}
      onCloseApp={(key) => setOpenApps((prev) => prev.filter((a) => a.key !== key))}
      onClose={() => undefined}
      refreshKey={refreshKey}
      onSendMessage={(text) => sendRef.current?.(text)}
    />
  );

  const miembros = room.miembros.filter((m) => m.slug !== room.moderador && m.activo);
  const moderador = room.miembros.find((m) => m.slug === room.moderador);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      {/* Cabecera */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          gap: 1.25,
          px: { xs: 1.5, md: 2.5 },
          py: 1,
          borderBottom: `1px solid ${colors.border.subtle}`,
          bgcolor: colors.background.paper,
        }}
      >
        <Tooltip title="Volver a salas">
          <IconButton size="small" onClick={() => navigate('/app/salas')} sx={{ color: colors.text.secondary }}>
            <ArrowLeft size={18} weight="bold" />
          </IconButton>
        </Tooltip>
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={{ ...mono, color: colors.text.tertiary }}>Sala · #{room.canal}</Typography>
          <Typography sx={{ fontSize: typography.fontSize.subtitle, fontWeight: 500 }} noWrap>
            {room.titulo || 'Sala'}
          </Typography>
        </Box>
        <StatusDot status={room.status} />
        <Box sx={{ flex: 1 }} />
        <Tooltip title={`Modera ${moderador?.nombre ?? room.moderador} · edición ${room.modo_edicion}`}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, color: colors.text.secondary }}>
            <Users size={15} weight="bold" />
            <Typography sx={{ ...mono, color: colors.text.secondary }}>{miembros.length + 1}</Typography>
          </Box>
        </Tooltip>
        <Button
          size="small"
          variant="outlined"
          disabled={busyStatus}
          startIcon={room.status === 'abierta' ? <Lock size={14} /> : <LockOpen size={14} />}
          onClick={() => void toggleStatus()}
        >
          {room.status === 'abierta' ? 'Cerrar sala' : 'Reabrir sala'}
        </Button>
      </Box>

      {error && <Alert severity="warning">{error}</Alert>}

      {/* Split de tres paneles en pantallas anchas; pestañas en el resto */}
      {wide ? (
        <SalaSplit
          storageKey={LS_SPLIT}
          defaultFracs={[0.24, 0.58]}
          panes={[
            { key: 'chat', railLabel: `Chat · ${moderador?.nombre ?? 'moderadora'}`, node: chatPane },
            { key: 'enjambre', railLabel: 'Enjambre', node: swarmPane },
            { key: 'doc', railLabel: 'Documento', node: docPane },
          ]}
        />
      ) : (
        <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
          <Tabs
            value={pane}
            onChange={(_, v) => setPane(v)}
            sx={{ borderBottom: `1px solid ${colors.border.subtle}`, minHeight: 38, px: 1 }}
          >
            <Tab value="chat" label="Chat" sx={{ minHeight: 38 }} />
            <Tab value="enjambre" label="Enjambre" sx={{ minHeight: 38 }} />
            <Tab value="doc" label="Documento" sx={{ minHeight: 38 }} />
          </Tabs>
          <Box sx={{ flex: 1, minHeight: 0, display: 'flex' }}>
            <Box sx={{ flex: 1, minWidth: 0, display: pane === 'chat' ? 'flex' : 'none' }}>{chatPane}</Box>
            <Box sx={{ flex: 1, minWidth: 0, display: pane === 'enjambre' ? 'flex' : 'none' }}>{swarmPane}</Box>
            <Box sx={{ flex: 1, minWidth: 0, display: pane === 'doc' ? 'flex' : 'none' }}>{docPane}</Box>
          </Box>
        </Box>
      )}
    </Box>
  );
}
