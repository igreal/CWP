import { useEffect, useMemo, useState } from 'react';
import { Alert, Box, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material';
import { apiService } from '../../services/api';
import { AgentBundlePatchChange, AgentBundlePatchResult } from '../../types/platform';
import {
  CorporateButton,
  CorporateCallout,
  CorporateTextField,
} from '../../components/ui';
import { CorporateDialog, DialogSection } from '../../components/ui/dialog';
import { cwpTokens } from '../../constants/nav';
import { colors, typeScale } from '../../theme/designTokens';

type Props = {
  slug: string;
  open: boolean;
  onClose: () => void;
  onApplied: () => Promise<void> | void;
};

function examplePatch(slug: string): string {
  return JSON.stringify(
    {
      CWP_AGENT_PATCH: 1,
      target_slug: slug,
      ops: [
        {
          op: 'update_agent',
          fields: {
            reglas: ['No inventar identificadores'],
          },
        },
      ],
    },
    null,
    2,
  );
}

function formatValue(value: unknown): string {
  if (value == null || value === '') return '—';
  if (typeof value === 'string') return value;
  return JSON.stringify(value, null, 2);
}

function patchErrorMessage(err: unknown): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (Array.isArray(detail)) {
    return detail.filter((item): item is string => typeof item === 'string').join('\n');
  }
  if (typeof detail === 'string') return detail;
  return 'El parche no es válido.';
}

export function AgentBundlePatchDialog({ slug, open, onClose, onApplied }: Props) {
  const [text, setText] = useState('');
  const [preview, setPreview] = useState<AgentBundlePatchResult | null>(null);
  const [error, setError] = useState('');
  const [previewing, setPreviewing] = useState(false);
  const [applying, setApplying] = useState(false);

  useEffect(() => {
    if (!open) return;
    setText('');
    setPreview(null);
    setError('');
  }, [open, slug]);

  const changed = useMemo(
    () => (preview?.changes ?? []).filter((row) => row.status === 'changed'),
    [preview],
  );

  const handlePreview = async () => {
    setPreviewing(true);
    setError('');
    setPreview(null);
    try {
      setPreview(await apiService.previewAgentBundlePatch(slug, text));
    } catch (err) {
      setError(patchErrorMessage(err));
    } finally {
      setPreviewing(false);
    }
  };

  const handleApply = async () => {
    if (!preview || changed.length === 0) return;
    setApplying(true);
    setError('');
    try {
      await apiService.applyAgentBundlePatch(slug, text);
      await onApplied();
      onClose();
    } catch (err) {
      setError(patchErrorMessage(err));
    } finally {
      setApplying(false);
    }
  };

  return (
    <CorporateDialog
      open={open}
      onClose={applying ? () => undefined : onClose}
      title="Aplicar parche"
      maxWidth="md"
      flexLayout
      actions={
        <>
          <CorporateButton colorVariant="cancel" onClick={onClose} disabled={applying}>
            Cancelar
          </CorporateButton>
          <CorporateButton
            variant="outlined"
            onClick={() => void handlePreview()}
            loading={previewing}
            disabled={applying || !text.trim()}
          >
            Revisar cambios
          </CorporateButton>
          <CorporateButton
            colorVariant="primary"
            onClick={() => void handleApply()}
            loading={applying}
            disabled={!preview || changed.length === 0 || previewing}
          >
            Aplicar {changed.length ? `${changed.length} cambio(s)` : 'parche'}
          </CorporateButton>
        </>
      }
    >
      <CorporateCallout variant="info">
        Solo superadmin. v1 actualiza agente y skills ya asociadas (misión, reglas, flujo,
        done_when…). No escribe knowledge ni crea skills. Pega el JSON que te genere Cursor
        tras revisar el dump. Se compara con el estado actual, no con el .txt.
      </CorporateCallout>

      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ whiteSpace: 'pre-wrap' }}>
          {error}
        </Alert>
      )}

      <DialogSection title="Parche" subtitle="JSON CWP_AGENT_PATCH. target_slug debe ser este agente.">
        <CorporateTextField
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setPreview(null);
          }}
          placeholder={examplePatch(slug)}
          multiline
          minRows={10}
          maxRows={18}
          fullWidth
          spellCheck={false}
        />
      </DialogSection>

      {preview && (
        <DialogSection
          divider
          title="Cambios respecto al estado actual"
          subtitle={
            changed.length
              ? 'Revisa el antes/después y confirma. Las listas se sustituyen enteras.'
              : 'Nada que aplicar.'
          }
        >
          <PatchChangesTable rows={preview.changes} />
        </DialogSection>
      )}
    </CorporateDialog>
  );
}

function PatchChangesTable({ rows }: { rows: AgentBundlePatchChange[] }) {
  if (rows.length === 0) {
    return (
      <Typography sx={{ fontSize: typeScale.body, color: colors.text.primary }}>Sin cambios.</Typography>
    );
  }
  return (
    <Box sx={{ border: `1px solid ${cwpTokens.gray}`, borderRadius: 1, overflow: 'auto' }}>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Destino</TableCell>
            <TableCell>Campo</TableCell>
            <TableCell>Antes</TableCell>
            <TableCell>Después</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((row) => (
            <TableRow
              key={`${row.op}-${row.target}-${row.field}`}
              sx={{
                bgcolor: row.status === 'changed' ? 'rgba(255, 255, 255, 0.04)' : undefined,
                opacity: row.status === 'unchanged' ? 0.55 : 1,
              }}
            >
              <TableCell sx={{ fontSize: typeScale.caption, verticalAlign: 'top', whiteSpace: 'nowrap' }}>
                {row.target}
              </TableCell>
              <TableCell sx={{ fontSize: typeScale.caption, verticalAlign: 'top' }}>{row.field}</TableCell>
              <TableCell sx={{ fontSize: typeScale.caption, verticalAlign: 'top', whiteSpace: 'pre-wrap' }}>
                {formatValue(row.before)}
              </TableCell>
              <TableCell sx={{ fontSize: typeScale.caption, verticalAlign: 'top', whiteSpace: 'pre-wrap' }}>
                {formatValue(row.after)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Box>
  );
}
