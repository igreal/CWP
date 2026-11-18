import { Box, Chip, IconButton, Tooltip, Typography } from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import CloseIcon from '@mui/icons-material/Close';
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined';
import OpenInFullIcon from '@mui/icons-material/OpenInFull';
import type { ReactNode } from 'react';
import { RunDetail } from '../../types/runs';
import { colors, typeScale } from '../../theme/designTokens';
import { CorporateButton } from '../ui';
import { formatDateTime, RUN_STATUS_LABEL } from './runShared';

type StatusChip = { label: string; color: 'default' | 'success' | 'warning' | 'error' | 'info' };

interface RunIdentityHeaderProps {
  run: RunDetail | null;
  status: StatusChip | null;
  variant: 'drawer' | 'expediente';
  onFullscreen?: () => void;
  onClose?: () => void;
  onDownloadTrace?: () => void;
  extraActions?: ReactNode;
}

export function RunIdentityHeader({
  run,
  status,
  variant,
  onFullscreen,
  onClose,
  onDownloadTrace,
  extraActions,
}: RunIdentityHeaderProps) {
  const resolved = status ?? (run ? RUN_STATUS_LABEL[run.status] ?? { label: run.status, color: 'default' as const } : null);
  const expediente = variant === 'expediente';

  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: expediente ? 'flex-start' : 'center',
        flexWrap: 'wrap',
        gap: 1.5,
        px: 2.5,
        py: expediente ? 1.75 : 2,
        borderBottom: run?.dry_run ? `2px solid ${colors.warning.main}` : `1px solid ${colors.border.subtle}`,
        bgcolor: run?.dry_run ? colors.background.cremaHover : colors.background.paper,
      }}
    >
      {expediente && onClose && (
        <CorporateButton
          colorVariant="cancel"
          size="small"
          startIcon={<ArrowBackIcon />}
          onClick={onClose}
          sx={{ mt: 0.25 }}
        >
          Volver al inbox
        </CorporateButton>
      )}
      <Typography sx={{ fontSize: 26, lineHeight: 1 }}>{run?.agent_icon ?? '⚙️'}</Typography>
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography sx={{ fontWeight: 700, fontSize: typeScale.subtitle }}>
          Ciclo · {run?.agent_name ?? 'Ejecución'}
        </Typography>
        <Typography
          sx={{ fontFamily: 'monospace', fontSize: typeScale.micro, color: 'text.disabled' }}
          noWrap
          title={run?.correlation_id ?? ''}
        >
          {run?.correlation_id ?? ''}
        </Typography>
        {expediente && run && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mt: 0.5 }}>
            Lanzado {formatDateTime(run.created_at)} · Actualizado {formatDateTime(run.updated_at)}
            {' · '}
            Turnos {run.turns_used}/{run.max_turns}
          </Typography>
        )}
      </Box>
      {run?.dry_run ? (
        <Tooltip title="Modo prueba: las tools con efecto externo no se ejecutan de verdad.">
          <Chip
            size="small"
            label="MODO PRUEBA"
            color="warning"
            sx={{ fontWeight: 700, letterSpacing: '0.04em' }}
          />
        </Tooltip>
      ) : run ? (
        <Tooltip title="Modo real: las tools con efecto externo se ejecutan de verdad.">
          <Chip
            size="small"
            label="MODO REAL"
            sx={{
              fontWeight: 700,
              letterSpacing: '0.04em',
              color: colors.error.dark,
              border: `1px solid ${colors.error.main}`,
              bgcolor: colors.error.light,
            }}
          />
        </Tooltip>
      ) : null}
      {resolved && <Chip size="small" label={resolved.label} color={resolved.color} />}
      {extraActions}
      {onDownloadTrace && (
        <Tooltip title="Descargar trazabilidad completa del ciclo (solo administradores)">
          <CorporateButton
            colorVariant="cancel"
            size="small"
            startIcon={<DownloadOutlinedIcon />}
            onClick={onDownloadTrace}
          >
            Trazabilidad
          </CorporateButton>
        </Tooltip>
      )}
      {onFullscreen && (
        <Tooltip title="Abrir en pantalla completa">
          <IconButton onClick={onFullscreen} size="small" aria-label="Pantalla completa">
            <OpenInFullIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      )}
      {!expediente && onClose && (
        <IconButton onClick={onClose} aria-label="Cerrar">
          <CloseIcon />
        </IconButton>
      )}
    </Box>
  );
}
