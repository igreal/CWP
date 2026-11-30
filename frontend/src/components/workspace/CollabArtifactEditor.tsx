/**
 * Coedición en tiempo real (CWP10 · F2): BlockNote sobre Yjs, sala = artefacto.
 *
 * Varias personas editan a la vez; el agente escribe por sus tools (`artefacto_actualizar`).
 * Para no duplicar versiones, solo el «líder» de la sala (menor clientID conectado) guarda el
 * snapshot en CWP y aplica al documento compartido las versiones nuevas que escribe el agente.
 */
import { useEffect, useMemo, useRef, useState } from 'react';
import { Alert, Box, Chip, Typography } from '@mui/material';
import { BlockNoteView } from '@blocknote/mantine';
import { useCreateBlockNote } from '@blocknote/react';
import { es } from '@blocknote/core/locales';
import '@blocknote/mantine/style.css';
import * as Y from 'yjs';
import { WebsocketProvider } from 'y-websocket';
import { apiService } from '../../services/api';
import { CollabTicket, WorkspaceArtifact } from '../../types/workspace';
import { colors } from '../../theme/designTokens';

const SAVE_DEBOUNCE_MS = 1500;
const POLL_MS = 4000;
const CONNECT_TIMEOUT_MS = 6000;
const REMOTE_APPLY_IDLE_MS = 8000;

