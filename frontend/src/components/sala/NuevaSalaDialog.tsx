/**
 * Diálogo «Nueva sala»: título, equipo (enjambre «negocio + tecnología» o
 * selección manual) y modo de edición del documento, con tarjetas seleccionables.
 */
import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  TextField,
  Typography,
} from '@mui/material';
import { ChatsCircle, PencilLine, Users } from '@phosphor-icons/react';
import { apiService } from '../../services/api';
import { ConsultableAgent } from '../../types/inbox';
import { SalaPresetMember, SalaRoom } from '../../types/sala';
import { colors, typography } from '../../theme/designTokens';
import { errorMessage } from '../../utils/errorMessage';

const mono = {
  fontFamily: typography.fontFamilyMono,
  fontSize: typography.fontSize.micro,
  letterSpacing: '0.1em',
  textTransform: 'uppercase',
  color: colors.text.secondary,
} as const;

function OptionCard({
  selected,
  onClick,
  title,
  desc,
  icon,
  children,
}: {
  selected: boolean;
  onClick: () => void;
  title: string;
  desc: string;
  icon: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <Box
      onClick={onClick}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') onClick();
      }}
      sx={{
        border: `1px solid ${selected ? colors.accentSecondary.main : colors.border.subtle}`,
        borderRadius: 2,
        p: 1.5,
        cursor: 'pointer',
        bgcolor: selected ? colors.accentSecondary.light : 'transparent',
        transition: 'border-color 150ms ease-out, background-color 150ms ease-out',
        '&:hover': { borderColor: colors.border.strong },
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Box sx={{ color: selected ? colors.accentSecondary.main : colors.text.secondary, display: 'flex' }}>{icon}</Box>
        <Typography sx={{ fontSize: typography.fontSize.body, fontWeight: 500, flex: 1 }}>{title}</Typography>
        <Box
          sx={{
            width: 10,
            height: 10,
            borderRadius: '50%',
            border: `1.5px solid ${selected ? colors.accentSecondary.main : colors.border.strong}`,
            bgcolor: selected ? colors.accentSecondary.main : 'transparent',
          }}
        />
      </Box>
      <Typography sx={{ fontSize: typography.fontSize.small, color: colors.text.secondary, mt: 0.5 }}>{desc}</Typography>
      {children}
    </Box>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return <Typography sx={{ ...mono, mb: 0.75 }}>{children}</Typography>;
}

export function NuevaSalaDialog({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (room: SalaRoom) => void;
}) {
  const [titulo, setTitulo] = useState('');
  const [equipo, setEquipo] = useState<'kit' | 'manual'>('kit');
  const [modo, setModo] = useState<'propuestas' | 'libre'>('propuestas');
  const [preset, setPreset] = useState<SalaPresetMember[] | null>(null);
  const [agents, setAgents] = useState<ConsultableAgent[] | null>(null);
  const [moderador, setModerador] = useState('');
  const [miembros, setMiembros] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setError('');
    apiService.getSalaPreset().then((p) => setPreset(p.miembros)).catch(() => setPreset([]));
    apiService.listConsultableAgents().then(setAgents).catch(() => setAgents([]));
  }, [open]);

  const otrosAgentes = useMemo(() => (agents ?? []).filter((a) => a.slug !== moderador), [agents, moderador]);
  const canSubmit = equipo === 'kit' || (Boolean(moderador) && miembros.length > 0);

  const submit = async () => {
    setBusy(true);
    setError('');
    try {
      const room = await apiService.createSala(
        equipo === 'kit'
          ? { titulo: titulo || undefined, kit: 'enjambre', modo }
          : { titulo: titulo || undefined, moderador, miembros, modo },
      );
      onCreated(room);
    } catch (err) {
      setError(errorMessage(err, 'No se pudo crear la sala.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Nueva sala de discusión</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2.5, pt: 1 }}>
        <TextField
          label="Título de la discusión"
          size="small"
          fullWidth
          value={titulo}
          onChange={(e) => setTitulo(e.target.value)}
          placeholder="p. ej. Marketplace de seguros para pymes"
          autoFocus
        />

        <Box>
          <SectionLabel>Equipo</SectionLabel>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <OptionCard
              selected={equipo === 'kit'}
              onClick={() => setEquipo('kit')}
              icon={<Users size={18} weight="bold" />}
              title="Enjambre «negocio + tecnología»"
              desc="Vera modera la mesa; estrategia, tecnología, riesgos, investigación, cliente y números. Se crean en tu departamento si no existen."
            >
              {equipo === 'kit' && (
                <Box sx={{ mt: 1 }}>
                  {(preset ?? []).map((m) => (
                    <Chip
                      key={m.slug}
                      size="small"
                      sx={{ mr: 0.5, mb: 0.5, opacity: m.existe ? 1 : 0.7 }}
                      variant={m.existe ? 'filled' : 'outlined'}
                      label={`${m.icono ? `${m.icono} ` : ''}${m.nombre} · ${m.rol}${m.existe ? '' : ' (nuevo)'}`}
                    />
                  ))}
                  {preset === null && <CircularProgress size={16} />}
                </Box>
              )}
            </OptionCard>

            <OptionCard
              selected={equipo === 'manual'}
              onClick={() => setEquipo('manual')}
              icon={<ChatsCircle size={18} weight="bold" />}
              title="Elegir agentes"
              desc="Elige quién modera (habla contigo en el chat) y quién participa en el canal."
            >
              {equipo === 'manual' && (
                <Box sx={{ mt: 1, display: 'flex', flexDirection: 'column', gap: 1 }}>
                  <SectionLabel>Moderador</SectionLabel>
                  <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
                    {(agents ?? []).map((a) => (
                      <Chip
                        key={a.slug}
                        size="small"
                        label={`${a.icon ? `${a.icon} ` : ''}${a.name}`}
                        color={moderador === a.slug ? 'primary' : 'default'}
                        onClick={(e) => {
                          e.stopPropagation();
                          setModerador(a.slug);
                          setMiembros((prev) => prev.filter((s) => s !== a.slug));
                        }}
                      />
                    ))}
                    {agents === null && <CircularProgress size={16} />}
                  </Box>
                  <SectionLabel>Enjambre (2+ miembros)</SectionLabel>
                  <List dense sx={{ maxHeight: 180, overflow: 'auto', border: `1px solid ${colors.border.subtle}`, borderRadius: 1 }}>
                    {otrosAgentes.map((a) => (
                      <ListItemButton
                        key={a.slug}
                        dense
                        onClick={(e) => {
                          e.stopPropagation();
                          setMiembros((prev) =>
                            prev.includes(a.slug) ? prev.filter((s) => s !== a.slug) : [...prev, a.slug],
                          );
                        }}
                      >
                        <ListItemIcon sx={{ minWidth: 30 }}>
                          <Checkbox edge="start" size="small" checked={miembros.includes(a.slug)} disableRipple />
                        </ListItemIcon>
                        <ListItemText primary={`${a.icon ? `${a.icon} ` : ''}${a.name}`} secondary={a.slug} />
                      </ListItemButton>
                    ))}
                  </List>
                </Box>
              )}
            </OptionCard>
          </Box>
        </Box>

        <Box>
          <SectionLabel>Edición del documento</SectionLabel>
          <Box sx={{ display: 'flex', gap: 1, flexDirection: { xs: 'column', sm: 'row' } }}>
            <Box sx={{ flex: 1 }}>
              <OptionCard
                selected={modo === 'propuestas'}
                onClick={() => setModo('propuestas')}
                icon={<PencilLine size={18} weight="bold" />}
                title="Por propuestas"
                desc="Los agentes proponen en el canal y la moderadora integra los cambios."
              />
            </Box>
            <Box sx={{ flex: 1 }}>
              <OptionCard
                selected={modo === 'libre'}
                onClick={() => setModo('libre')}
                icon={<PencilLine size={18} weight="duotone" />}
                title="Libre"
                desc="Cada agente edita el documento directamente durante el debate."
              />
            </Box>
          </Box>
        </Box>

        {error && <Alert severity="error">{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={() => void submit()} disabled={busy || !canSubmit}>
          {busy ? 'Creando…' : 'Crear sala'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
