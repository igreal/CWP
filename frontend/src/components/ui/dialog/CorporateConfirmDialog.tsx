/**
 * Diálogo de confirmación con variante warning (ámbar).
 * Uso: eliminar entidades, salir sin guardar un formulario de creación/edición, etc.
 */

import React from 'react';
import { useTranslation } from '../../../i18n/useTranslation';
import {
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogProps,
  Typography,
} from '@mui/material';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import ReportProblemIcon from '@mui/icons-material/ReportProblem';
import {
  CONFIRM_DIALOG_CLASS,
  confirmDialogContentSx,
  confirmDialogCriticalHintSx,
  confirmDialogPaperSx,
  confirmDialogTitleSx,
} from './dialogConfirmStyles';

/** delete: acción destructiva (botón error); discard: salir sin guardar (botón warning). */
export type ConfirmDialogIntent = 'delete' | 'discard';

export type CorporateConfirmDialogProps = Omit<DialogProps, 'title' | 'onClose'> & {
  open: boolean;
  onClose: () => void;
  title: React.ReactNode;
  /** Mensaje principal (string o nodos). */
  children: React.ReactNode;
  /** Texto secundario opcional bajo el mensaje. */
  hint?: React.ReactNode;
  cancelLabel?: string;
  confirmLabel: React.ReactNode;
  onConfirm: () => void;
  /** Por defecto: delete → error, discard → warning. */
  intent?: ConfirmDialogIntent;
  /** Sobrescribe el color del botón de confirmación. */
  confirmColor?: 'error' | 'warning' | 'primary';
  confirmDisabled?: boolean;
  loading?: boolean;
};

const intentDefaults: Record<
  ConfirmDialogIntent,
  { icon: React.ReactElement; confirmColor: 'error' | 'warning' }
> = {
  delete: { icon: <WarningAmberIcon className="corporate-confirm-dialog__icon" />, confirmColor: 'error' },
  discard: {
    icon: <ReportProblemIcon className="corporate-confirm-dialog__icon" />,
    confirmColor: 'warning',
  },
};

export const CorporateConfirmDialog: React.FC<CorporateConfirmDialogProps> = ({
  open,
  onClose,
  title,
  children,
  hint,
  cancelLabel,
  confirmLabel,
  onConfirm,
  intent = 'delete',
  confirmColor,
  confirmDisabled = false,
  loading = false,
  maxWidth = 'sm',
  fullWidth = true,
  PaperProps,
  ...dialogProps
}) => {
  const { t } = useTranslation();
  const defaults = intentDefaults[intent];
  const actionColor = confirmColor ?? defaults.confirmColor;

  const paperSx = {
    ...confirmDialogPaperSx(),
    ...(PaperProps?.sx as object),
  };

  return (
    <Dialog
      open={open}
      onClose={loading ? undefined : onClose}
      maxWidth={maxWidth}
      fullWidth={fullWidth}
      className={CONFIRM_DIALOG_CLASS}
      PaperProps={{ ...PaperProps, sx: paperSx }}
      {...dialogProps}
    >
      <Box
        component="h2"
        className="corporate-confirm-dialog__header"
        sx={confirmDialogTitleSx()}
      >
        {defaults.icon}
        <Box component="span" className="corporate-confirm-dialog__title-text">
          {title}
        </Box>
      </Box>
      <DialogContent sx={confirmDialogContentSx()}>
        {typeof children === 'string' ? <Typography component="p">{children}</Typography> : children}
        {hint ? (
          <Box
            component="p"
            className="corporate-confirm-dialog__critical"
            sx={confirmDialogCriticalHintSx()}
            role="note"
          >
            {hint}
          </Box>
        ) : null}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={loading} color="inherit">
          {cancelLabel ?? t('common.cancel')}
        </Button>
        <Button
          variant="contained"
          color={actionColor}
          onClick={onConfirm}
          disabled={confirmDisabled || loading}
          startIcon={loading ? <CircularProgress size={18} color="inherit" /> : undefined}
        >
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  );
};
