import { Box, Chip, CircularProgress, Typography } from '@mui/material';
import { useEffect, useState } from 'react';
import { RunFile } from '../../types/runs';
import { apiService } from '../../services/api';
import { CorporateButton } from '../ui';
import { CorporateDialog } from '../ui/dialog';
import { KnowledgeMarkdown } from '../knowledge/KnowledgeMarkdown';
import { parseSpreadsheet, type SpreadsheetSheet } from './parseSpreadsheet';
import { FileTypeGlyph } from './RunFileCard';
import { parseDelimitedTable, previewKindForFile } from './runShared';
import { SpreadsheetTable } from './SpreadsheetTable';

import { typeScale } from '../../theme/designTokens';

function CsvPreview({ text }: { text: string }) {
  const { headers, rows } = parseDelimitedTable(text);
  return <SpreadsheetTable headers={headers} rows={rows} maxHeight={480} />;
}

function SpreadsheetPreview({
  sheets,
  activeIndex,
  onSelect,
}: {
  sheets: SpreadsheetSheet[];
  activeIndex: number;
  onSelect: (index: number) => void;
}) {
  if (sheets.length === 0) {
    return <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>El libro no tiene hojas.</Typography>;
  }
  const sheet = sheets[Math.min(activeIndex, sheets.length - 1)];
  return (
    <Box>
      {sheets.length > 1 && (
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75, mb: 1 }}>
          {sheets.map((item, index) => (
            <Chip
              key={item.name}
              size="small"
              label={item.name}
              color={index === activeIndex ? 'primary' : 'default'}
              variant={index === activeIndex ? 'filled' : 'outlined'}
              onClick={() => onSelect(index)}
              sx={{ fontWeight: index === activeIndex ? 700 : 500 }}
            />
          ))}
        </Box>
      )}
      <SpreadsheetTable
        headers={sheet.headers}
        rows={sheet.rows}
        truncated={sheet.truncated}
        totalRows={sheet.totalRows}
        maxHeight={480}
      />
    </Box>
  );
}

function FilePreviewBody({
  runId,
  file,
  onError,
}: {
  runId: string;
  file: RunFile;
  onError: (message: string) => void;
}) {
  const kind = previewKindForFile(file.filename, file.content_type);
  const [loading, setLoading] = useState(true);
  const [text, setText] = useState('');
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const [sheets, setSheets] = useState<SpreadsheetSheet[]>([]);
  const [sheetIndex, setSheetIndex] = useState(0);

  useEffect(() => {
    let revoked: string | null = null;
    let cancelled = false;
    setLoading(true);
    setText('');
    setObjectUrl(null);
    setSheets([]);
    setSheetIndex(0);
    apiService
      .fetchRunFileBlob(runId, file.id)
      .then(async (blob) => {
        if (cancelled) return;
        if (kind === 'image' || kind === 'pdf') {
          const typed =
            kind === 'pdf' && !blob.type.includes('pdf')
              ? new Blob([blob], { type: 'application/pdf' })
              : blob;
          const url = URL.createObjectURL(typed);
          revoked = url;
          setObjectUrl(url);
          return;
        }
        if (kind === 'spreadsheet') {
          setSheets(await parseSpreadsheet(await blob.arrayBuffer()));
          return;
        }
        setText(await blob.text());
      })
      .catch(() => {
        if (!cancelled) onError('No se pudo abrir el fichero.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
      if (revoked) URL.revokeObjectURL(revoked);
    };
  }, [runId, file.id, kind, onError]);

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
        <CircularProgress size={28} />
      </Box>
    );
  }
  if (kind === 'markdown') return <KnowledgeMarkdown source={text} />;
  if (kind === 'json') {
    return (
      <Typography component="pre" sx={{ fontFamily: 'monospace', fontSize: typeScale.caption, whiteSpace: 'pre-wrap', m: 0 }}>
        {(() => {
          try {
            return JSON.stringify(JSON.parse(text), null, 2);
          } catch {
            return text;
          }
        })()}
      </Typography>
    );
  }
  if (kind === 'text') {
    return (
      <Typography component="pre" sx={{ fontFamily: 'monospace', fontSize: typeScale.caption, whiteSpace: 'pre-wrap', m: 0 }}>
        {text}
      </Typography>
    );
  }
  if (kind === 'csv') return <CsvPreview text={text} />;
  if (kind === 'spreadsheet') {
    return <SpreadsheetPreview sheets={sheets} activeIndex={sheetIndex} onSelect={setSheetIndex} />;
  }
  if (kind === 'image' && objectUrl) {
    return <Box component="img" src={objectUrl} alt={file.filename} sx={{ maxWidth: '100%', borderRadius: 1 }} />;
  }
  if (kind === 'pdf' && objectUrl) {
    return (
      <Box
        component="iframe"
        title={file.filename}
        src={objectUrl}
        sx={{ width: '100%', height: '70vh', border: 'none', borderRadius: 1 }}
      />
    );
  }
  return (
    <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
      Este tipo de fichero no se puede previsualizar aquí. Descárgalo para abrirlo.
    </Typography>
  );
}

export function RunFilePreviewDialog({
  open,
  runId,
  file,
  onClose,
  onDownload,
  onError,
}: {
  open: boolean;
  runId: string;
  file: RunFile | null;
  onClose: () => void;
  onDownload: (file: RunFile) => void;
  onError: (message: string) => void;
}) {
  return (
    <CorporateDialog
      open={open}
      onClose={onClose}
      maxWidth="lg"
      flexLayout
      stackSections={false}
      title={
        file ? (
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, minWidth: 0, pr: 4 }}>
            <FileTypeGlyph filename={file.filename} contentType={file.content_type} />
            <Box sx={{ minWidth: 0 }}>
              <Typography sx={{ fontWeight: 700, fontSize: typeScale.subtitle, lineHeight: 1.3 }} noWrap title={file.filename}>
                {file.filename}
              </Typography>
              <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>
                Vista previa del adjunto. Descárgalo si necesitas el fichero completo.
              </Typography>
            </Box>
          </Box>
        ) : (
          'Adjunto'
        )
      }
      actions={
        <>
          {file && (
            <CorporateButton colorVariant="cancel" onClick={() => onDownload(file)}>
              Descargar
            </CorporateButton>
          )}
          <CorporateButton colorVariant="primary" onClick={onClose}>
            Cerrar
          </CorporateButton>
        </>
      }
    >
      {file && <FilePreviewBody runId={runId} file={file} onError={onError} />}
    </CorporateDialog>
  );
}
