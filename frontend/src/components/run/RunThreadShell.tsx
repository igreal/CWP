import FolderOpenOutlinedIcon from '@mui/icons-material/FolderOpenOutlined';
import { Badge, Box, Drawer, IconButton, Tooltip } from '@mui/material';
import { useState, type ReactNode } from 'react';
import { colors } from '../../theme/designTokens';
import { RunDetail } from '../../types/runs';
import { RunIdentityHeader } from './RunIdentityHeader';
import { RunRail } from './RunRail';
import { RunThread, RunThreadActions } from './RunThread';
import { RUN_STATUS_LABEL } from './runShared';
import { buildRunRail } from './runThreadModel';

export function RunThreadShell({
  run,
  actions,
  layout = 'expediente',
  onClose,
  onFullscreen,
  onDownloadTrace,
  forceDrawer = false,
  footer,
}: {
  run: RunDetail;
  actions: RunThreadActions;
  layout?: 'drawer' | 'expediente';
  onClose?: () => void;
  onFullscreen?: () => void;
  onDownloadTrace?: () => void;
  forceDrawer?: boolean;
  footer?: ReactNode;
}) {
  const rail = buildRunRail(run, actions.overlay);
  const badge = rail.milestones.length + rail.products.length;
  const [open, setOpen] = useState(false);
  const status = RUN_STATUS_LABEL[run.status] ?? { label: run.status, color: 'default' as const };
  const compactRail = forceDrawer || layout === 'drawer';

  const railButton = (
    <Tooltip title="Hitos y ficheros del agente">
      <IconButton
        onClick={() => setOpen(true)}
        size="small"
        aria-label="Abrir hitos y ficheros"
        sx={{
          display: compactRail ? 'inline-flex' : { xs: 'inline-flex', md: 'none' },
        }}
      >
        <Badge badgeContent={badge} color="primary">
          <FolderOpenOutlinedIcon fontSize="small" />
        </Badge>
      </IconButton>
    </Tooltip>
  );

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0, bgcolor: colors.background.secondary }}>
      <RunIdentityHeader
        run={run}
        status={status}
        variant={layout}
        onClose={onClose}
        onFullscreen={onFullscreen}
        onDownloadTrace={onDownloadTrace}
        extraActions={railButton}
      />

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: compactRail ? '1fr' : { xs: '1fr', md: 'minmax(0, 1fr) 300px' },
        }}
      >
        <RunThread run={run} actions={actions} />
        <Box
          sx={{
            display: compactRail ? 'none' : { xs: 'none', md: 'block' },
            borderLeft: `1px solid ${colors.border.subtle}`,
            bgcolor: colors.background.paper,
            overflowY: 'auto',
          }}
        >
          <RunRail rail={rail} onOpenFile={actions.onOpenFile} />
        </Box>
      </Box>

      {footer}

      <Drawer anchor="right" open={open} onClose={() => setOpen(false)}>
        <Box sx={{ width: { xs: 300, sm: 340 }, height: '100%', bgcolor: colors.background.paper }}>
          <RunRail rail={rail} onOpenFile={actions.onOpenFile} />
        </Box>
      </Drawer>
    </Box>
  );
}
