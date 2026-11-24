import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Alert,
  Box,
  Breadcrumbs,
  FormControlLabel,
  Switch,
  IconButton,
  Link,
  TableCell,
  TableRow,
  Tooltip,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import CreateNewFolderIcon from '@mui/icons-material/CreateNewFolder';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined';
import DownloadIcon from '@mui/icons-material/Download';
import EditIcon from '@mui/icons-material/Edit';
import FolderIcon from '@mui/icons-material/Folder';
import InsertDriveFileOutlinedIcon from '@mui/icons-material/InsertDriveFileOutlined';
import MenuBookIcon from '@mui/icons-material/MenuBook';
import CloudUploadOutlinedIcon from '@mui/icons-material/CloudUploadOutlined';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import { apiService } from '../services/api';
import {
  KnowledgeArea,
  KnowledgeAreaPayload,
  KnowledgeEntry,
  KnowledgeFile,
  KnowledgeTree,
} from '../types/platform';
import {
  PageHeader,
  PageShell,
  PageContentSection,
  PageToolbar,
  CorporateTable,
  CorporateTableChip,
  CorporateToolbarSearchField,
  ClearFiltersButton,
  RefreshButton,
  SkeletonLoader,
  EmptyState,
  CorporateTableEmptyCell,
  CorporateButton,
  CorporateTextField,
} from '../components/ui';
import { CorporateConfirmDialog, CorporateDialog, DialogSection } from '../components/ui/dialog';
import { dialogFormStackSx } from '../components/ui/dialog/dialogStyles';
import { pageContentFlexAreaSx } from '../theme/surfaceStyles';
import { callout, colors, shape, typeScale, typography } from '../theme/designTokens';
import { useAuth } from '../contexts/AuthContext';
import { useWorkspace } from '../contexts/WorkspaceContext';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage, slugifyCatalog } from '../utils/pagePermissions';
import type { CorporateTableColumn } from '../components/ui/CorporateTableHeader';
import { KnowledgeFileDrawer } from '../components/knowledge/KnowledgeFileDrawer';
import {
  collectDroppedFiles,
  dataTransferHasFiles,
  isJunkFileName,
  type DroppedFile,
} from '../components/knowledge/collectDroppedFiles';

const ACCESS_LABELS: Record<string, string> = {
  read: 'Lectura',
  write: 'Escritura',
};

function formatBytes(bytes?: number | null): string {
  if (bytes == null) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? '—' : d.toLocaleString('es-ES');
}

function apiErrorDetail(e: unknown, fallback: string): string {
  return errorMessage(e, fallback);
}

type AreaDialogState = { mode: 'create' } | { mode: 'edit'; area: KnowledgeArea } | null;

