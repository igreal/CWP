import { Box, Link, Typography } from '@mui/material';
import { colors, kirilTokens, typeScale } from '../../theme/designTokens';
import { parseKnowledgeMarkdown, safeMarkdownHref, type MdInline } from './knowledgeMdParse';

function Inlines({ parts }: { parts: MdInline[] }) {
  return (
    <>
      {parts.map((part, i) => {
        const key = `${part.kind}-${i}`;
        if (part.kind === 'bold') {
          return (
            <Box component="strong" key={key} sx={{ fontWeight: 700 }}>
              {part.text}
            </Box>
          );
        }
        if (part.kind === 'italic') {
          return (
            <Box component="em" key={key} sx={{ fontStyle: 'italic' }}>
              {part.text}
            </Box>
          );
        }
        if (part.kind === 'code') {
          return (
            <Box
              component="code"
              key={key}
              sx={{
                fontFamily: 'monospace',
                fontSize: '0.9em',
                bgcolor: colors.background.secondary,
                px: 0.5,
                borderRadius: 0.5,
              }}
            >
              {part.text}
            </Box>
          );
        }
        if (part.kind === 'link') {
          const href = safeMarkdownHref(part.href);
          if (!href) return <span key={key}>{part.text}</span>;
          const external = /^https?:\/\//i.test(href);
          return (
            <Link
              key={key}
              href={href}
              target={external ? '_blank' : undefined}
              rel={external ? 'noopener noreferrer' : undefined}
              underline="hover"
              sx={{ color: colors.link.main, fontWeight: 600 }}
            >
              {part.text}
            </Link>
          );
        }
        return <span key={key}>{part.text}</span>;
      })}
    </>
  );
}

const documentHeadingSx = {
  1: { fontSize: typeScale.page, fontWeight: 700, mt: 0, mb: 1.5, color: colors.ink.main },
  2: { fontSize: typeScale.subtitle, fontWeight: 700, mt: 2.5, mb: 1, color: colors.ink.main },
  3: { fontSize: typeScale.body, fontWeight: 700, mt: 2, mb: 0.75, color: colors.ink.soft },
} as const;

const bubbleHeadingSx = {
  1: { fontSize: typeScale.subtitle, fontWeight: 700, mt: 1.1, mb: 0.5, color: 'inherit' },
  2: { fontSize: typeScale.body, fontWeight: 700, mt: 1.1, mb: 0.5, color: 'inherit' },
  3: { fontSize: typeScale.body, fontWeight: 700, mt: 1.1, mb: 0.5, color: 'inherit' },
} as const;

export function KnowledgeMarkdown({
  source,
  variant = 'document',
}: {
  source: string;
  variant?: 'document' | 'bubble';
}) {
  const blocks = parseKnowledgeMarkdown(source || '');
  const bubble = variant === 'bubble';
  if (!blocks.length) {
    if (bubble) return null;
    return (
      <Typography sx={{ fontSize: typeScale.body, color: colors.text.secondary }}>(vacío)</Typography>
    );
  }

  const headingSx = bubble ? bubbleHeadingSx : documentHeadingSx;
  const bodySize = bubble ? 13.5 : 14;
  const blockGap = bubble ? 0.75 : 1.25;

  return (
    <Box
      sx={{
        fontSize: bodySize,
        lineHeight: bubble ? 1.55 : 1.6,
        color: bubble ? 'inherit' : kirilTokens.slate,
        '& > :first-of-type': { mt: 0 },
        ...(bubble ? { '& > :last-child': { mb: 0 } } : {}),
      }}
    >
      {blocks.map((block, idx) => {
        const key = `${block.type}-${idx}`;
        if (block.type === 'h') {
          const variant = block.level === 1 ? 'h1' : block.level === 2 ? 'h2' : 'h3';
          return (
            <Typography key={key} component={variant} sx={headingSx[block.level]}>
              <Inlines parts={block.inlines} />
            </Typography>
          );
        }
        if (block.type === 'p') {
          return (
            <Typography key={key} sx={{ fontSize: bodySize, mb: blockGap }}>
              <Inlines parts={block.inlines} />
            </Typography>
          );
        }
        if (block.type === 'quote') {
          return (
            <Box
              key={key}
              sx={{
                borderLeft: `3px solid ${colors.accent.main}`,
                pl: 1.5,
                py: 0.25,
                mb: 1.5,
                color: colors.text.secondary,
                fontStyle: 'italic',
              }}
            >
              <Inlines parts={block.inlines} />
            </Box>
          );
        }
        if (block.type === 'ul' || block.type === 'ol') {
          return (
            <Box
              key={key}
              component={block.type === 'ul' ? 'ul' : 'ol'}
              sx={{ m: 0, mb: bubble ? 0.75 : 1.5, pl: 2.5 }}
            >
              {block.items.map((item, j) => (
                <Box component="li" key={`${key}-${j}`} sx={{ mb: 0.4 }}>
                  <Inlines parts={item} />
                </Box>
              ))}
            </Box>
          );
        }
        if (block.type === 'code') {
          return (
            <Box
              key={key}
              component="pre"
              sx={{
                m: 0,
                mb: 1.5,
                p: 1.25,
                overflow: 'auto',
                bgcolor: colors.background.secondary,
                borderRadius: 1,
                border: `1px solid ${colors.border.subtle}`,
                fontSize: typeScale.caption,
                fontFamily: 'monospace',
              }}
            >
              {block.text}
            </Box>
          );
        }
        if (block.type === 'hr') {
          return (
            <Box
              key={key}
              component="hr"
              sx={{ border: 0, borderTop: `1px solid ${colors.border.subtle}`, my: 2 }}
            />
          );
        }
        return (
          <Box
            key={key}
            sx={{
              overflowX: 'auto',
              mb: 1.75,
              border: `1px solid ${colors.border.subtle}`,
              borderRadius: 1,
            }}
          >
            <Box
              component="table"
              sx={{
                width: '100%',
                borderCollapse: 'collapse',
                fontSize: typeScale.body,
              }}
            >
              <Box component="thead">
                <Box component="tr">
                  {block.headers.map((cell, j) => (
                    <Box
                      component="th"
                      key={`${key}-h-${j}`}
                      sx={{
                        textAlign: 'left',
                        px: 1.25,
                        py: 0.75,
                        fontWeight: 700,
                        bgcolor: colors.background.secondary,
                        borderBottom: `1px solid ${colors.border.subtle}`,
                        verticalAlign: 'top',
                      }}
                    >
                      <Inlines parts={cell} />
                    </Box>
                  ))}
                </Box>
              </Box>
              <Box component="tbody">
                {block.rows.map((row, r) => (
                  <Box component="tr" key={`${key}-r-${r}`}>
                    {row.map((cell, c) => (
                      <Box
                        component="td"
                        key={`${key}-c-${r}-${c}`}
                        sx={{
                          px: 1.25,
                          py: 0.7,
                          borderTop: `1px solid ${colors.border.subtle}`,
                          verticalAlign: 'top',
                        }}
                      >
                        <Inlines parts={cell} />
                      </Box>
                    ))}
                  </Box>
                ))}
              </Box>
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}
