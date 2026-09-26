/**
 * Diálogo modal corporativo: título, contenido y acciones con espaciado del tema.
 */

import React, { useEffect, useRef } from 'react';
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  DialogProps,
  DialogTitle,
} from '@mui/material';
import { SxProps, Theme } from '@mui/material/styles';
import { dialogPaperSx } from '../../../theme/surfaceStyles';
import { SkeletonLoader } from '../SkeletonLoader';
import { dialogBodyScrollSx, dialogSectionsStackSx } from './dialogStyles';

export type CorporateDialogProps = Omit<DialogProps, 'title'> & {
  title: React.ReactNode;
  children: React.ReactNode;
  actions?: React.ReactNode;
  /** Apila hijos con gap entre secciones (recomendado con DialogSection). */
  stackSections?: boolean;
  loading?: boolean;
  contentDividers?: boolean;
  /** Contenido scrollable con altura flexible (formularios largos / wizards). */
  flexLayout?: boolean;
  /** Al cambiar, el cuerpo vuelve arriba (p. ej. paso de un wizard). */
  scrollResetKey?: React.Key;
  contentSx?: SxProps<Theme>;
};

export const CorporateDialog: React.FC<CorporateDialogProps> = ({
  open,
  onClose,
  title,
  children,
  actions,
  stackSections = true,
  loading = false,
  contentDividers = false,
  flexLayout = false,
  scrollResetKey,
  contentSx,
  maxWidth = 'md',
  fullWidth = true,
  PaperProps,
  ...dialogProps
}) => {
  const contentRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    contentRef.current?.scrollTo({ top: 0, left: 0 });
  }, [open, scrollResetKey]);

  const paperSx = {
    ...dialogPaperSx(),
    ...(flexLayout
      ? {
          display: 'flex',
          flexDirection: 'column',
          maxHeight: '92vh',
          overflow: 'hidden',
        }
      : {}),
    ...(PaperProps?.sx as object),
  };

  const mergedContentSx: SxProps<Theme> = [
    ...(flexLayout
      ? [{ flex: '1 1 auto', overflow: 'auto', minHeight: 0 }, dialogBodyScrollSx()]
      : []),
    ...(contentSx ? (Array.isArray(contentSx) ? contentSx : [contentSx]) : []),
  ];

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth={maxWidth}
      fullWidth={fullWidth}
      PaperProps={{ ...PaperProps, sx: paperSx }}
      {...dialogProps}
    >
      <DialogTitle
        title={typeof title === 'string' ? title : undefined}
        sx={{
          flexShrink: 0,
          overflowWrap: 'anywhere',
          display: '-webkit-box',
          WebkitBoxOrient: 'vertical',
          WebkitLineClamp: 2,
          overflow: 'hidden',
        }}
      >
        {title}
      </DialogTitle>
      <DialogContent ref={contentRef} dividers={contentDividers} sx={mergedContentSx}>
        {loading ? (
          <SkeletonLoader variant="text" count={5} sx={{ py: 2 }} />
        ) : stackSections ? (
          <Box sx={dialogSectionsStackSx()}>{children}</Box>
        ) : (
          children
        )}
      </DialogContent>
      {actions ? <DialogActions sx={{ flexShrink: 0 }}>{actions}</DialogActions> : null}
    </Dialog>
  );
};
