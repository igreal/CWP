/**
 * Mis documentos (CWP 7.0 · Mi trabajo → Mis documentos).
 * Gestor documental de la empresa: «general» lo ven todos los departamentos;
 * «departamento», solo el propio. Personas y agentes dejan y recogen ficheros.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Box, Button, Chip, CircularProgress, IconButton, Table, TableBody, TableCell,
  TableHead, TableRow, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import DownloadIcon from '@mui/icons-material/Download';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import PersonIcon from '@mui/icons-material/Person';
import { PageShell } from '../components/ui/PageShell';
import { CorporateTitle } from '../components/ui/CorporateTitle';
import { documentsApi, CwpDocument } from '../services/documentsApi';
import { colors } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';

const Panel = ({ title, children }: { title: React.ReactNode; children: React.ReactNode }) => (
  <Box sx={{ border: `1px solid ${colors.border.subtle}`, borderRadius: '12px', bgcolor: 'background.paper', overflow: 'hidden' }}>
    <Box sx={{ px: 2, py: 1.25, borderBottom: `1px solid ${colors.border.subtle}`, display: 'flex', alignItems: 'center' }}>
      <CorporateTitle level="h3" variant="editorialSubtle" sx={{ pb: 0 }}>{title}</CorporateTitle>
    </Box>
    <Box sx={{ p: 1.5 }}>{children}</Box>
  </Box>
);

export function fmtSize(b: number): string {
  if (b >= 1048576) return `${(b / 1048576).toFixed(1)} MB`;
  if (b >= 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${b} B`;
}

export function DocsTable({ docs, onDelete }: { docs: CwpDocument[]; onDelete?: (d: CwpDocument) => void }) {
  if (!docs.length) {
    return <Typography variant="body2" color="text.secondary" sx={{ py: 2 }}>Sin documentos todavía.</Typography>;
  }
  return (
    <Table size="small">
      <TableHead>
        <TableRow>
          <TableCell>Documento</TableCell>
          <TableCell>Ámbito</TableCell>
          <TableCell>Subido por</TableCell>
          <TableCell>Tamaño</TableCell>
          <TableCell>Fecha</TableCell>
          <TableCell align="right" />
        </TableRow>
      </TableHead>
      <TableBody>
        {docs.map((d) => (
          <TableRow key={d.id} hover>
            <TableCell sx={{ maxWidth: 340, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {d.filename}
            </TableCell>
            <TableCell>
              <Chip size="small" variant="outlined"
                label={d.ambito === 'general' ? 'General · todos los deptos.' : 'Mi departamento'} />
            </TableCell>
            <TableCell>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                {d.origen === 'agente' ? <SmartToyIcon fontSize="small" /> : <PersonIcon fontSize="small" />}
                {d.autor}
              </Box>
            </TableCell>
            <TableCell>{fmtSize(d.size_bytes)}</TableCell>
            <TableCell>{new Date(d.created_at).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' })}</TableCell>
            <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
              <IconButton size="small" component="a" href={documentsApi.downloadUrl(d.id)} download={d.filename}
                title="Descargar"><DownloadIcon fontSize="small" /></IconButton>
              {onDelete && (
                <IconButton size="small" color="error" onClick={() => onDelete(d)} title="Eliminar">
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function MisDocumentosPage() {
  const [docs, setDocs] = useState<CwpDocument[] | null>(null);
  const [ambito, setAmbito] = useState<'general' | 'departamento'>('departamento');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    documentsApi.list().then((r) => setDocs(r.documentos)).catch((e) => setError(errorMessage(e)));
  }, []);
  useEffect(() => { load(); }, [load]);

  const upload = async (f: File) => {
    setBusy(true);
    try { await documentsApi.upload(f, ambito); load(); }
    catch (e) { setError(errorMessage(e, 'No se pudo subir.')); }
    finally { setBusy(false); }
  };

  const del = async (d: CwpDocument) => {
    if (!window.confirm(`¿Eliminar «${d.filename}»?`)) return;
    try { await documentsApi.remove(d.id); load(); }
    catch (e) { setError(errorMessage(e, 'No se pudo eliminar.')); }
  };

  const generales = (docs ?? []).filter((d) => d.ambito === 'general');
  const depto = (docs ?? []).filter((d) => d.ambito === 'departamento');

  return (
    <PageShell fullHeight>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 1.5, flexShrink: 0, flexWrap: 'wrap' }}>
        <CorporateTitle level="h2" variant="editorialSubtle"
          sx={{ pb: 0.5, borderBottom: `2px solid ${colors.primary.main}` }}>
          Mis documentos
        </CorporateTitle>
        <Box sx={{ ml: 'auto', display: 'flex', gap: 1, alignItems: 'center' }}>
          <ToggleButtonGroup size="small" exclusive value={ambito}
            onChange={(_, v: 'general' | 'departamento' | null) => v && setAmbito(v)}
            sx={{ '& .MuiToggleButton-root': { py: 0.25, px: 1 } }}>
            <ToggleButton value="departamento">Mi departamento</ToggleButton>
            <ToggleButton value="general">General</ToggleButton>
          </ToggleButtonGroup>
          <Button variant="contained" size="small" startIcon={<UploadFileIcon />}
            onClick={() => inputRef.current?.click()} disabled={busy}>
            Subir
          </Button>
          <input ref={inputRef} type="file" hidden onChange={(e) => {
            const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = '';
          }} />
        </Box>
      </Box>
      {error && <Typography color="error" sx={{ mb: 1 }}>{error}</Typography>}
      {busy && <CircularProgress size={18} />}
      {!docs ? <CircularProgress /> : (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, flex: 1, minHeight: 0, overflow: 'auto' }}>
          <Panel title={`Mi departamento · ${depto.length}`}>
            <DocsTable docs={depto} onDelete={del} />
          </Panel>
          <Panel title={`General · compartido con todos los departamentos · ${generales.length}`}>
            <DocsTable docs={generales} onDelete={del} />
          </Panel>
        </Box>
      )}
    </PageShell>
  );
}
