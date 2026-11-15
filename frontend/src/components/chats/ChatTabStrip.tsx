/**
 * Tira de pestañas de chats, estilo editor: icono del agente, nombre,
 * cierre al pasar el ratón y reordenación arrastrando. La pestaña «+»
 * abre el selector de agentes para iniciar una conversación nueva.
 */
import { useRef, useState } from 'react';
import { Box, IconButton, ListItemIcon, ListItemText, Menu, MenuItem, TextField, Tooltip, Typography, CircularProgress } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import CloseIcon from '@mui/icons-material/Close';
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined';
import { ChatTab, useChatTabs } from '../../contexts/ChatTabsContext';
import { ConsultableAgent } from '../../types/inbox';
import { colors, fx, typeScale } from '../../theme/designTokens';
import { Sonny } from '../sonny/Sonny';

export function ChatTabStrip({
  agents,
  onNewChat,
  creating,
  trailing,
}: {
  agents: ConsultableAgent[] | null;
  onNewChat: (agent: ConsultableAgent) => void;
  creating?: boolean;
  /** Contenido extra a la derecha (p. ej. botón del inspector). */
  trailing?: React.ReactNode;
}) {
  const { tabs, activeSessionId, closeTab, moveTab } = useChatTabs();
  const [pickerAnchor, setPickerAnchor] = useState<HTMLElement | null>(null);
  const [filter, setFilter] = useState('');
  const dragId = useRef<string | null>(null);

  const filtered = (agents ?? []).filter(
    (a) => !filter || a.name.toLowerCase().includes(filter.toLowerCase()),
  );

  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'stretch',
        height: 42,
        borderBottom: `1px solid ${colors.border.subtle}`,
        bgcolor: colors.background.default,
        flexShrink: 0,
        minWidth: 0,
      }}
    >
      <Box
        role="tablist"
        aria-label="Chats abiertos"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          // Soltar fuera de una pestaña (hueco final) mueve al final.
          if ((e.target as HTMLElement).closest('[data-session]')) return;
          const from = dragId.current;
          dragId.current = null;
          if (from) moveTab(from, null);
        }}
        sx={{
          display: 'flex',
          alignItems: 'stretch',
          overflowX: 'auto',
          overflowY: 'hidden',
          flex: 1,
          minWidth: 0,
          scrollbarWidth: 'thin',
          '&::-webkit-scrollbar': { height: 4 },
        }}
      >
        {tabs.map((tab) => (
          <ChatTabItem
            key={tab.sessionId}
            tab={tab}
            active={tab.sessionId === activeSessionId}
            onClose={() => closeTab(tab.sessionId)}
            onDragStart={() => { dragId.current = tab.sessionId; }}
            onDragOver={(e) => e.preventDefault()}
            onDrop={() => {
              const from = dragId.current;
              dragId.current = null;
              if (from && from !== tab.sessionId) moveTab(from, tab.sessionId);
            }}
          />
        ))}
        <Tooltip title="Nuevo chat">
          <IconButton
            size="small"
            onClick={(e) => setPickerAnchor(e.currentTarget)}
            aria-label="Nuevo chat"
            sx={{ alignSelf: 'center', mx: 0.5, borderRadius: '6px' }}
          >
            {creating ? <CircularProgress size={14} /> : <AddIcon fontSize="small" />}
          </IconButton>
        </Tooltip>
      </Box>

      {trailing && (
        <Box sx={{ display: 'flex', alignItems: 'center', px: 0.5, borderLeft: `1px solid ${colors.border.subtle}` }}>
          {trailing}
        </Box>
      )}

      <Menu
        anchorEl={pickerAnchor}
        open={Boolean(pickerAnchor)}
        onClose={() => { setPickerAnchor(null); setFilter(''); }}
        slotProps={{ paper: { sx: { width: 300, maxHeight: 420 } } }}
        MenuListProps={{ sx: { pt: 0 } }}
      >
        <Box sx={{ p: 1, position: 'sticky', top: 0, bgcolor: 'background.paper', zIndex: 1 }}>
          <TextField
            size="small"
            fullWidth
            autoFocus
            placeholder="Buscar agente…"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          />
        </Box>
        {(agents ?? []).length === 0 && (
          <MenuItem disabled>Cargando agentes…</MenuItem>
        )}
        {filtered.map((a) => (
          <MenuItem
            key={a.slug}
            onClick={() => {
              setPickerAnchor(null);
              setFilter('');
              onNewChat(a);
            }}
          >
            <ListItemIcon sx={{ minWidth: 32 }}>
              <Sonny seed={a.slug} size={22} still title={null} />
            </ListItemIcon>
            <ListItemText primaryTypographyProps={{ fontSize: typeScale.body }}>{a.name}</ListItemText>
          </MenuItem>
        ))}
        {agents && filtered.length === 0 && (
          <MenuItem disabled>
            <ListItemIcon sx={{ minWidth: 32 }}>
              <SmartToyOutlinedIcon fontSize="small" />
            </ListItemIcon>
            Sin resultados
          </MenuItem>
        )}
      </Menu>
    </Box>
  );
}

function ChatTabItem({
  tab,
  active,
  onClose,
  onDragStart,
  onDragOver,
  onDrop,
}: {
  tab: ChatTab;
  active: boolean;
  onClose: () => void;
  onDragStart: () => void;
  onDragOver: (e: React.DragEvent) => void;
  onDrop: () => void;
}) {
  const { activateTab } = useChatTabs();
  return (
    <Box
      role="tab"
      aria-selected={active}
      draggable
      onDragStart={onDragStart}
      onDragOver={onDragOver}
      onDrop={onDrop}
      onClick={() => activateTab(tab.sessionId)}
      sx={{
        position: 'relative',
        display: 'flex',
        alignItems: 'center',
        gap: 0.75,
        pl: 1.25,
        pr: 0.5,
        minWidth: 0,
        maxWidth: { xs: 150, sm: 200 },
        flexShrink: 0,
        cursor: 'pointer',
        userSelect: 'none',
        borderRight: `1px solid ${colors.border.subtle}`,
        bgcolor: active ? colors.background.paper : 'transparent',
        color: active ? colors.text.primary : colors.text.secondary,
        boxShadow: active ? `inset 0 -2px 0 ${colors.sidebar.activeAccent}` : 'none',
        transition: `background-color ${fx.duration.fast}ms ${fx.ease}`,
        '&:hover': { bgcolor: active ? colors.background.paper : colors.background.secondary, color: colors.text.primary },
        '&:hover .tab-close': { opacity: 1 },
      }}
      data-session={tab.sessionId}
      component="div"
    >
      <Sonny seed={tab.agentSonny || tab.agentSlug || tab.sessionId} size={20} still title={null} />
      <Typography
        noWrap
        sx={{
          fontSize: typeScale.caption,
          fontWeight: active ? 600 : 400,
          minWidth: 0,
          flex: 1,
        }}
        title={tab.agentName}
      >
        {tab.agentName}
      </Typography>
      <IconButton
        className="tab-close"
        size="small"
        aria-label={`Cerrar chat con ${tab.agentName}`}
        onClick={(e) => {
          e.stopPropagation();
          onClose();
        }}
        sx={{
          p: 0.25,
          borderRadius: '4px',
          opacity: active ? 1 : 0,
          color: 'inherit',
          transition: `opacity ${fx.duration.fast}ms ease-out`,
          '&:hover': { bgcolor: colors.background.button },
        }}
      >
        <CloseIcon sx={{ fontSize: 14 }} />
      </IconButton>
    </Box>
  );
}