export function ConocimientoPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('conocimiento', user, access);
  const [searchParams, setSearchParams] = useSearchParams();

  const [areas, setAreas] = useState<KnowledgeArea[]>([]);
  const [path, setPath] = useState(searchParams.get('path') || '');
  const [tree, setTree] = useState<KnowledgeTree | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [uploadStatus, setUploadStatus] = useState('');
  const [dragOver, setDragOver] = useState(false);
  const [search, setSearch] = useState('');

  const [file, setFile] = useState<KnowledgeFile | null>(null);
  const [openingPath, setOpeningPath] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');
  const [actionLoading, setActionLoading] = useState(false);

  const [areaDialog, setAreaDialog] = useState<AreaDialogState>(null);
  const [deleteArea, setDeleteArea] = useState<KnowledgeArea | null>(null);
  const [deleteEntry, setDeleteEntry] = useState<KnowledgeEntry | null>(null);
  const [newFileOpen, setNewFileOpen] = useState(false);

  const uploadInputRef = useRef<HTMLInputElement>(null);
  const dragDepthRef = useRef(0);

  const isRoot = path === '';
  const canWriteHere = Boolean(tree?.can_write);

  const loadAreas = useCallback(async () => {
    const list = await apiService.listKnowledgeAreas();
    setAreas(list);
    return list;
  }, []);

  const loadTree = useCallback(async (target: string) => {
    if (target === '') {
      setTree(null);
      return;
    }
    setTree(await apiService.getKnowledgeTree(target));
  }, []);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      await Promise.all([loadAreas(), loadTree(path)]);
    } catch (e) {
      setError(apiErrorDetail(e, 'No se pudo cargar la base de conocimiento.'));
    } finally {
      setLoading(false);
    }
  }, [loadAreas, loadTree, path]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const navigateTo = useCallback(
    (target: string) => {
      setPath(target);
      setSearch('');
      if (target) searchParams.set('path', target);
      else searchParams.delete('path');
      setSearchParams(searchParams, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const openFile = useCallback(async (filePath: string) => {
    setOpeningPath(filePath);
    setEditing(false);
    setFile((current) => (current?.path === filePath ? current : null));
    try {
      setError('');
      const detail = await apiService.readKnowledgeFile(filePath);
      setFile(detail);
      setDraft(detail.content || '');
    } catch (e) {
      setFile(null);
      setError(apiErrorDetail(e, 'No se pudo abrir el documento.'));
    } finally {
      setOpeningPath(null);
    }
  }, []);

  const closeFile = () => {
    setFile(null);
    setOpeningPath(null);
    setEditing(false);
  };

  // --- Acciones sobre ficheros ---

  const handleSaveFile = async () => {
    if (!file) return;
    setActionLoading(true);
    try {
      const updated = await apiService.writeKnowledgeFile(file.path, draft);
      setFile(updated);
      setEditing(false);
      await loadTree(path);
    } catch (e) {
      setError(apiErrorDetail(e, 'No se pudo guardar el documento.'));
    } finally {
      setActionLoading(false);
    }
  };

  const handleDownload = async (target: KnowledgeFile | KnowledgeEntry) => {
    try {
      const blob = await apiService.downloadKnowledgeFile(target.path);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = target.path.split('/').pop() || 'documento';
      link.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(apiErrorDetail(e, 'No se pudo descargar el fichero.'));
    }
  };

  const handleUploadMany = async (items: DroppedFile[]) => {
    if (!path || !items.length) return;
    setActionLoading(true);
    setError('');
    setSuccess('');
    const failed: string[] = [];
    let ok = 0;
    try {
      for (let i = 0; i < items.length; i += 1) {
        const { file, relativeDir } = items[i];
        setUploadStatus(`Subiendo ${i + 1} de ${items.length}: ${relativeDir}${file.name}`);
        try {
          await apiService.uploadKnowledgeFile(`${path}${relativeDir}`, file);
          ok += 1;
        } catch (e) {
          failed.push(`${relativeDir}${file.name} (${apiErrorDetail(e, 'error')})`);
        }
      }
      await loadTree(path);
      if (failed.length) {
        setError(
          ok
            ? `Se subieron ${ok} ficheros. Fallaron: ${failed.join(' · ')}`
            : `No se pudo subir: ${failed.join(' · ')}`,
        );
      } else {
        setSuccess(ok === 1 ? `Se subió ${items[0].file.name}.` : `Se subieron ${ok} ficheros.`);
      }
    } finally {
      setActionLoading(false);
      setUploadStatus('');
      if (uploadInputRef.current) uploadInputRef.current.value = '';
    }
  };

  const resetDragState = () => {
    dragDepthRef.current = 0;
    setDragOver(false);
  };

  const handleDragEnter = (e: DragEvent) => {
    if (!canWriteHere || actionLoading || !dataTransferHasFiles(e.dataTransfer)) return;
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current += 1;
    setDragOver(true);
  };

  const handleDragOver = (e: DragEvent) => {
    if (!canWriteHere || actionLoading || !dataTransferHasFiles(e.dataTransfer)) return;
    e.preventDefault();
    e.stopPropagation();
    e.dataTransfer.dropEffect = 'copy';
  };

  const handleDragLeave = (e: DragEvent) => {
    if (!dataTransferHasFiles(e.dataTransfer)) return;
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current -= 1;
    if (dragDepthRef.current <= 0) resetDragState();
  };

  const handleDrop = async (e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    resetDragState();
    if (!canWriteHere || actionLoading || !path) return;
    const dropped = await collectDroppedFiles(e.dataTransfer);
    if (!dropped.length) {
      setError('No se encontraron ficheros en lo que has arrastrado.');
      return;
    }
    await handleUploadMany(dropped);
  };

  const handleDeleteEntry = async () => {
    if (!deleteEntry) return;
    setActionLoading(true);
    try {
      await apiService.deleteKnowledgeFile(deleteEntry.path);
      setDeleteEntry(null);
      if (file?.path === deleteEntry.path) closeFile();
      await loadTree(path);
    } catch (e) {
      setError(apiErrorDetail(e, 'No se pudo eliminar el documento.'));
    } finally {
      setActionLoading(false);
    }
  };

  // --- Acciones sobre áreas ---

  const handleSaveArea = async (payload: KnowledgeAreaPayload) => {
    if (areaDialog?.mode === 'edit') {
      await apiService.updateKnowledgeArea(areaDialog.area.slug, {
        name: payload.name,
        description: payload.description,
      });
    } else {
      await apiService.createKnowledgeArea(payload);
    }
    await loadAreas();
  };

  const handleDeleteArea = async () => {
    if (!deleteArea) return;
    setActionLoading(true);
    try {
      await apiService.deleteKnowledgeArea(deleteArea.slug);
      setDeleteArea(null);
      await loadAreas();
    } catch (e) {
      setError(apiErrorDetail(e, 'No se pudo eliminar el área.'));
    } finally {
      setActionLoading(false);
    }
  };

  // --- Derivados de vista ---

  const filteredAreas = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return areas;
    return areas.filter(
      (a) => a.name.toLowerCase().includes(q) || (a.description || '').toLowerCase().includes(q),
    );
  }, [areas, search]);

  const filteredEntries = useMemo(() => {
    const entries = tree?.entries ?? [];
    const q = search.trim().toLowerCase();
    const list = q ? entries.filter((e) => e.name.toLowerCase().includes(q)) : entries;
    return [...list].sort((a, b) =>
      a.is_folder === b.is_folder ? a.name.localeCompare(b.name) : a.is_folder ? -1 : 1,
    );
  }, [tree, search]);

  const breadcrumbSegments = useMemo(() => {
    if (!path) return [];
    const parts = path.replace(/\/$/, '').split('/');
    return parts.map((name, i) => ({
      name,
      target: `${parts.slice(0, i + 1).join('/')}/`,
    }));
  }, [path]);

  const areaColumns: CorporateTableColumn[] = [
    { id: 'name', label: 'Área' },
    { id: 'access', label: 'Mi acceso', align: 'center' },
    ...(canEdit ? [{ id: 'actions', label: '', align: 'right' as const }] : []),
  ];

  const entryColumns: CorporateTableColumn[] = [
    { id: 'name', label: 'Nombre' },
    { id: 'size', label: 'Tamaño', align: 'center' },
    { id: 'updated', label: 'Actualizado', align: 'center' },
    ...(canWriteHere ? [{ id: 'actions', label: '', align: 'right' as const }] : []),
  ];

  return (
    <PageShell fullHeight>
      <PageHeader
        title="Conocimiento"
        subtitle="Conocimiento general de la empresa (todos los departamentos) y conocimiento propio de este departamento: áreas con .md navegables que los agentes consultan bajo demanda."
        toolbar={
          <PageToolbar>
            <CorporateToolbarSearchField
              value={search}
              onChange={setSearch}
              placeholder={isRoot ? 'Buscar áreas…' : 'Buscar en esta carpeta…'}
            />
            <ClearFiltersButton visible={Boolean(search.trim())} onClick={() => setSearch('')} />
            <RefreshButton onClick={loadData} disabled={loading} />
            {isRoot && canEdit && (
              <CorporateButton
                colorVariant="primary"
                startIcon={<CreateNewFolderIcon />}
                onClick={() => setAreaDialog({ mode: 'create' })}
              >
                Nueva área
              </CorporateButton>
            )}
            {!isRoot && canWriteHere && (
              <>
                <CorporateButton
                  variant="outlined"
                  startIcon={<UploadFileIcon />}
                  loading={actionLoading}
                  onClick={() => uploadInputRef.current?.click()}
                >
                  Subir ficheros
                </CorporateButton>
                <CorporateButton
                  colorVariant="primary"
                  startIcon={<AddIcon />}
                  onClick={() => setNewFileOpen(true)}
                >
                  Nuevo .md
                </CorporateButton>
              </>
            )}
          </PageToolbar>
        }
      />
      <input
        ref={uploadInputRef}
        type="file"
        hidden
        multiple
        onChange={(e) => {
          const selected = Array.from(e.target.files ?? [])
            .filter((f) => !isJunkFileName(f.name))
            .map((file) => ({ file, relativeDir: '' }));
          void handleUploadMany(selected);
        }}
      />

      {error && (
        <Alert severity="error" sx={{ mb: 2, flexShrink: 0 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}
      {success && (
        <Alert severity="success" sx={{ mb: 2, flexShrink: 0 }} onClose={() => setSuccess('')}>
          {success}
        </Alert>
      )}
      {uploadStatus && (
        <Alert severity="info" sx={{ mb: 2, flexShrink: 0 }}>
          {uploadStatus}
        </Alert>
      )}

      {!isRoot && (
        <Breadcrumbs sx={{ mb: 1.5, flexShrink: 0, fontSize: typeScale.body }}>
          <Link
            component="button"
            underline="hover"
            sx={{ fontSize: typeScale.body }}
            onClick={() => navigateTo('')}
          >
            Áreas
          </Link>
          {breadcrumbSegments.map((seg, i) =>
            i === breadcrumbSegments.length - 1 ? (
              <Typography key={seg.target} sx={{ fontSize: typeScale.body, fontWeight: 600 }}>
                {seg.name}
              </Typography>
            ) : (
              <Link
                key={seg.target}
                component="button"
                underline="hover"
                sx={{ fontSize: typeScale.body }}
                onClick={() => navigateTo(seg.target)}
              >
                {seg.name}
              </Link>
            ),
          )}
        </Breadcrumbs>
      )}

      <Box sx={pageContentFlexAreaSx}>
        {loading ? (
          <SkeletonLoader variant="table" count={6} columns={3} />
        ) : isRoot ? (
          <PageContentSection flex>
            <CorporateTable fillHeight columns={areaColumns}>
              {filteredAreas.length === 0 ? (
                <TableRow>
                  <CorporateTableEmptyCell colSpan={areaColumns.length}>
                    <EmptyState
                      icon={<MenuBookIcon sx={{ fontSize: 40 }} />}
                      title="Sin áreas de conocimiento"
                      description={
                        canEdit
                          ? 'Crea la primera área para empezar a organizar el conocimiento.'
                          : 'Tu rol no tiene acceso a ninguna área de conocimiento.'
                      }
                      actionLabel={canEdit && !search.trim() ? 'Nueva área' : undefined}
                      onAction={
                        canEdit && !search.trim() ? () => setAreaDialog({ mode: 'create' }) : undefined
                      }
                    />
                  </CorporateTableEmptyCell>
                </TableRow>
              ) : (
                filteredAreas.map((a) => (
                  <TableRow
                    key={a.slug}
                    hover
                    sx={{ cursor: 'pointer' }}
                    onClick={() => navigateTo(a.path_prefix)}
                  >
                    <TableCell>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
                        <FolderIcon sx={{ color: colors.accentSecondary.main, fontSize: 22 }} />
                        <Box>
                          <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                            {a.name}
                            {a.general ? (
                              <Box component="span" sx={{ ml: 1, px: 0.75, py: 0.1, borderRadius: 999, fontFamily: typography.fontFamilyMono, fontSize: '10px', letterSpacing: '0.08em', border: 1, borderColor: 'divider', color: 'text.secondary', verticalAlign: 'middle' }}>
                                GENERAL DE LA EMPRESA
                              </Box>
                            ) : null}
                          </Typography>
                          <Typography variant="body2" color="text.secondary">
                            {a.description || a.path_prefix}
                          </Typography>
                        </Box>
                      </Box>
                    </TableCell>
                    <TableCell align="center">
                      {a.my_level ? (
                        <CorporateTableChip
                          label={ACCESS_LABELS[a.my_level] || a.my_level}
                          intent={a.my_level === 'write' ? 'success' : 'info'}
                        />
                      ) : (
                        <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>—</Typography>
                      )}
                    </TableCell>
                    {canEdit && (
                      <TableCell align="right" onClick={(e) => e.stopPropagation()}>
                        <Tooltip title="Editar área">
                          <IconButton size="small" onClick={() => setAreaDialog({ mode: 'edit', area: a })}>
                            <EditIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                        <Tooltip title="Eliminar área">
                          <IconButton size="small" onClick={() => setDeleteArea(a)}>
                            <DeleteOutlineIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      </TableCell>
                    )}
                  </TableRow>
                ))
              )}
            </CorporateTable>
          </PageContentSection>
        ) : (
          <PageContentSection flex>
            <Box
              onDragEnter={canWriteHere ? handleDragEnter : undefined}
              onDragOver={canWriteHere ? handleDragOver : undefined}
              onDragLeave={canWriteHere ? handleDragLeave : undefined}
              onDrop={canWriteHere ? handleDrop : undefined}
              sx={{
                position: 'relative',
                flex: 1,
                minHeight: 0,
                display: 'flex',
                flexDirection: 'column',
              }}
            >
            <CorporateTable fillHeight columns={entryColumns}>
              {filteredEntries.length === 0 ? (
                <TableRow>
                  <CorporateTableEmptyCell colSpan={entryColumns.length}>
                    <EmptyState
                      icon={<MenuBookIcon sx={{ fontSize: 40 }} />}
                      title="Carpeta vacía"
                      description={
                        canWriteHere
                          ? 'Arrastra ficheros aquí, crea un .md o súbelos con el botón.'
                          : 'No hay documentos en esta carpeta.'
                      }
                    />
                  </CorporateTableEmptyCell>
                </TableRow>
              ) : (
                filteredEntries.map((entry) => (
                  <TableRow
                    key={entry.path}
                    hover
                    sx={{ cursor: 'pointer' }}
                    onClick={() =>
                      entry.is_folder ? navigateTo(entry.path) : openFile(entry.path)
                    }
                  >
                    <TableCell>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
                        {entry.is_folder ? (
                          <FolderIcon sx={{ color: colors.accentSecondary.main, fontSize: 22 }} />
                        ) : entry.name.toLowerCase().endsWith('.md') ? (
                          <DescriptionOutlinedIcon sx={{ color: colors.accentSecondary.main, fontSize: 22 }} />
                        ) : (
                          <InsertDriveFileOutlinedIcon sx={{ color: colors.accentSecondary.main, fontSize: 22 }} />
                        )}
                        <Typography variant="subtitle2" sx={{ fontWeight: entry.is_folder ? 600 : 500 }}>
                          {entry.name}
                        </Typography>
                      </Box>
                    </TableCell>
                    <TableCell align="center">
                      <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
                        {entry.is_folder ? '—' : formatBytes(entry.size_bytes)}
                      </Typography>
                    </TableCell>
                    <TableCell align="center">
                      <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
                        {entry.is_folder ? '—' : formatDate(entry.updated_at)}
                      </Typography>
                    </TableCell>
                    {canWriteHere && (
                      <TableCell align="right" onClick={(e) => e.stopPropagation()}>
                        {!entry.is_folder && (
                          <>
                            <Tooltip title="Descargar">
                              <IconButton size="small" onClick={() => handleDownload(entry)}>
                                <DownloadIcon fontSize="small" />
                              </IconButton>
                            </Tooltip>
                            <Tooltip title="Eliminar">
                              <IconButton size="small" onClick={() => setDeleteEntry(entry)}>
                                <DeleteOutlineIcon fontSize="small" />
                              </IconButton>
                            </Tooltip>
                          </>
                        )}
                      </TableCell>
                    )}
                  </TableRow>
                ))
              )}
            </CorporateTable>
            {canWriteHere && dragOver && (
              <Box
                sx={{
                  position: 'absolute',
                  inset: 0,
                  zIndex: 2,
                  pointerEvents: 'none',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: 1,
                  borderRadius: `${shape.borderRadius.medium}px`,
                  border: `2px dashed ${colors.primary.main}`,
                  backgroundColor: callout.brand.background,
                }}
              >
                <CloudUploadOutlinedIcon sx={{ fontSize: 40, color: colors.primary.main }} />
                <Typography variant="subtitle1" sx={{ fontWeight: 600, color: colors.ink.main }}>
                  Suelta para subir a esta carpeta
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Se aceptan varios ficheros o una carpeta
                </Typography>
              </Box>
            )}
            </Box>
          </PageContentSection>
        )}
      </Box>

      <KnowledgeFileDrawer
        open={Boolean(file || openingPath)}
        file={file}
        pendingPath={openingPath}
        loading={Boolean(openingPath)}
        editing={editing}
        draft={draft}
        actionLoading={actionLoading}
        onClose={closeFile}
        onDraftChange={setDraft}
        onStartEdit={() => {
          setDraft(file?.content || '');
          setEditing(true);
        }}
        onCancelEdit={() => setEditing(false)}
        onSave={handleSaveFile}
        onDownload={() => {
          if (file) void handleDownload(file);
        }}
      />

      <AreaDialog
        state={areaDialog}
        onClose={() => setAreaDialog(null)}
        onSave={handleSaveArea}
      />

      <NewFileDialog
        open={newFileOpen}
        folder={path}
        onClose={() => setNewFileOpen(false)}
        onCreate={async (name) => {
          const target = `${path}${name}`;
          await apiService.writeKnowledgeFile(target, `# ${name.replace(/\.md$/i, '')}\n\n`);
          await loadTree(path);
          await openFile(target);
          setEditing(true);
        }}
      />

      <CorporateConfirmDialog
        open={Boolean(deleteEntry)}
        onClose={() => setDeleteEntry(null)}
        title="Eliminar documento"
        confirmLabel="Eliminar"
        onConfirm={handleDeleteEntry}
        loading={actionLoading}
        intent="delete"
      >
        ¿Eliminar <strong>{deleteEntry?.name}</strong>? Esta acción no se puede deshacer.
      </CorporateConfirmDialog>

      <CorporateConfirmDialog
        open={Boolean(deleteArea)}
        onClose={() => setDeleteArea(null)}
        title="Eliminar área"
        confirmLabel="Eliminar"
        onConfirm={handleDeleteArea}
        loading={actionLoading}
        intent="delete"
      >
        ¿Eliminar el área <strong>{deleteArea?.name}</strong>? Solo es posible si no contiene
        documentos.
      </CorporateConfirmDialog>
    </PageShell>
  );
}

// --- Diálogo de crear/editar área ---

function AreaDialog({
  state,
  onClose,
  onSave,
}: {
  state: AreaDialogState;
  onClose: () => void;
  onSave: (payload: KnowledgeAreaPayload) => Promise<void>;
}) {
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [slugTouched, setSlugTouched] = useState(false);
  const [description, setDescription] = useState('');
  const [general, setGeneral] = useState(false);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const { isCompanyAdmin, info } = useWorkspace();

  const open = state !== null;
  const isEdit = state?.mode === 'edit';

  useEffect(() => {
    if (!open) return;
    if (state?.mode === 'edit') {
      setName(state.area.name);
      setSlug(state.area.slug);
      setDescription(state.area.description || '');
    } else {
      setName('');
      setSlug('');
      setDescription('');
      setGeneral(false);
    }
    setSlugTouched(false);
    setError('');
  }, [open, state]);

  const handleSave = async () => {
    setError('');
    if (!name.trim()) {
      setError('El nombre es obligatorio.');
      return;
    }
    const finalSlug = isEdit ? slug : slugifyCatalog(slugTouched ? slug : name);
    if (!finalSlug) {
      setError('Slug inválido.');
      return;
    }
    setSaving(true);
    try {
      await onSave({ slug: finalSlug, name: name.trim(), description: description.trim() || null, general });
      onClose();
    } catch (e) {
      setError(apiErrorDetail(e, 'No se pudo guardar el área.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <CorporateDialog
      open={open}
      onClose={onClose}
      title={isEdit ? 'Editar área' : 'Nueva área de conocimiento'}
      maxWidth="sm"
      actions={
        <>
          <CorporateButton colorVariant="cancel" onClick={onClose} disabled={saving}>
            Cancelar
          </CorporateButton>
          <CorporateButton colorVariant="primary" onClick={handleSave} loading={saving}>
            Guardar
          </CorporateButton>
        </>
      }
    >
      {error && <Alert severity="error">{error}</Alert>}
      <DialogSection
        title="Área"
        subtitle="Cada área es una carpeta raíz del grafo con acceso segmentado por roles y agentes."
      >
        <Box sx={dialogFormStackSx()}>
          <CorporateTextField
            label="Nombre"
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              if (!isEdit && !slugTouched) setSlug(slugifyCatalog(e.target.value));
            }}
            required
            fullWidth
            size="medium"
            autoFocus
          />
          <CorporateTextField
            label="Slug"
            value={slug}
            onChange={(e) => {
              setSlugTouched(true);
              setSlug(slugifyCatalog(e.target.value));
            }}
            helperText={isEdit ? 'El slug no se puede cambiar' : 'Carpeta raíz en el blob (minúsculas)'}
            fullWidth
            size="medium"
            disabled={isEdit}
          />
          <CorporateTextField
            label="Descripción"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            fullWidth
            size="medium"
            multiline
            minRows={2}
            helperText="Qué contiene y cuándo consultarla; los agentes la ven en su índice."
          />
          {!isEdit && isCompanyAdmin && (
            <FormControlLabel
              control={<Switch checked={general} onChange={(e) => setGeneral(e.target.checked)} />}
              label={
                general
                  ? 'Conocimiento general de la empresa: lo leen todos los departamentos'
                  : `Solo del departamento ${info?.department?.name ?? 'actual'}`
              }
            />
          )}
        </Box>
      </DialogSection>
    </CorporateDialog>
  );
}

// --- Diálogo de nuevo fichero markdown ---

function NewFileDialog({
  open,
  folder,
  onClose,
  onCreate,
}: {
  open: boolean;
  folder: string;
  onClose: () => void;
  onCreate: (name: string) => Promise<void>;
}) {
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setName('');
      setError('');
    }
  }, [open]);

  const handleCreate = async () => {
    setError('');
    let clean = name.trim().replace(/\s+/g, '_').toLowerCase();
    if (!clean) {
      setError('El nombre es obligatorio.');
      return;
    }
    if (!/\.(md|txt|csv|json)$/i.test(clean)) clean = `${clean}.md`;
    setSaving(true);
    try {
      await onCreate(clean);
      onClose();
    } catch (e) {
      setError(apiErrorDetail(e, 'No se pudo crear el documento.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <CorporateDialog
      open={open}
      onClose={onClose}
      title="Nuevo documento"
      maxWidth="sm"
      actions={
        <>
          <CorporateButton colorVariant="cancel" onClick={onClose} disabled={saving}>
            Cancelar
          </CorporateButton>
          <CorporateButton colorVariant="primary" onClick={handleCreate} loading={saving}>
            Crear
          </CorporateButton>
        </>
      }
    >
      {error && <Alert severity="error">{error}</Alert>}
      <DialogSection title="Documento" subtitle={`Se creará en ${folder}`}>
        <CorporateTextField
          label="Nombre del fichero"
          value={name}
          onChange={(e) => setName(e.target.value)}
          helperText="Ej.: politica_pii.md (si no indicas extensión se usará .md)"
          required
          fullWidth
          size="medium"
          autoFocus
        />
      </DialogSection>
    </CorporateDialog>
  );
}
