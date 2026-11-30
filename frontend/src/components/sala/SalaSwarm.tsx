/**
 * Panel «Enjambre»: el canal del bus en vivo. Lo que los agentes se dicen entre
 * sí con carril de color por autor, meta en mono y entregas resumidas; y el
 * compositor para hablarles (a todos o a un miembro concreto).
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Box,
  Chip,
  CircularProgress,
  IconButton,
  Menu,
  MenuItem,
  Select,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { At, PaperPlaneRight } from '@phosphor-icons/react';
import { apiService } from '../../services/api';
import { SalaFeedItem, SalaMember, SalaRoom } from '../../types/sala';
import { colors, typography } from '../../theme/designTokens';
import { errorMessage } from '../../utils/errorMessage';

const POLL_MS = 3500;

const KIND_LABEL: Record<string, string> = {
  instruccion: 'instrucción',
  pregunta: 'pregunta',
  respuesta: 'respuesta',
  aviso: 'aviso',
  evento: 'evento',
};

const PALETTE = ['#E58C00', '#8FB3E0', '#4FBF72', '#B23A48', '#B8B8B8', '#8C5E2A', '#3E7C7B'];

function memberColor(miembro: SalaMember | undefined, fallback: string): string {
  if (miembro) {
    let h = 0;
    for (const ch of miembro.slug) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    return PALETTE[h % PALETTE.length];
  }
  let h = 0;
  for (const ch of fallback) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return PALETTE[h % PALETTE.length];
}

function shortName(slug: string) {
  return slug.replace(/^sala-/, '');
}

function timeLabel(iso: string | null) {
  if (!iso) return '';
  const d = new Date(iso);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function mono(extra?: object) {
  return {
    fontFamily: typography.fontFamilyMono,
    fontSize: typography.fontSize.micro,
    letterSpacing: '0.08em',
    ...extra,
  } as const;
}

function MemberStrip({
  room,
  onMention,
  onToggle,
}: {
  room: SalaRoom;
  onMention: (slug: string) => void;
  onToggle: (slug: string, activo: boolean) => void;
}) {
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const [menuSlug, setMenuSlug] = useState<string | null>(null);
  const member = room.miembros.find((m) => m.slug === menuSlug);

  return (
    <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', alignItems: 'center' }}>
      {room.miembros.map((m) => {
        const isMod = m.slug === room.moderador;
        return (
          <Tooltip key={m.slug} title={`${m.rol} · ${m.activo ? 'en la sala' : 'en pausa'}`}>
            <Chip
              size="small"
              variant="outlined"
              onClick={(e) => {
                setMenuSlug(m.slug);
                setAnchor(e.currentTarget);
              }}
              icon={<Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: memberColor(m, m.slug), ml: 0.5 }} />}
              label={`${m.icono ? `${m.icono} ` : ''}${m.nombre}${isMod ? ' · modera' : ''}`}
              sx={{
                opacity: m.activo ? 1 : 0.4,
                fontSize: typography.fontSize.micro,
                height: 22,
              }}
            />
          </Tooltip>
        );
      })}
      <Menu anchorEl={anchor} open={Boolean(anchor)} onClose={() => setAnchor(null)}>
        <MenuItem
          disabled={!member || member.slug === room.moderador}
          onClick={() => {
            setAnchor(null);
            if (member) onMention(member.slug);
          }}
        >
          Mencionar a {member?.nombre}
        </MenuItem>
        <MenuItem
          disabled={!member || member.slug === room.moderador}
          onClick={() => {
            setAnchor(null);
            if (member) onToggle(member.slug, !member.activo);
          }}
        >
          {member?.activo ? `Pausar a ${member?.nombre}` : `Reactivar a ${member?.nombre}`}
        </MenuItem>
      </Menu>
    </Box>
  );
}

function FeedMessage({ item, room }: { item: SalaFeedItem; room: SalaRoom }) {
  const miembro = room.miembros.find((m) => m.slug === item.sender_ref);
  const esPersona = item.sender_kind === 'persona';
  const color = esPersona ? colors.accentSecondary.main : memberColor(miembro, item.sender_ref || item.sender_label);
  const done = item.deliveries.filter((d) => d.estado === 'procesado').length;
  const failed = item.deliveries.filter((d) => d.estado === 'error').length;

  return (
    <Box sx={{ display: 'flex', gap: 1.25, py: 1.25 }}>
      <Box sx={{ width: 2, flexShrink: 0, borderRadius: 1, bgcolor: color, alignSelf: 'stretch' }} />
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75, flexWrap: 'wrap' }}>
          <Typography sx={{ ...mono({ fontWeight: 500, textTransform: 'uppercase' }), color }}>
            {miembro?.icono ? `${miembro.icono} ` : ''}
            {esPersona ? `${item.sender_label} · tú` : item.sender_label}
          </Typography>
          <Typography sx={{ ...mono(), color: colors.text.tertiary }}>
            {KIND_LABEL[item.kind] ?? item.kind}
            {item.subject ? ` · ${item.subject}` : ''}
            {` · ${timeLabel(item.created_at)}`}
          </Typography>
        </Box>
        <Typography
          sx={{
            fontSize: typography.fontSize.body,
            lineHeight: typography.lineHeight.body,
            color: colors.text.primary,
            whiteSpace: 'pre-wrap',
            wordBreak: 'break-word',
            mt: 0.25,
          }}
        >
          {item.body}
        </Typography>
        {item.deliveries.length > 0 && (
          <Typography sx={{ ...mono(), color: failed ? colors.error.main : colors.text.tertiary, mt: 0.5 }}>
            {`→ ${done}/${item.deliveries.length} entregas${failed ? ` · ${failed} con error` : ''}`}
          </Typography>
        )}
      </Box>
    </Box>
  );
}

export function SalaSwarm({ room, onRoom }: { room: SalaRoom; onRoom: (r: SalaRoom) => void }) {
  const [items, setItems] = useState<SalaFeedItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [input, setInput] = useState('');
  const [para, setPara] = useState<string>('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const endRef = useRef<HTMLDivElement>(null);
  const stickRef = useRef(true);
  const closed = room.status !== 'abierta';

  const refresh = useCallback(async () => {
    try {
      setItems(await apiService.getSalaFeed(room.id));
    } catch {
      // el feed reintenta solo en el siguiente tick
    } finally {
      setLoading(false);
    }
  }, [room.id]);

  useEffect(() => {
    setLoading(true);
    void refresh();
    const t = window.setInterval(() => {
      if (!document.hidden) void refresh();
    }, POLL_MS);
    return () => window.clearInterval(t);
  }, [refresh]);

  useEffect(() => {
    if (stickRef.current) endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [items.length]);

  const onScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const el = e.currentTarget;
    stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  const send = async () => {
    const texto = input.trim();
    if (!texto || closed) return;
    setSending(true);
    setError('');
    try {
      await apiService.sendSalaMessage(room.id, texto, para || undefined);
      setInput('');
      stickRef.current = true;
      await refresh();
    } catch (err) {
      setError(errorMessage(err, 'No se pudo enviar al enjambre.'));
    } finally {
      setSending(false);
    }
  };

  const toggleMember = async (slug: string, activo: boolean) => {
    try {
      onRoom(await apiService.setSalaMember(room.id, slug, activo));
    } catch (err) {
      setError(errorMessage(err, 'No se pudo cambiar el miembro.'));
    }
  };

  const activos = useMemo(() => room.miembros.filter((m) => m.activo && m.slug !== room.moderador), [room]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, minWidth: 0, bgcolor: colors.background.paper }}>
      <Box sx={{ px: 1.5, pt: 1.25, pb: 1, borderBottom: `1px solid ${colors.border.subtle}` }}>
        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1, mb: 1 }}>
          <Typography sx={{ ...mono({ textTransform: 'uppercase' }), color: colors.text.secondary }}>
            Enjambre
          </Typography>
          <Typography sx={{ ...mono(), color: colors.text.tertiary }}>#{room.canal}</Typography>
        </Box>
        <MemberStrip room={room} onMention={setPara} onToggle={(s, a) => void toggleMember(s, a)} />
      </Box>

      <Box onScroll={onScroll} sx={{ flex: 1, minHeight: 0, overflowY: 'auto', px: 1.5 }}>
        {loading && (
          <Box sx={{ display: 'grid', placeItems: 'center', py: 4 }}>
            <CircularProgress size={20} />
          </Box>
        )}
        {!loading && items.length === 0 && (
          <Typography sx={{ fontSize: typography.fontSize.body, color: colors.text.secondary, py: 3, textAlign: 'center' }}>
            El enjambre aún no ha hablado. Describe la idea en el chat o escríbeles aquí.
          </Typography>
        )}
        {items.map((m) => (
          <FeedMessage key={m.id} item={m} room={room} />
        ))}
        <div ref={endRef} />
      </Box>

      <Box
        sx={{
          p: 1,
          borderTop: `1px solid ${colors.border.subtle}`,
          display: 'flex',
          gap: 0.75,
          alignItems: 'flex-end',
        }}
      >
        <Select
          size="small"
          value={para}
          onChange={(e) => setPara(e.target.value)}
          displayEmpty
          disabled={closed}
          startAdornment={<At size={13} style={{ marginRight: 2 }} />}
          sx={{ minWidth: 92, fontSize: 12, height: 34 }}
        >
          <MenuItem value="">todos</MenuItem>
          {activos.map((m) => (
            <MenuItem key={m.slug} value={m.slug}>
              {shortName(m.slug)}
            </MenuItem>
          ))}
        </Select>
        <TextField
          size="small"
          fullWidth
          multiline
          maxRows={3}
          placeholder={closed ? 'Sala cerrada' : 'Habla al enjambre…'}
          value={input}
          disabled={closed}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              void send();
            }
          }}
        />
        <Tooltip title="Enviar al enjambre">
          <span>
            <IconButton size="small" color="primary" disabled={closed || sending || !input.trim()} onClick={() => void send()}>
              <PaperPlaneRight size={18} weight="fill" />
            </IconButton>
          </span>
        </Tooltip>
      </Box>
      {error && (
        <Typography sx={{ px: 1.5, pb: 1, fontSize: 12, color: 'error.main' }}>{error}</Typography>
      )}
    </Box>
  );
}
