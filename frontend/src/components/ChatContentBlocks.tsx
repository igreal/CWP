import { Box, Chip, Typography } from '@mui/material';
import { colors, cwpTokens, typeScale } from '../theme/designTokens';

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
}

const ACCENT: Record<string, { border: string; title: string; bg: string }> = {
  teal: { border: cwpTokens.teal, title: cwpTokens.teal, bg: 'rgba(255, 255, 255, 0.04)' },
  amber: { border: colors.warning.main, title: colors.warning.main, bg: colors.warning.light },
  violet: { border: cwpTokens.violet, title: cwpTokens.violet, bg: 'rgba(255, 255, 255, 0.04)' },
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
}: {
  blocks: ContentBlock[];
  onDownloadFile?: (fileId: string, filename: string) => void;
}) {
  if (!blocks?.length) return null;
  return (
    <Box>
      {blocks.map((block, idx) => {
        if (block.type === 'file' && block.file_id) {
          const name = block.nombre || 'fichero';
          return (
            <Chip
              key={`${block.file_id}-${idx}`}
              size="small"
              label={name}
              onClick={() => onDownloadFile?.(block.file_id!, name)}
              sx={{ mt: 0.75, mr: 0.5, cursor: onDownloadFile ? 'pointer' : 'default' }}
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
