import { Box, Chip, Typography } from '@mui/material';
import { colors, cwpTokens, overlay, typeScale } from '../theme/designTokens';
import { OFFICE_EXTENSIONS, type OpenApp } from '../types/workspace';
import type { A2uiSurfaceSpec } from '../utils/a2ui';

export interface ContentBlockRow {
  label: string;
  value: string;
}

export interface ContentBlock {
  type: string;
  template?: string;
  title?: string;
  accent?: string;
  rows?: ContentBlockRow[];
  bullets?: string[];
  file_id?: string;
  nombre?: string;
  tool?: string;
  server?: string;
  resource_uri?: string;
  tool_input?: Record<string, unknown>;
  tool_result?: Record<string, unknown> | null;
  surface?: A2uiSurfaceSpec;
}

const ACCENT: Record<string, { border: string; title: string; bg: string }> = {
  teal: { border: cwpTokens.teal, title: cwpTokens.teal, bg: overlay(0.04) },
  amber: { border: colors.warning.main, title: colors.warning.main, bg: colors.warning.light },
  violet: { border: cwpTokens.violet, title: cwpTokens.violet, bg: overlay(0.04) },
  blue: { border: colors.info.main, title: colors.info.main, bg: colors.info.light },
};

function SectionCard({ block }: { block: ContentBlock }) {
  const accent = ACCENT[block.accent || 'teal'] || ACCENT.teal;
  const rows = block.rows ?? [];
  const bullets = block.bullets ?? [];

  return (
    <Box
      sx={{
        mt: 1.25,
        borderRadius: 1.5,
        border: `1px solid ${cwpTokens.gray}`,
        borderLeft: `3px solid ${accent.border}`,
        bgcolor: accent.bg,
        overflow: 'hidden',
      }}
    >
      {block.title && (
        <Typography
          sx={{
            px: 1.25,
            py: 0.75,
            fontSize: typeScale.caption,
            fontWeight: 700,
            color: accent.title,
            borderBottom: rows.length || bullets.length ? `1px solid ${cwpTokens.gray}` : 'none',
          }}
        >
          {block.title}
        </Typography>
      )}
      {rows.length > 0 && (
        <Box sx={{ px: 1.25, py: 0.75 }}>
          {rows.map((row) => (
            <Box
              key={`${row.label}-${row.value}`}
              sx={{
                display: 'flex',
                gap: 1,
                py: 0.35,
                fontSize: typeScale.caption,
                lineHeight: 1.45,
                flexWrap: 'wrap',
              }}
            >
              <Typography component="span" sx={{ fontWeight: 600, color: cwpTokens.slate, minWidth: 0 }}>
                {row.label}:
              </Typography>
              <Typography component="span" sx={{ color: colors.text.secondary, wordBreak: 'break-word' }}>
                {row.value}
              </Typography>
            </Box>
          ))}
        </Box>
      )}
      {bullets.length > 0 && (
        <Box component="ul" sx={{ m: 0, px: 2.25, py: 0.75, fontSize: typeScale.caption, color: colors.text.secondary }}>
          {bullets.map((item) => (
            <Box component="li" key={item} sx={{ mb: 0.35 }}>
              {item}
            </Box>
          ))}
        </Box>
      )}
    </Box>
  );
}

export function ChatContentBlocks({
  blocks,
  onDownloadFile,
  onOpenApp,
  onEditFile,
}: {
  blocks: ContentBlock[];
  onDownloadFile?: (fileId: string, filename: string) => void;
  onOpenApp?: (app: OpenApp) => void;
  /** Abrir un .docx/.xlsx/.pptx en el lienzo (editor Office). */
  onEditFile?: (fileId: string, filename: string) => void;
}) {
  if (!blocks?.length) return null;
  return (
    <Box>
      {blocks.map((block, idx) => {
        if (block.type === 'file' && block.file_id) {
          const name = block.nombre || 'fichero';
          return (
            <Box component="span" key={`${block.file_id}-${idx}`}>
              <Chip
                size="small"
                label={name}
                onClick={() => onDownloadFile?.(block.file_id!, name)}
                sx={{ mt: 0.75, mr: 0.5, cursor: onDownloadFile ? 'pointer' : 'default' }}
              />
              {onEditFile && OFFICE_EXTENSIONS.test(name) && (
                <Chip
                  size="small"
                  variant="outlined"
                  color="primary"
                  label="Editar en el lienzo"
                  onClick={() => onEditFile(block.file_id!, name)}
                  sx={{ mt: 0.75, mr: 0.5 }}
                />
              )}
            </Box>
          );
        }
        if (block.type === 'a2ui' && block.surface) {
          const title = block.title || 'Pantalla';
          return (
            <Chip key={`a2ui-${idx}`} size="small" color="primary" variant="outlined" label={`Abrir pantalla · ${title}`}
              disabled={!onOpenApp}
              onClick={() => onOpenApp?.({ key: `a2ui:${block.surface!.surfaceId}`, kind: 'a2ui', tool: 'a2ui', title, tool_input: {}, surface: block.surface })}
              sx={{ mt: 0.75, mr: 0.5 }} />
          );
        }
        if (block.type === 'mcp_app' && block.tool) {
          const title = block.title || block.tool;
          return (
            <Chip
              key={`app-${block.tool}-${idx}`}
              size="small"
              color="primary"
              variant="outlined"
              label={`Abrir pantalla · ${title}`}
              disabled={!onOpenApp}
              onClick={() =>
                onOpenApp?.({
                  key: `${block.tool}:${idx}:${JSON.stringify(block.tool_input ?? {})}`,
                  tool: block.tool!,
                  server: block.server,
                  title,
                  tool_input: block.tool_input ?? {},
                  tool_result: block.tool_result ?? null,
                })
              }
              sx={{ mt: 0.75, mr: 0.5 }}
            />
          );
        }
        if (block.type === 'section' || block.template === 'section_card') {
          return <SectionCard key={`${block.title ?? 'section'}-${idx}`} block={block} />;
        }
        return null;
      })}
    </Box>
  );
}