function wsBase(url: string) {
  if (/^wss?:\/\//.test(url)) return url;
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${window.location.host}${url}`;
}

function CollabSurface({
  sessionId,
  artifact,
  ticket,
  onFallback,
  onTicketExpired,
}: {
  sessionId: string;
  artifact: WorkspaceArtifact;
  ticket: CollabTicket;
  onFallback: () => void;
  onTicketExpired: (provider: WebsocketProvider) => void;
}) {
  const doc = useMemo(() => new Y.Doc(), [artifact.id]);
  const provider = useMemo(
    () => new WebsocketProvider(wsBase(ticket.url), ticket.room, doc, { params: { token: ticket.token } }),
    // El token se renueva en caliente (provider.params); no recrear el provider por ello.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [doc, ticket.room, ticket.url],
  );
  const meta = useMemo(() => doc.getMap<unknown>('cwp'), [doc]);
  const editor = useCreateBlockNote(
    {
      dictionary: es,
      collaboration: {
        provider,
        fragment: doc.getXmlFragment('document-store'),
        user: ticket.user,
        showCursorLabels: 'activity',
      },
    },
    [provider],
  );
  const [peers, setPeers] = useState(1);
  const [status, setStatus] = useState('Conectando…');
  const [notice, setNotice] = useState('');
  const applyingRemote = useRef(false);
  const saveTimer = useRef<number>();
  const lastLocalEdit = useRef(0);

  const isLeader = () => {
    const ids = [...provider.awareness.getStates().keys(), doc.clientID];
    return Math.min(...ids) === doc.clientID;
  };
  const serialize = () =>
    artifact.kind === 'html' ? editor.blocksToHTMLLossy(editor.document) : editor.blocksToMarkdownLossy(editor.document);
  const parse = (content: string) =>
    artifact.kind === 'html' ? editor.tryParseHTMLToBlocks(content) : editor.tryParseMarkdownToBlocks(content);
  const applyContent = (a: WorkspaceArtifact) => {
    applyingRemote.current = true;
    try {
      editor.replaceBlocks(editor.document, parse(a.content ?? ''));
      doc.transact(() => {
        meta.set('version', a.version);
        meta.set('dirty', false);
      });
    } finally {
      window.setTimeout(() => {
        applyingRemote.current = false;
      }, 0);
    }
  };

  const save = async () => {
    if (!isLeader() || !meta.get('dirty')) return;
    try {
      const a = await apiService.updateWorkspaceArtifact(sessionId, artifact.id, {
        content: serialize(),
        base_version: Number(meta.get('version') ?? artifact.version),
      });
      doc.transact(() => {
        meta.set('version', a.version);
        meta.set('dirty', false);
      });
      setStatus(`Guardado · v${a.version}`);
    } catch (err) {
      const res = (err as { response?: { status?: number; data?: { artifact?: WorkspaceArtifact } } }).response;
      if (res?.status === 409 && res.data?.artifact) {
        applyContent(res.data.artifact);
        setNotice(`El agente reescribió el documento (v${res.data.artifact.version}); se cargó su versión.`);
      } else setStatus('No se pudo guardar.');
    }
  };
  const saveRef = useRef(save);
  saveRef.current = save;

  useEffect(() => {
    const fallbackTimer = window.setTimeout(() => {
      if (!provider.wsconnected) onFallback();
    }, CONNECT_TIMEOUT_MS);
    const onStatus = ({ status: s }: { status: string }) => setStatus(s === 'connected' ? 'En directo' : 'Reconectando…');
    const onSync = (synced: boolean) => {
      if (!synced) return;
      // Siembra: la primera persona en abrir el artefacto carga su contenido en la sala.
      window.setTimeout(() => {
        if (meta.get('version') === undefined && isLeader()) applyContent(artifact);
      }, 400);
    };
    const onAwareness = () => {
      setPeers(provider.awareness.getStates().size);
      if (meta.get('dirty')) void saveRef.current();
    };
    const onClose = (event: CloseEvent | null) => {
      if (event?.code === 4001) onTicketExpired(provider);
    };
    provider.on('status', onStatus);
    provider.on('sync', onSync);
    provider.on('connection-close', onClose);
    provider.awareness.on('change', onAwareness);
    const poll = window.setInterval(async () => {
      if (!provider.synced || !isLeader()) return;
      try {
        const a = await apiService.getWorkspaceArtifact(sessionId, artifact.id);
        const current = Number(meta.get('version') ?? 0);
        // Con cambios locales sin guardar se espera a que la persona esté quieta un rato;
        // si el flag dirty quedara atascado (guardado fallido) el documento parecería congelado.
        const idleFor = Date.now() - lastLocalEdit.current;
        if (a.version > current && (!meta.get('dirty') || idleFor > REMOTE_APPLY_IDLE_MS)) {
          applyContent(a);
          if (String(a.updated_by ?? '').startsWith('agent'))
            setNotice(`El enjambre ha actualizado el documento (v${a.version}).`);
        }
      } catch {
        /* sin red: se reintenta en la siguiente vuelta */
      }
    }, POLL_MS);
    return () => {
      window.clearTimeout(fallbackTimer);
      window.clearInterval(poll);
      window.clearTimeout(saveTimer.current);
      provider.awareness.off('change', onAwareness);
      provider.destroy();
      doc.destroy();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [provider]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, gap: 1, p: 1.5 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Chip size="small" label={peers > 1 ? `${peers} editando` : 'solo tú'} />
        <Typography sx={{ fontSize: 12, color: colors.text.secondary, flex: 1 }}>{status}</Typography>
      </Box>
      {notice && (
        <Alert severity="info" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      <Box sx={{ flex: 1, minHeight: 0, overflow: 'auto', border: `1px solid ${colors.border.subtle}`, borderRadius: 1 }}>
        <BlockNoteView
          editor={editor}
          theme="light"
          onChange={() => {
            if (applyingRemote.current) return;
            lastLocalEdit.current = Date.now();
            meta.set('dirty', true);
            window.clearTimeout(saveTimer.current);
            saveTimer.current = window.setTimeout(() => void saveRef.current(), SAVE_DEBOUNCE_MS);
          }}
        />
      </Box>
    </Box>
  );
}

export function CollabArtifactEditor({
  sessionId,
  artifactId,
  onFallback,
}: {
  sessionId: string;
  artifactId: string;
  onFallback: () => void;
}) {
  const [artifact, setArtifact] = useState<WorkspaceArtifact | null>(null);
  const [ticket, setTicket] = useState<CollabTicket | null>(null);

  useEffect(() => {
    let alive = true;
    setArtifact(null);
    setTicket(null);
    Promise.all([apiService.getWorkspaceArtifact(sessionId, artifactId), apiService.getArtifactCollabTicket(sessionId, artifactId)])
      .then(([a, t]) => {
        if (!alive) return;
        setArtifact(a);
        setTicket(t);
      })
      .catch(() => alive && onFallback());
    return () => {
      alive = false;
    };
  }, [sessionId, artifactId, onFallback]);

  if (!artifact || !ticket) return <Typography sx={{ p: 2, color: colors.text.secondary }}>Abriendo editor…</Typography>;
  return (
    <CollabSurface
      key={artifact.id}
      sessionId={sessionId}
      artifact={artifact}
      ticket={ticket}
      onFallback={onFallback}
      onTicketExpired={(provider) => {
        apiService
          .getArtifactCollabTicket(sessionId, artifactId)
          .then((t) => {
            provider.params = { ...provider.params, token: t.token };
          })
          .catch(onFallback);
      }}
    />
  );
}
