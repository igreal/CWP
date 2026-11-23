/**
 * Mis documentos (CWP 7.0 · Mi trabajo → Mis documentos).
 * Gestor documental de la empresa: «general» lo ven todos los departamentos;
 * «departamento», solo el propio. Personas y agentes dejan y recogen ficheros.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Box, Breadcrumbs, Button, Chip, CircularProgress, IconButton, Link, Table,
  TableBody, TableCell, TableHead, TableRow, ToggleButton, ToggleButtonGroup,
  Tooltip, Typography,
} from '@mui/material';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import DownloadIcon from '@mui/icons-material/Download';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import PersonIcon from '@mui/icons-material/Person';
import FolderIcon from '@mui/icons-material/Folder';
import CreateNewFolderIcon from '@mui/icons-material/CreateNewFolder';
import InsertDriveFileIcon from '@mui/icons-material/InsertDriveFile';
import ImageIcon from '@mui/icons-material/Image';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import MovieIcon from '@mui/icons-material/Movie';
import AudiotrackIcon from '@mui/icons-material/Audiotrack';
import TableChartIcon from '@mui/icons-material/TableChart';
import ArticleIcon from '@mui/icons-material/Article';
import SlideshowIcon from '@mui/icons-material/Slideshow';
import CodeIcon from '@mui/icons-material/Code';
import VisibilityIcon from '@mui/icons-material/Visibility';
import NavigateNextIcon from '@mui/icons-material/NavigateNext';
import { PageShell } from '../components/ui/PageShell';
import { CorporateTitle } from '../components/ui/CorporateTitle';
import { documentsApi, CwpDocument, CwpAdjunto } from '../services/documentsApi';
import { bibliotecaApi, BibliotecaEntry } from '../services/bibliotecaApi';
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

const FILE_ICONS: Record<string, React.ReactElement> = {
  jpg: <ImageIcon fontSize="small" />, jpeg: <ImageIcon fontSize="small" />,
  png: <ImageIcon fontSize="small" />, webp: <ImageIcon fontSize="small" />,
  gif: <ImageIcon fontSize="small" />, svg: <ImageIcon fontSize="small" />,
  pdf: <PictureAsPdfIcon fontSize="small" />,
  mp4: <MovieIcon fontSize="small" />, mov: <MovieIcon fontSize="small" />,
  webm: <MovieIcon fontSize="small" />,
  mp3: <AudiotrackIcon fontSize="small" />, wav: <AudiotrackIcon fontSize="small" />,
  xlsx: <TableChartIcon fontSize="small" />, xls: <TableChartIcon fontSize="small" />,
  csv: <TableChartIcon fontSize="small" />,
  docx: <ArticleIcon fontSize="small" />, doc: <ArticleIcon fontSize="small" />,
  md: <ArticleIcon fontSize="small" />, txt: <ArticleIcon fontSize="small" />,
  pptx: <SlideshowIcon fontSize="small" />, ppt: <SlideshowIcon fontSize="small" />,
  html: <CodeIcon fontSize="small" />, json: <CodeIcon fontSize="small" />,
  js: <CodeIcon fontSize="small" />, ts: <CodeIcon fontSize="small" />,
  py: <CodeIcon fontSize="small" />,
};
const PREVIEWABLE = new Set(['jpg', 'jpeg', 'png', 'webp', 'gif', 'svg', 'pdf', 'mp4', 'webm', 'mp3', 'wav', 'txt', 'md', 'html']);

function fileIcon(e: BibliotecaEntry) {
  if (e.tipo === 'carpeta') return <FolderIcon fontSize="small" sx={{ color: colors.accent.main }} />;
  return FILE_ICONS[e.ext] ?? <InsertDriveFileIcon fontSize="small" />;
}

/** Explorador del árbol de la empresa: lo que agentes y personas generan en el volumen compartido. */
function Explorador() {
  const [ruta, setRuta] = useState('');
  const [data, setData] = useState<{ migas: { nombre: string; ruta: string }[]; entradas: BibliotecaEntry[] } | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const load = useCallback((r: string) => {
    setError('');
    bibliotecaApi.list(r)
      .then((res) => { setData(res); setRuta(res.ruta); })
      .catch((e) => setError(errorMessage(e)));
  }, []);
  useEffect(() => { load(''); }, [load]);

  const upload = async (f: File) => {
    setBusy(true);
    try { await bibliotecaApi.upload(ruta, f); load(ruta); }
    catch (e) { setError(errorMessage(e, 'No se pudo subir.')); }
    finally { setBusy(false); }
  };

  const mkdir = async () => {
    const nombre = window.prompt('Nombre de la carpeta');
    if (!nombre?.trim()) return;
    try { await bibliotecaApi.mkdir(ruta, nombre.trim()); load(ruta); }
    catch (e) { setError(errorMessage(e, 'No se pudo crear la carpeta.')); }
  };

  const del = async (e: BibliotecaEntry) => {
    if (!window.confirm(`¿Eliminar «${e.nombre}»${e.tipo === 'carpeta' ? ' y todo su contenido' : ''}?`)) return;
    try { await bibliotecaApi.remove(e.ruta); load(ruta); }
    catch (err) { setError(errorMessage(err, 'No se pudo eliminar.')); }
  };

  return (
    <Panel title={
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, flex: 1, minWidth: 0 }}>
        <span>Archivos de la empresa</span>
        <Box sx={{ ml: 'auto', display: 'flex', gap: 0.5 }}>
          <Tooltip title="Nueva carpeta">
            <IconButton size="small" onClick={mkdir}><CreateNewFolderIcon fontSize="small" /></IconButton>
          </Tooltip>
          <Tooltip title="Subir a esta carpeta">
            <IconButton size="small" onClick={() => inputRef.current?.click()} disabled={busy}>
              <UploadFileIcon fontSize="small" />
            </IconButton>
          </Tooltip>
          <input ref={inputRef} type="file" hidden onChange={(e) => {
            const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = '';
          }} />
        </Box>
      </Box>
    }>
      <Breadcrumbs separator={<NavigateNextIcon fontSize="small" />} sx={{ mb: 1 }}>
        {(data?.migas ?? [{ nombre: 'Empresa', ruta: '' }]).map((m, i, arr) => (
          <Link key={m.ruta || 'root'} component="button" variant="body2" underline={i === arr.length - 1 ? 'none' : 'hover'}
            color={i === arr.length - 1 ? 'text.primary' : 'inherit'}
            onClick={() => load(m.ruta)} sx={{ fontWeight: i === arr.length - 1 ? 600 : 400 }}>
            {m.nombre}
          </Link>
        ))}
      </Breadcrumbs>
      {error && <Typography color="error" variant="body2" sx={{ mb: 1 }}>{error}</Typography>}
      {!data ? <CircularProgress size={20} /> : !data.entradas.length ? (
        <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>Carpeta vacía.</Typography>
      ) : (
        <Table size="small">
          <TableBody>
            {data.entradas.map((e) => (
              <TableRow key={e.ruta} hover
                onClick={() => e.tipo === 'carpeta' && load(e.ruta)}
                sx={{ cursor: e.tipo === 'carpeta' ? 'pointer' : 'default' }}>
                <TableCell sx={{ width: 32, pr: 0 }}>{fileIcon(e)}</TableCell>
                <TableCell sx={{ maxWidth: 420, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {e.nombre}
                </TableCell>
                <TableCell sx={{ width: 90 }}>{e.tipo === 'fichero' ? fmtSize(e.size_bytes) : ''}</TableCell>
                <TableCell sx={{ width: 150 }}>
                  {new Date(e.mtime).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' })}
                </TableCell>
                <TableCell align="right" sx={{ width: 110, whiteSpace: 'nowrap' }}
                  onClick={(ev) => ev.stopPropagation()}>
                  {e.tipo === 'fichero' && PREVIEWABLE.has(e.ext) && (
                    <IconButton size="small" component="a" target="_blank" rel="noreferrer"
                      href={bibliotecaApi.downloadUrl(e.ruta, true)} title="Ver">
                      <VisibilityIcon fontSize="small" />
                    </IconButton>
                  )}
                  {e.tipo === 'fichero' && (
                    <IconButton size="small" component="a" href={bibliotecaApi.downloadUrl(e.ruta)}
                      download={e.nombre} title="Descargar">
                      <DownloadIcon fontSize="small" />
                    </IconButton>
                  )}
                  <IconButton size="small" color="error" onClick={() => del(e)} title="Eliminar">
                    <DeleteOutlineIcon fontSize="small" />
                  </IconButton>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Panel>
  );
}

/** Ficheros que personas y agentes se han intercambiado en las conversaciones. */
function AdjuntosPanel() {
  const [adjuntos, setAdjuntos] = useState<CwpAdjunto[] | null>(null);
  const [soloAgentes, setSoloAgentes] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    documentsApi.adjuntos(soloAgentes ? 'agente' : undefined)
      .then((r) => setAdjuntos(r.adjuntos))
      .catch((e) => setError(errorMessage(e)));
  }, [soloAgentes]);

  return (
    <Panel title={
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, flex: 1 }}>
        <span>Conversaciones · {adjuntos?.length ?? '…'}</span>
        <ToggleButtonGroup size="small" exclusive value={soloAgentes}
          onChange={(_, v: boolean | null) => v !== null && setSoloAgentes(v)}
          sx={{ ml: 'auto', '& .MuiToggleButton-root': { py: 0, px: 1 } }}>
          <ToggleButton value={true}>De agentes</ToggleButton>
          <ToggleButton value={false}>Todos</ToggleButton>
        </ToggleButtonGroup>
      </Box>
    }>
      {error && <Typography color="error" variant="body2">{error}</Typography>}
      {!adjuntos ? <CircularProgress size={20} /> : !adjuntos.length ? (
        <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>Sin ficheros en conversaciones.</Typography>
      ) : (
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Fichero</TableCell>
              <TableCell>Agente</TableCell>
              <TableCell>Conversación</TableCell>
              <TableCell>Tamaño</TableCell>
              <TableCell>Fecha</TableCell>
              <TableCell align="right" />
            </TableRow>
          </TableHead>
          <TableBody>
            {adjuntos.map((a) => (
              <TableRow key={a.id} hover>
                <TableCell sx={{ maxWidth: 320, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {a.filename}
                </TableCell>
                <TableCell>
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                    {a.origen === 'agente' ? <SmartToyIcon fontSize="small" /> : <PersonIcon fontSize="small" />}
                    {a.agente}
                  </Box>
                </TableCell>
                <TableCell sx={{ maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                  title={a.sesion}>
                  {a.sesion}
                </TableCell>
                <TableCell>{fmtSize(a.size_bytes)}</TableCell>
                <TableCell>{new Date(a.created_at).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' })}</TableCell>
                <TableCell align="right">
                  <IconButton size="small" component="a" href={a.download_url} download={a.filename} title="Descargar">
                    <DownloadIcon fontSize="small" />
                  </IconButton>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Panel>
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
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, flex: 1, minHeight: 0, overflow: 'auto' }}>
        <Explorador />
        <AdjuntosPanel />
        {!docs ? <CircularProgress /> : (
          <>
            <Panel title={`Mi departamento · ${depto.length}`}>
              <DocsTable docs={depto} onDelete={del} />
            </Panel>
            <Panel title={`General · compartido con todos los departamentos · ${generales.length}`}>
              <DocsTable docs={generales} onDelete={del} />
            </Panel>
          </>
        )}
      </Box>
    </PageShell>
  );
}
