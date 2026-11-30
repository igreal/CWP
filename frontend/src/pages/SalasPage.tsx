/**
 * Salas de discusión: lista de salas y creación (enjambre + documento vivo).
 */
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, CircularProgress, Typography } from '@mui/material';
import { Plus, UsersThree } from '@phosphor-icons/react';
import { apiService } from '../services/api';
import { sinceLabel } from '../services/busApi';
import { SalaRoom } from '../types/sala';
import { colors, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';
import { NuevaSalaDialog } from '../components/sala/NuevaSalaDialog';

const mono = {
  fontFamily: typography.fontFamilyMono,
  fontSize: typography.fontSize.micro,
  letterSpacing: '0.1em',
  textTransform: 'uppercase',
} as const;

function SalaRow({ room, onOpen }: { room: SalaRoom; onOpen: () => void }) {
  const abierta = room.status === 'abierta';
  const miembros = room.miembros.filter((m) => m.slug !== room.moderador);
  const mod = room.miembros.find((m) => m.slug === room.moderador);
  return (
    <Box
      component="button"
      onClick={onOpen}
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 2,
        width: '100%',
        textAlign: 'left',
        border: 'none',
        borderBottom: `1px solid ${colors.border.subtle}`,
        bgcolor: 'transparent',
        cursor: 'pointer',
        px: 1,
        py: 1.75,
        '&:hover': { bgcolor: colors.background.cremaHover },
      }}
    >
      <Box
        sx={{
          width: 8,
          height: 8,
          borderRadius: '50%',
          flexShrink: 0,
          bgcolor: abierta ? colors.success.main : colors.text.tertiary,
          boxShadow: abierta ? `0 0 8px ${colors.success.main}` : 'none',
        }}
      />
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Typography sx={{ fontSize: typography.fontSize.subtitle, fontWeight: 500, color: colors.text.primary }} noWrap>
          {room.titulo || 'Sala sin título'}
        </Typography>
        <Typography sx={{ ...mono, color: colors.text.secondary, textTransform: 'none', mt: 0.25 }} noWrap>
          {`modera ${mod?.icono ? `${mod.icono} ` : ''}${mod?.nombre ?? room.moderador} · ${miembros.length} en el enjambre · edición ${room.modo_edicion}`}
        </Typography>
      </Box>
      <Typography sx={{ ...mono, color: colors.text.tertiary, flexShrink: 0 }}>
        {sinceLabel(room.updated_at)}
      </Typography>
      <Typography
        sx={{
          ...mono,
          flexShrink: 0,
          color: abierta ? colors.success.main : colors.text.secondary,
        }}
      >
        {room.status}
      </Typography>
    </Box>
  );
}

export function SalasPage() {
  const navigate = useNavigate();
  const [salas, setSalas] = useState<SalaRoom[] | null>(null);
  const [error, setError] = useState('');
  const [creating, setCreating] = useState(false);

  const load = useCallback(() => {
    apiService
      .listSalas()
      .then(setSalas)
      .catch((err) => setError(errorMessage(err, 'No se pudieron cargar las salas.')));
  }, []);

  useEffect(load, [load]);

  return (
    <Box sx={{ px: { xs: 2, md: 4 }, py: { xs: 2.5, md: 4 }, maxWidth: 1080, mx: 'auto', width: '100%' }}>
      <Box sx={{ display: 'flex', alignItems: 'flex-end', gap: 2, mb: 1 }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography sx={{ ...mono, color: colors.text.tertiary }}>Salas</Typography>
          <Typography sx={{ fontSize: typography.fontSize.h3, fontWeight: 500, mt: 0.25 }}>
            Discusión con enjambre
          </Typography>
        </Box>
        <Button
          variant="contained"
          size="small"
          startIcon={<Plus size={15} weight="bold" />}
          onClick={() => setCreating(true)}
        >
          Nueva sala
        </Button>
      </Box>

      <Typography sx={{ fontSize: typography.fontSize.body, color: colors.text.secondary, mb: 3.5, maxWidth: 560 }}>
        Una mesa de agentes que discuten tu idea sobre un documento vivo: hablas con la moderadora,
        el enjambre delibera y el análisis queda escrito.
      </Typography>

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {salas === null && !error && (
        <Box sx={{ display: 'grid', placeItems: 'center', py: 6 }}>
          <CircularProgress size={24} />
        </Box>
      )}
      {salas?.length === 0 && (
        <Box
          sx={{
            border: `1px dashed ${colors.border.strong}`,
            borderRadius: 2,
            p: 4,
            textAlign: 'center',
          }}
        >
          <UsersThree size={28} weight="thin" style={{ color: colors.text.tertiary }} />
          <Typography sx={{ fontSize: typography.fontSize.body, color: colors.text.secondary, mt: 1 }}>
            Aún no tienes salas. Crea una para discutir una idea con el enjambre.
          </Typography>
        </Box>
      )}

      <Box sx={{ borderTop: `1px solid ${colors.border.subtle}` }}>
        {(salas ?? []).map((room) => (
          <SalaRow key={room.id} room={room} onOpen={() => navigate(`/app/salas/${room.id}`)} />
        ))}
      </Box>

      <NuevaSalaDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(room) => {
          setCreating(false);
          navigate(`/app/salas/${room.id}`);
        }}
      />
    </Box>
  );
}
