/**
 * Panel «Mis documentos» al pie del inbox: últimos ficheros + subida rápida.
 * Versión completa en Mi trabajo → Mis documentos.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Box, Chip, IconButton, Tooltip, Typography } from '@mui/material';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import DownloadIcon from '@mui/icons-material/Download';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import PersonIcon from '@mui/icons-material/Person';
import { Link as RouterLink } from 'react-router-dom';
import { documentsApi, CwpDocument } from '../services/documentsApi';
import { colors } from '../theme/designTokens';
import { monoLabelSx } from './org/orgUi';
import { fmtSize } from '../pages/MisDocumentosPage';
import { errorMessage } from '../utils/errorMessage';

const POLL_MS = 30000;

export function DocumentosPanel() {
  const [docs, setDocs] = useState<CwpDocument[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    documentsApi.list().then((r) => setDocs(r.documentos.slice(0, 8))).catch(() => {});
  }, []);
  useEffect(() => {
    load();
    const id = window.setInterval(load, POLL_MS);
    return () => window.clearInterval(id);
  }, [load]);

  const upload = async (f: File) => {
    setBusy(true);
    try { await documentsApi.upload(f, 'departamento'); load(); }
    catch (e) { setError(errorMessage(e, 'No se pudo subir.')); }
    finally { setBusy(false); }
  };

  return (
    <Box sx={{
      flexShrink: 0, borderTop: `1px solid ${colors.border.subtle}`,
      px: 2, py: 1, display: 'flex', alignItems: 'center', gap: 1.5, overflow: 'hidden',
    }}>
      <Typography component={RouterLink} to="/app/documentos" sx={{
        ...monoLabelSx, color: 'text.secondary', textDecoration: 'none', flexShrink: 0,
        '&:hover': { color: colors.primary.main },
      }}>
        Mis documentos
      </Typography>
      <Tooltip title="Subir a mi departamento">
        <span>
          <IconButton size="small" onClick={() => inputRef.current?.click()} disabled={busy}>
            <UploadFileIcon fontSize="small" />
          </IconButton>
        </span>
      </Tooltip>
      <input ref={inputRef} type="file" hidden onChange={(e) => {
        const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = '';
      }} />
      <Box sx={{ display: 'flex', gap: 0.75, overflow: 'auto', flex: 1 }}>
        {docs.map((d) => (
          <Chip
            key={d.id}
            size="small"
            component="a"
            href={documentsApi.downloadUrl(d.id)}
            clickable
            variant="outlined"
            icon={d.origen === 'agente' ? <SmartToyIcon /> : <PersonIcon />}
            label={`${d.filename} · ${fmtSize(d.size_bytes)}${d.ambito === 'general' ? ' · gral' : ''}`}
            sx={{ flexShrink: 0, textDecoration: 'none', maxWidth: 260 }}
          />
        ))}
        {!docs.length && !error && (
          <Typography variant="body2" color="text.disabled">Sin documentos todavía</Typography>
        )}
      </Box>
      {error && <Typography variant="caption" color="error">{error}</Typography>}
      <DownloadIcon sx={{ fontSize: 14, color: 'text.disabled', flexShrink: 0 }} />
    </Box>
  );
}
