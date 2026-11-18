import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  Drawer,
  IconButton,
  Tooltip,
  Typography,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import DownloadIcon from '@mui/icons-material/Download';
import EditIcon from '@mui/icons-material/Edit';
import { CorporateButton, CorporateTableChip, CorporateTextField } from '../ui';
import { colors, cwpTokens, typeScale } from '../../theme/designTokens';
import type { KnowledgeFile } from '../../types/platform';
import { KnowledgeMarkdown } from './KnowledgeMarkdown';

function formatBytes(bytes?: number | null): string {
  if (bytes == null) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

type Props = {
  open: boolean;
  file: KnowledgeFile | null;
  pendingPath?: string | null;
  loading: boolean;
  editing: boolean;
  draft: string;
  actionLoading: boolean;
  onClose: () => void;
  onDraftChange: (value: string) => void;
  onStartEdit: () => void;
  onCancelEdit: () => void;
  onSave: () => void;
  onDownload: () => void;
};

export function KnowledgeFileDrawer({
  open,
  file,
  pendingPath,
  loading,
  editing,
  draft,
  actionLoading,
  onClose,
  onDraftChange,
  onStartEdit,
  onCancelEdit,
  onSave,
  onDownload,
}: Props) {
  const title =
    file?.path.split('/').pop() || pendingPath?.split('/').pop() || 'Documento';

  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={onClose}
      PaperProps={{
        sx: {
          width: { xs: '100vw', sm: '85vw', md: '70vw', lg: 1200 },
          maxWidth: '96vw',
          display: 'flex',
          flexDirection: 'column',
        },
      }}
    >
      <Box
        sx={{
          px: 3,
          py: 2,
          borderBottom: `1px solid ${cwpTokens.gray}`,
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 1,
          flexShrink: 0,
        }}
      >
        <Box sx={{ minWidth: 0, flex: 1, pr: 1 }}>
          <Typography
            sx={{
              fontSize: typeScale.title,
              fontWeight: 700,
              color: colors.ink.main,
              wordBreak: 'break-word',
            }}
          >
            {title}
          </Typography>
          {file && (
            <Box sx={{ display: 'flex', gap: 0.75, mt: 1, flexWrap: 'wrap' }}>
              <Chip size="small" label={file.path} sx={{ maxWidth: '100%' }} />
              <Chip size="small" label={formatBytes(file.size_bytes)} />
              {!file.is_text && <CorporateTableChip label="Binario" intent="warning" />}
            </Box>
          )}
        </Box>
        <Tooltip title="Cerrar">
          <IconButton onClick={onClose} size="small" aria-label="Cerrar">
            <CloseIcon />
          </IconButton>
        </Tooltip>
      </Box>

      {file && (
        <Box
          sx={{
            px: 3,
            py: 1.5,
            display: 'flex',
            gap: 1,
            flexWrap: 'wrap',
            borderBottom: `1px solid ${colors.border.subtle}`,
            flexShrink: 0,
          }}
        >
          {file.is_text && file.can_write && !editing && (
            <CorporateButton size="small" variant="outlined" startIcon={<EditIcon />} onClick={onStartEdit}>
              Editar
            </CorporateButton>
          )}
          {editing && (
            <>
              <CorporateButton
                size="small"
                colorVariant="primary"
                loading={actionLoading}
                onClick={onSave}
              >
                Guardar
              </CorporateButton>
              <CorporateButton
                size="small"
                colorVariant="cancel"
                disabled={actionLoading}
                onClick={onCancelEdit}
              >
                Cancelar
              </CorporateButton>
            </>
          )}
          <CorporateButton
            size="small"
            variant="outlined"
            startIcon={<DownloadIcon />}
            onClick={onDownload}
          >
            Descargar
          </CorporateButton>
        </Box>
      )}

      <Box sx={{ px: 3, py: 2.5, overflow: 'auto', flex: 1, display: 'flex', flexDirection: 'column' }}>
        {loading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 8 }}>
            <CircularProgress size={28} />
          </Box>
        ) : !file ? null : file.is_text ? (
          editing ? (
            <CorporateTextField
              value={draft}
              onChange={(e) => onDraftChange(e.target.value)}
              fullWidth
              multiline
              minRows={20}
              sx={{
                flex: 1,
                minHeight: 0,
                display: 'flex',
                flexDirection: 'column',
                '& .MuiInputBase-root': {
                  flex: 1,
                  minHeight: 0,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'stretch',
                },
                '& .MuiInputBase-inputMultiline': {
                  flex: '1 1 auto',
                  height: 'auto !important',
                  minHeight: 0,
                  overflow: 'auto',
                  fontFamily: 'monospace',
                  fontSize: typeScale.body,
                  lineHeight: 1.5,
                },
              }}
            />
          ) : (
            <KnowledgeMarkdown source={file.content || ''} />
          )
        ) : (
          <Alert severity="info">
            Fichero binario (plantilla u otro formato). Descárgalo para consultarlo; los
            agentes lo referencian por su ruta.
          </Alert>
        )}
      </Box>
    </Drawer>
  );
}
