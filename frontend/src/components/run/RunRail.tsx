import { Box, Typography } from '@mui/material';
import { colors, typography, typeScale } from '../../theme/designTokens';
import { RunFile } from '../../types/runs';
import { FileTypeGlyph } from './RunFileCard';
import { formatDateTime } from './runShared';
import { RunRailModel } from './runThreadModel';

export function RunRail({
  rail,
  onOpenFile,
}: {
  rail: RunRailModel;
  onOpenFile: (file: RunFile) => void;
}) {
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2.5, p: 2 }}>
      <Box>
        <Typography sx={{ fontFamily: typography.fontFamilyDisplay, fontWeight: 700, fontSize: typeScale.body, mb: 1.25 }}>
          Hitos
        </Typography>
        {rail.milestones.length === 0 && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>Aún no hay hitos.</Typography>
        )}
        {rail.milestones.map((item, index) => (
          <Box key={`${item.seq}-${item.title}`} sx={{ display: 'flex', gap: 1.25, pb: index === rail.milestones.length - 1 ? 0 : 1.5 }}>
            <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', pt: 0.35 }}>
              <Box
                sx={{
                  width: 8,
                  height: 8,
                  borderRadius: '50%',
                  bgcolor: colors.primary.main,
                  flexShrink: 0,
                }}
              />
              {index < rail.milestones.length - 1 && (
                <Box sx={{ width: 1, flex: 1, bgcolor: colors.border.subtle, mt: 0.5 }} />
              )}
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, lineHeight: 1.35 }}>{item.title}</Typography>
              <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary' }}>{formatDateTime(item.at)}</Typography>
            </Box>
          </Box>
        ))}
      </Box>

      <Box>
        <Typography sx={{ fontFamily: typography.fontFamilyDisplay, fontWeight: 700, fontSize: typeScale.body, mb: 1.25 }}>
          Del agente
        </Typography>
        {rail.products.length === 0 && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>Todavía no ha generado ficheros.</Typography>
        )}
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
          {rail.products.map((file) => (
            <Box
              key={file.id}
              component="button"
              type="button"
              onClick={() => onOpenFile(file)}
              sx={{
                display: 'flex',
                alignItems: 'center',
                gap: 1,
                p: 1,
                textAlign: 'left',
                border: `1px solid ${colors.border.subtle}`,
                borderRadius: 1.5,
                bgcolor: colors.background.paper,
                cursor: 'pointer',
                '&:hover': { borderColor: colors.primary.main, bgcolor: colors.background.secondary },
              }}
            >
              <FileTypeGlyph filename={file.filename} contentType={file.content_type} size="sm" />
              <Typography noWrap title={file.filename} sx={{ fontSize: typeScale.caption, fontWeight: 600 }}>
                {file.filename}
              </Typography>
            </Box>
          ))}
        </Box>
      </Box>
    </Box>
  );
}
