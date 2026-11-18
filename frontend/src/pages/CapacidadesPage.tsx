import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Alert,
  Box,
  Breadcrumbs,
  IconButton,
  Link,
  TableCell,
  TableRow,
  Tooltip,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import BoltIcon from '@mui/icons-material/Bolt';
import CreateNewFolderIcon from '@mui/icons-material/CreateNewFolder';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import EditIcon from '@mui/icons-material/Edit';
import FolderIcon from '@mui/icons-material/Folder';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import { apiService } from '../services/api';
import {
  Skill,
  SkillArea,
  SkillAreaPayload,
  SkillBrief,
  SkillPayload,
  SkillTree,
  SkillTreeEntry,
} from '../types/platform';
import {
  PageHeader,
  PageShell,
  PageContentSection,
  PageToolbar,
  KpiStrip,
  CorporateTable,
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
import { colors, typeScale } from '../theme/designTokens';
import { useAuth } from '../contexts/AuthContext';
import { canEditPage, slugifyCatalog } from '../utils/pagePermissions';
import { errorMessage } from '../utils/errorMessage';
import { StatusChip } from '../components/StatusChip';
import { SkillDrawer } from '../components/platform/SkillDrawer';
import type { CorporateTableColumn } from '../components/ui/CorporateTableHeader';

type AreaDialogState =
  | { mode: 'create'; parentPath?: string }
  | { mode: 'edit'; area: SkillArea }
  | null;

function formatDate(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? '—' : d.toLocaleString('es-ES');
}

export function CapacidadesPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('capacidades', user, access);
  const [searchParams, setSearchParams] = useSearchParams();

  const [areas, setAreas] = useState<SkillArea[]>([]);
  const [skills, setSkills] = useState<SkillBrief[]>([]);
  const [path, setPath] = useState(searchParams.get('path') || '');
  const [tree, setTree] = useState<SkillTree | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [search, setSearch] = useState('');
  const [actionLoading, setActionLoading] = useState(false);
  const importInputRef = useRef<HTMLInputElement>(null);

  const [selected, setSelected] = useState<Skill | null>(null);
  const [openingSlug, setOpeningSlug] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [areaDialog, setAreaDialog] = useState<AreaDialogState>(null);
  const [deleteArea, setDeleteArea] = useState<SkillArea | null>(null);
  const [deleteSkill, setDeleteSkill] = useState<Skill | null>(null);

  const isRoot = path === '';

  const loadAreas = useCallback(async () => {
    const list = await apiService.listSkillAreas();
    setAreas(list);
    return list;
  }, []);

  const loadSkills = useCallback(async () => {
    const list = await apiService.listSkills();
    setSkills(list);
    return list;
  }, []);

  const loadTree = useCallback(async (target: string) => {
    if (!target) {
      setTree(null);
      return;
    }
    setTree(await apiService.getSkillTree(target));
  }, []);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      await Promise.all([loadAreas(), loadSkills(), loadTree(path)]);
    } catch (e) {
      setError(errorMessage(e, 'No se pudo cargar el catálogo de capacidades.'));
    } finally {
      setLoading(false);
    }
  }, [loadAreas, loadSkills, loadTree, path]);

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

  const openSkill = useCallback(async (slug: string) => {
    setOpeningSlug(slug);
    setCreateOpen(false);
    try {
      setError('');
      setSelected(await apiService.getSkill(slug));
      searchParams.set('slug', slug);
      setSearchParams(searchParams, { replace: true });
    } catch (e) {
      setSelected(null);
      setError(errorMessage(e, 'No se pudo abrir la ficha.'));
    } finally {
      setOpeningSlug(null);
    }
  }, [searchParams, setSearchParams]);

  useEffect(() => {
    const slug = searchParams.get('slug');
    if (slug && selected?.slug !== slug && openingSlug !== slug) {
      void openSkill(slug);
    }
    // Solo reacciona al query param inicial / cambios externos.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const closeDrawer = () => {
    setSelected(null);
    setCreateOpen(false);
    if (searchParams.get('slug')) {
      searchParams.delete('slug');
      setSearchParams(searchParams, { replace: true });
    }
  };

  const filteredAreas = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return areas;
    return areas.filter(
      (a) =>
        a.name.toLowerCase().includes(q) ||
        a.slug.toLowerCase().includes(q) ||
        (a.description || '').toLowerCase().includes(q),
    );
  }, [areas, search]);

  const filteredEntries = useMemo(() => {
    const entries = tree?.entries ?? [];
    const q = search.trim().toLowerCase();
    if (!q) return entries;
    return entries.filter(
      (e) =>
        e.name.toLowerCase().includes(q) ||
        (e.slug || '').toLowerCase().includes(q) ||
        (e.summary || '').toLowerCase().includes(q),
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

  const published = skills.filter((s) => s.status === 'publicado').length;
  const drafts = skills.filter((s) => s.status === 'borrador').length;

  const handleSaveArea = async (payload: SkillAreaPayload) => {
    if (areaDialog?.mode === 'edit') {
      await apiService.updateSkillArea(areaDialog.area.id, {
        name: payload.name,
        description: payload.description,
      });
    } else {
      await apiService.createSkillArea({
        ...payload,
        parent_path: areaDialog?.mode === 'create' ? areaDialog.parentPath : payload.parent_path,
      });
    }
    await loadData();
  };

  const handleDeleteArea = async () => {
    if (!deleteArea) return;
    setActionLoading(true);
    try {
      await apiService.deleteSkillArea(deleteArea.id);
      setDeleteArea(null);
      await loadData();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo eliminar el área.'));
    } finally {
      setActionLoading(false);
    }
  };

  const handleImportFile = async (file: File) => {
    setActionLoading(true);
    setError('');
    setNotice('');
    try {
      const parsed: unknown = JSON.parse(await file.text());
      const items = Array.isArray(parsed)
        ? parsed
        : (parsed as { skills?: unknown[] })?.skills;
      if (!Array.isArray(items) || items.length === 0) {
        throw new Error('El fichero no contiene skills (se espera una lista o {"skills": [...]}).');
      }
      const publish = !Array.isArray(parsed) && Boolean((parsed as { publish?: boolean }).publish);
      const skillsPayload = (items as Array<SkillPayload & { slug: string }>).map((s) => ({
        ...s,
        area_path: s.area_path ?? (path || undefined),
      }));
      const results = await apiService.importSkills({ skills: skillsPayload, publish });
      setNotice(
        results
          .map((r) => `${r.slug}: ${r.action === 'created' ? 'creada' : 'actualizada'} (${r.version} · ${r.status})`)
          .join(' · '),
      );
      await loadData();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo importar el fichero de skills.'));
    } finally {
      setActionLoading(false);
    }
  };

  const handleCreateSkill = async (payload: SkillPayload) => {
    const created = await apiService.createSkill({
      ...payload,
      area_path: payload.area_path || path || undefined,
    });
    setCreateOpen(false);
    await loadData();
    await openSkill(created.slug);
  };

  const handleUpdateSkill = async (payload: SkillPayload) => {
    if (!selected) throw new Error('Sin capacidad seleccionada');
    const updated = await apiService.updateSkill(selected.slug, payload);
    setSelected(updated);
    await loadData();
    return updated;
  };

  const runAction = async (fn: () => Promise<Skill>) => {
    if (!selected) return;
    setActionLoading(true);
    setError('');
    try {
      setSelected(await fn());
      await loadData();
    } catch (e) {
      setError(errorMessage(e, 'La acción no se pudo completar.'));
    } finally {
      setActionLoading(false);
    }
  };

  const handleDeleteSkill = async () => {
    const target = deleteSkill;
    if (!target) return;
    setActionLoading(true);
    try {
      await apiService.deleteSkill(target.slug);
      setDeleteSkill(null);
      closeDrawer();
      await loadData();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo eliminar.'));
    } finally {
      setActionLoading(false);
    }
  };

  const areaColumns: CorporateTableColumn[] = [
    { id: 'name', label: 'Área' },
    { id: 'counts', label: 'Contenido', align: 'center' },
    ...(canEdit ? [{ id: 'actions', label: '', align: 'right' as const }] : []),
  ];

  const entryColumns: CorporateTableColumn[] = [
    { id: 'name', label: 'Nombre' },
    { id: 'status', label: 'Estado', align: 'center' },
    { id: 'updated', label: 'Actualizado', align: 'center' },
    ...(canEdit ? [{ id: 'actions', label: '', align: 'right' as const }] : []),
  ];

  const currentAreaForEdit = tree?.area
    ? {
        id: tree.area.id,
        slug: tree.area.slug,
        name: tree.area.name,
        path: tree.area.path,
        description: tree.area.description,
        parent_id: tree.area.parent_id,
        sort_order: tree.area.sort_order,
      }
    : null;

  return (
    <PageShell fullHeight>
      <PageHeader
        title="Skills"
        subtitle="Árbol de instrucciones por tipología. Solo las publicadas se inyectan en runtime. Los permisos MCP se conceden en el agente."
        actions={
          canEdit ? (
            <>
              <input
                ref={importInputRef}
                type="file"
                accept=".json,application/json"
                hidden
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = '';
                  if (file) void handleImportFile(file);
                }}
              />
              <CorporateButton
                colorVariant="primary"
                startIcon={<UploadFileIcon />}
                onClick={() => importInputRef.current?.click()}
                disabled={actionLoading}
              >
                Importar JSON
              </CorporateButton>
            </>
          ) : undefined
        }
        toolbar={
          <PageToolbar>
            <CorporateToolbarSearchField
              value={search}
              onChange={setSearch}
              placeholder={isRoot ? 'Buscar áreas…' : 'Buscar en esta carpeta…'}
            />
            <ClearFiltersButton visible={Boolean(search.trim())} onClick={() => setSearch('')} />
            <RefreshButton onClick={loadData} disabled={loading} />
            {canEdit && (
              <CorporateButton
                variant="outlined"
                startIcon={<UploadFileIcon />}
                onClick={() => importInputRef.current?.click()}
                disabled={actionLoading}
              >
                Importar JSON
              </CorporateButton>
            )}
            {isRoot && canEdit && (
              <CorporateButton
                colorVariant="primary"
                startIcon={<CreateNewFolderIcon />}
                onClick={() => setAreaDialog({ mode: 'create' })}
              >
                Nueva área
              </CorporateButton>
            )}
            {!isRoot && canEdit && (
              <>
                <CorporateButton
                  variant="outlined"
                  startIcon={<CreateNewFolderIcon />}
                  onClick={() => setAreaDialog({ mode: 'create', parentPath: path })}
                >
                  Nueva carpeta
                </CorporateButton>
                <CorporateButton
                  colorVariant="primary"
                  startIcon={<AddIcon />}
                  onClick={() => {
                    setSelected(null);
                    setCreateOpen(true);
                  }}
                >
                  Nueva capacidad
                </CorporateButton>
              </>
            )}
          </PageToolbar>
        }
      />

      {error && (
        <Alert severity="error" sx={{ mb: 2, flexShrink: 0 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" sx={{ mb: 2, flexShrink: 0 }} onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}

      <KpiStrip
        layout="grid"
        md={4}
        items={[
          { value: skills.length, label: 'Capacidades' },
          { value: published, label: 'Publicadas' },
          { value: drafts, label: 'Borradores' },
        ]}
      />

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
                {tree?.area.name || seg.name}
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
          <SkeletonLoader variant="table" count={5} columns={3} />
        ) : isRoot ? (
          <PageContentSection flex>
            <CorporateTable fillHeight columns={areaColumns}>
              {filteredAreas.length === 0 ? (
                <TableRow>
                  <CorporateTableEmptyCell colSpan={areaColumns.length}>
                    <EmptyState
                      icon={<BoltIcon sx={{ fontSize: 40 }} />}
                      title="Sin áreas"
                      description={
                        canEdit
                          ? 'Crea la primera tipología para organizar las capacidades.'
                          : 'No hay áreas de capacidades.'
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
                    key={a.id}
                    hover
                    sx={{ cursor: 'pointer' }}
                    onClick={() => navigateTo(a.path)}
                  >
                    <TableCell>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
                        <FolderIcon sx={{ color: colors.accentSecondary.main, fontSize: 22 }} />
                        <Box>
                          <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                            {a.name}
                          </Typography>
                          <Typography variant="body2" color="text.secondary">
                            {a.description || a.path}
                          </Typography>
                        </Box>
                      </Box>
                    </TableCell>
                    <TableCell align="center">
                      <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
                        {a.child_count || 0} carpetas · {a.skill_count || 0} capacidades
                      </Typography>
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
            <CorporateTable fillHeight columns={entryColumns}>
              {filteredEntries.length === 0 ? (
                <TableRow>
                  <CorporateTableEmptyCell colSpan={entryColumns.length}>
                    <EmptyState
                      icon={<BoltIcon sx={{ fontSize: 40 }} />}
                      title="Carpeta vacía"
                      description={
                        canEdit
                          ? 'Crea una carpeta o una capacidad en este nivel.'
                          : 'No hay capacidades en esta carpeta.'
                      }
                    />
                  </CorporateTableEmptyCell>
                </TableRow>
              ) : (
                filteredEntries.map((entry) => (
                  <TreeRow
                    key={entry.kind === 'folder' ? entry.path || entry.id || entry.name : entry.slug || entry.name}
                    entry={entry}
                    canEdit={canEdit}
                    currentArea={currentAreaForEdit}
                    onOpenFolder={(target) => navigateTo(target)}
                    onOpenSkill={(slug) => void openSkill(slug)}
                    onEditFolder={(area) => setAreaDialog({ mode: 'edit', area })}
                    onDeleteFolder={(area) => setDeleteArea(area)}
                  />
                ))
              )}
            </CorporateTable>
          </PageContentSection>
        )}
      </Box>

      <SkillDrawer
        open={createOpen || Boolean(selected) || Boolean(openingSlug)}
        mode={createOpen ? 'create' : 'view'}
        skill={createOpen ? null : selected}
        loading={Boolean(openingSlug)}
        canEdit={canEdit}
        areaPath={path || selected?.area_path}
        onClose={closeDrawer}
        onCreate={handleCreateSkill}
        onUpdate={handleUpdateSkill}
        onPublish={() => runAction(() => apiService.publishSkill(selected!.slug))}
        onArchive={() => runAction(() => apiService.archiveSkill(selected!.slug))}
        onRollback={(index) => runAction(() => apiService.rollbackSkill(selected!.slug, index))}
        onDelete={() => selected && setDeleteSkill(selected)}
        actionLoading={actionLoading}
        onImportClick={canEdit ? () => importInputRef.current?.click() : undefined}
      />

      <SkillAreaDialog state={areaDialog} onClose={() => setAreaDialog(null)} onSave={handleSaveArea} />

      <CorporateConfirmDialog
        open={Boolean(deleteArea)}
        onClose={() => setDeleteArea(null)}
        title="Eliminar área"
        confirmLabel="Eliminar"
        onConfirm={handleDeleteArea}
        loading={actionLoading}
        intent="delete"
      >
        ¿Eliminar <strong>{deleteArea?.name}</strong>? Solo es posible si no contiene carpetas ni
        capacidades.
      </CorporateConfirmDialog>

      <CorporateConfirmDialog
        open={Boolean(deleteSkill)}
        onClose={() => setDeleteSkill(null)}
        title="Eliminar capacidad"
        confirmLabel="Eliminar"
        onConfirm={handleDeleteSkill}
        loading={actionLoading}
        intent="delete"
      >
        ¿Eliminar <strong>{deleteSkill?.name}</strong>? Solo si ningún agente la usa.
      </CorporateConfirmDialog>
    </PageShell>
  );
}

function TreeRow({
  entry,
  canEdit,
  currentArea,
  onOpenFolder,
  onOpenSkill,
  onEditFolder,
  onDeleteFolder,
}: {
  entry: SkillTreeEntry;
  canEdit: boolean;
  currentArea: SkillArea | null;
  onOpenFolder: (path: string) => void;
  onOpenSkill: (slug: string) => void;
  onEditFolder: (area: SkillArea) => void;
  onDeleteFolder: (area: SkillArea) => void;
}) {
  const isFolder = entry.kind === 'folder';
  return (
    <TableRow
      hover
      sx={{ cursor: 'pointer' }}
      onClick={() => {
        if (isFolder && entry.path) onOpenFolder(entry.path);
        else if (entry.slug) onOpenSkill(entry.slug);
      }}
    >
      <TableCell>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
          {isFolder ? (
            <FolderIcon sx={{ color: colors.accentSecondary.main, fontSize: 22 }} />
          ) : (
            <BoltIcon sx={{ color: colors.accentSecondary.main, fontSize: 22 }} />
          )}
          <Box>
            <Typography variant="subtitle2" sx={{ fontWeight: isFolder ? 600 : 500 }}>
              {entry.name}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {isFolder ? entry.description || entry.path : entry.summary || entry.slug}
            </Typography>
          </Box>
        </Box>
      </TableCell>
      <TableCell align="center">
        {isFolder ? (
          <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
            {entry.child_count || 0} · {entry.skill_count || 0}
          </Typography>
        ) : (
          <StatusChip status={entry.status || ''} />
        )}
      </TableCell>
      <TableCell align="center">
        <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
          {isFolder ? '—' : formatDate(entry.updated_at)}
        </Typography>
      </TableCell>
      {canEdit && (
        <TableCell align="right" onClick={(e) => e.stopPropagation()}>
          {isFolder && entry.id && (
            <>
              <Tooltip title="Editar carpeta">
                <IconButton
                  size="small"
                  onClick={() =>
                    onEditFolder({
                      id: entry.id as string,
                      slug: entry.slug || '',
                      name: entry.name,
                      path: entry.path || '',
                      description: entry.description,
                      parent_id: currentArea?.id ?? null,
                      sort_order: 0,
                    })
                  }
                >
                  <EditIcon fontSize="small" />
                </IconButton>
              </Tooltip>
              <Tooltip title="Eliminar carpeta">
                <IconButton
                  size="small"
                  onClick={() =>
                    onDeleteFolder({
                      id: entry.id as string,
                      slug: entry.slug || '',
                      name: entry.name,
                      path: entry.path || '',
                      description: entry.description,
                      parent_id: currentArea?.id ?? null,
                      sort_order: 0,
                    })
                  }
                >
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            </>
          )}
        </TableCell>
      )}
    </TableRow>
  );
}

function SkillAreaDialog({
  state,
  onClose,
  onSave,
}: {
  state: AreaDialogState;
  onClose: () => void;
  onSave: (payload: SkillAreaPayload) => Promise<void>;
}) {
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [slugTouched, setSlugTouched] = useState(false);
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const open = state !== null;
  const isEdit = state?.mode === 'edit';
  const isNested = state?.mode === 'create' && Boolean(state.parentPath);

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
      await onSave({
        slug: finalSlug,
        name: name.trim(),
        description: description.trim() || null,
        parent_path: state?.mode === 'create' ? state.parentPath : undefined,
      });
      onClose();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo guardar el área.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <CorporateDialog
      open={open}
      onClose={onClose}
      title={isEdit ? 'Editar área' : isNested ? 'Nueva carpeta' : 'Nueva área'}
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
        title={isNested ? 'Carpeta' : 'Área'}
        subtitle={
          isNested
            ? 'Subgrupo dentro de la tipología actual. El slug no se podrá cambiar.'
            : 'Tipología raíz del catálogo de capacidades. El slug no se podrá cambiar.'
        }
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
            helperText={isEdit ? 'El slug no se puede cambiar' : 'Identificador en minúsculas'}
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
          />
        </Box>
      </DialogSection>
    </CorporateDialog>
  );
}
