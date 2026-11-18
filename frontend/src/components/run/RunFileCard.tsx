import { Box, Typography } from '@mui/material';
import DataObjectOutlinedIcon from '@mui/icons-material/DataObjectOutlined';
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined';
import ImageOutlinedIcon from '@mui/icons-material/ImageOutlined';
import InsertDriveFileOutlinedIcon from '@mui/icons-material/InsertDriveFileOutlined';
import PictureAsPdfOutlinedIcon from '@mui/icons-material/PictureAsPdfOutlined';
import TableChartOutlinedIcon from '@mui/icons-material/TableChartOutlined';
import { RunFile } from '../../types/runs';
import { colors, typeScale } from '../../theme/designTokens';
import { CorporateButton } from '../ui';
import {
  FILE_KIND_LABEL,
  FileTypeMeta,
  FileTypeTone,
  fileTypeMeta,
  formatBytes,
  formatDateTime,
  isSuspiciousRunFile,
  previewKindForFile,
} from './runShared';

const TONE_PALETTE: Record<FileTypeTone, { bg: string; fg: string }> = {
  excel: { bg: colors.success.light, fg: colors.success.dark },
  pdf: { bg: colors.error.light, fg: colors.error.dark },
  image: { bg: colors.info.light, fg: colors.info.dark },
  text: { bg: colors.background.secondary, fg: colors.slate.dark },
  data: { bg: colors.info.light, fg: colors.info.dark },
  doc: { bg: colors.badge.info.light, fg: colors.highlight.purple },
  other: { bg: colors.badge.accentSecondary.light, fg: colors.slate.dark },
};

function TypeIcon({ tone, size }: { tone: FileTypeTone; size: number }) {
  const props = { sx: { fontSize: size } };
  if (tone === 'excel') return <TableChartOutlinedIcon {...props} />;
  if (tone === 'pdf') return <PictureAsPdfOutlinedIcon {...props} />;
  if (tone === 'image') return <ImageOutlinedIcon {...props} />;
  if (tone === 'data') return <DataObjectOutlinedIcon {...props} />;
  if (tone === 'text' || tone === 'doc') return <DescriptionOutlinedIcon {...props} />;
  return <InsertDriveFileOutlinedIcon {...props} />;
}

export function FileTypeGlyph({
  filename,
  contentType = '',
  size = 'md',
}: {
  filename: string;
  contentType?: string;
  size?: 'sm' | 'md';
}) {
  const meta: FileTypeMeta = fileTypeMeta(filename, contentType);
  const palette = TONE_PALETTE[meta.tone];
  const box = size === 'sm' ? 36 : 48;
  return (
    <Box
      sx={{
        width: box,
        height: box,
        borderRadius: 1.5,
        bgcolor: palette.bg,
        color: palette.fg,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        flexShrink: 0,
        gap: 0.15,
      }}
      aria-hidden
    >
      <TypeIcon tone={meta.tone} size={size === 'sm' ? 16 : 20} />
      <Typography sx={{ fontSize: size === 'sm' ? 8 : 9, fontWeight: 800, letterSpacing: 0.3, lineHeight: 1 }}>
        {meta.ext}
      </Typography>
    </Box>
  );
}

export function RunFileCard({
  file,
  onDownload,
  onPreview,
}: {
  file: RunFile;
  onDownload: (file: RunFile) => void;
  onPreview?: (file: RunFile) => void;
}) {
  const kind = previewKindForFile(file.filename, file.content_type);
  const meta = fileTypeMeta(file.filename, file.content_type);
  const canPreview = Boolean(file.downloadable && kind !== 'download' && onPreview);
  const originLabel = file.origin === 'agente' ? 'generado por el agente' : 'aportado por persona';
  const suspicious = isSuspiciousRunFile(file);

  const open = () => {
    if (canPreview && onPreview) onPreview(file);
  };

  return (
    <Box
      role={canPreview ? 'button' : undefined}
      tabIndex={canPreview ? 0 : undefined}
      onClick={canPreview ? open : undefined}
      onKeyDown={
        canPreview
          ? (e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                open();
              }
            }
          : undefined
      }
      data-suspicious={suspicious ? 'true' : undefined}
      sx={{
        display: 'flex',
        alignItems: { xs: 'flex-start', sm: 'center' },
        flexWrap: { xs: 'wrap', sm: 'nowrap' },
        gap: 1.5,
        px: 1.5,
        py: 1.25,
        border: `1px solid ${suspicious ? colors.error.main : colors.border.subtle}`,
        borderRadius: 1.5,
        bgcolor: suspicious ? colors.error.light : colors.background.paper,
        cursor: canPreview ? 'pointer' : 'default',
        transition: 'border-color 0.15s ease, background-color 0.15s ease',
        '&:hover': canPreview
          ? {
              borderColor: suspicious ? colors.error.dark : colors.primary.main,
              bgcolor: suspicious ? colors.error.light : colors.background.secondary,
            }
          : { bgcolor: suspicious ? colors.error.light : colors.background.secondary },
      }}
    >
      <FileTypeGlyph filename={file.filename} contentType={file.content_type} />
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, lineHeight: 1.35 }} noWrap title={file.filename}>
          {file.filename}
        </Typography>
        <Typography
          sx={{
            fontSize: typeScale.micro,
            color: suspicious ? colors.error.dark : 'text.secondary',
            lineHeight: 1.45,
          }}
        >
          {meta.label} · {FILE_KIND_LABEL[file.kind] ?? file.kind} · {originLabel} · {formatBytes(file.size_bytes)} ·{' '}
          {formatDateTime(file.created_at)}
        </Typography>
        {suspicious && (
          <Typography sx={{ fontSize: typeScale.micro, fontWeight: 700, color: colors.error.main, lineHeight: 1.45, mt: 0.25 }}>
            Tamaño no plausible para un {meta.label} ({formatBytes(file.size_bytes)})
          </Typography>
        )}
      </Box>
      {file.downloadable ? (
        <Box sx={{ display: 'flex', gap: 1, flexShrink: 0, ml: { xs: 'auto', sm: 0 } }}>
          {canPreview && (
            <CorporateButton
              colorVariant="cancel"
              size="small"
              onClick={(e) => {
                e.stopPropagation();
                open();
              }}
            >
              Ver
            </CorporateButton>
          )}
          <CorporateButton
            colorVariant="cancel"
            size="small"
            onClick={(e) => {
              e.stopPropagation();
              onDownload(file);
            }}
          >
            {canPreview ? 'Descargar' : 'Descargar para abrir'}
          </CorporateButton>
        </Box>
      ) : (
        <Typography sx={{ fontSize: typeScale.caption, color: 'text.disabled', flexShrink: 0 }}>
          {file.purged_at ? 'Purgado por retención' : 'Solo metadatos'}
        </Typography>
      )}
    </Box>
  );
}
