import { Alert, Box, Chip, FormControlLabel, Switch, Typography } from '@mui/material';
import { useMemo, useState } from 'react';
import { RunThreadShell } from '../components/run/RunThreadShell';
import { type RunBusyAction } from '../components/run/runShared';
import { CorporateDialog } from '../components/ui/dialog';
import { CorporateButton } from '../components/ui';
import {
  CICLO_FIXTURES,
  applyPlaygroundApproval,
  applyPlaygroundInput,
  playgroundFileFromBrowser,
} from '../dev/cicloFixtures';
import { colors, typography, typeScale } from '../theme/designTokens';
import { RunDetail, RunFile } from '../types/runs';

const ACTOR = 'Guillem Peris';

export default function DevCiclosPage() {
  const [fixtureId, setFixtureId] = useState(CICLO_FIXTURES[0].id);
  const [run, setRun] = useState<RunDetail>(CICLO_FIXTURES[0].run);
  const [forceDrawer, setForceDrawer] = useState(false);
  const [inputValues, setInputValues] = useState<Record<string, string>>({});
  const [inputFiles, setInputFiles] = useState<Record<string, File | null>>({});
  const [approvalComment, setApprovalComment] = useState('');
  const [messageText, setMessageText] = useState('');
  const [busyAction, setBusyAction] = useState<RunBusyAction | null>(null);
  const [preview, setPreview] = useState<RunFile | null>(null);

  const meta = useMemo(() => CICLO_FIXTURES.find((item) => item.id === fixtureId), [fixtureId]);

  const loadFixture = (id: string) => {
    const next = CICLO_FIXTURES.find((item) => item.id === id);
    if (!next) return;
    setFixtureId(id);
    setRun(next.run);
    setInputValues({});
    setInputFiles({});
    setApprovalComment('');
    setMessageText('');
    setBusyAction(null);
  };

  const withBusy = (key: RunBusyAction, action: () => void) => {
    setBusyAction(key);
    window.setTimeout(() => {
      action();
      setBusyAction(null);
    }, 280);
  };

  return (
    <Box sx={{ height: '100vh', display: 'flex', flexDirection: 'column', bgcolor: colors.background.secondary }}>
      <Box
        sx={{
          px: 2.5,
          py: 1.25,
          bgcolor: colors.background.paper,
          borderBottom: `1px solid ${colors.border.subtle}`,
        }}
      >
        <Typography sx={{ fontFamily: typography.fontFamilyDisplay, fontWeight: 700, fontSize: typeScale.body }}>
          Playground de ciclos · solo local
        </Typography>
        <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mb: 1 }}>
          No llama a la API. Cambia de estado o interactúa: al subir un fichero la tarjeta se convierte en un hecho.
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center' }}>
          {CICLO_FIXTURES.map((item) => (
            <Chip
              key={item.id}
              label={item.label}
              color={item.id === fixtureId ? 'primary' : 'default'}
              variant={item.id === fixtureId ? 'filled' : 'outlined'}
              onClick={() => loadFixture(item.id)}
              sx={{ fontWeight: item.id === fixtureId ? 700 : 500 }}
            />
          ))}
          <FormControlLabel
            sx={{ ml: 1 }}
            control={<Switch size="small" checked={forceDrawer} onChange={(e) => setForceDrawer(e.target.checked)} />}
            label={<Typography sx={{ fontSize: typeScale.caption }}>Rail en drawer</Typography>}
          />
        </Box>
        {meta && (
          <Alert severity="info" sx={{ mt: 1.25, py: 0 }}>
            {meta.hint}
          </Alert>
        )}
      </Box>

      <Box sx={{ flex: 1, minHeight: 0 }}>
        <RunThreadShell
          run={run}
          forceDrawer={forceDrawer}
          actions={{
            actorLabel: ACTOR,
            busyAction,
            inputValues,
            onInputValue: (key, value) => setInputValues((prev) => ({ ...prev, [key]: value })),
            inputFiles,
            onInputFile: (key, file) => setInputFiles((prev) => ({ ...prev, [key]: file })),
            approvalComment,
            onApprovalComment: setApprovalComment,
            messageText,
            onMessageText: setMessageText,
            onSendInputs: () =>
              withBusy('inputs', () => {
                const uploaded = Object.entries(inputFiles)
                  .filter((entry): entry is [string, File] => Boolean(entry[1]))
                  .map(([key, file]) => playgroundFileFromBrowser(key, file));
                const texts: Record<string, unknown> = {};
                for (const [key, value] of Object.entries(inputValues)) {
                  if (value.trim()) texts[key] = value.trim();
                }
                if (uploaded.length === 0 && Object.keys(texts).length === 0) return;
                setRun((prev) => applyPlaygroundInput(prev, ACTOR, texts, uploaded));
                setInputFiles({});
                setInputValues({});
              }),
            onApproval: (verdict) =>
              withBusy(verdict === 'ok' ? 'approve' : 'reject', () => {
                setRun((prev) => applyPlaygroundApproval(prev, ACTOR, verdict, approvalComment.trim() || undefined));
                setApprovalComment('');
              }),
            onOpenFile: setPreview,
          }}
        />
      </Box>

      <CorporateDialog
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
        title={preview?.filename ?? 'Fichero'}
        actions={
          <CorporateButton colorVariant="cancel" onClick={() => setPreview(null)}>
            Cerrar
          </CorporateButton>
        }
      >
        <Typography sx={{ fontSize: typeScale.body }}>
          En el playground no hay blob. En producción este clic abre el preview del ciclo.
        </Typography>
        {preview && (
          <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', mt: 1 }}>
            {preview.origin === 'agente' ? 'Generado por el agente' : 'Aportado por persona'} · {preview.kind}
          </Typography>
        )}
      </CorporateDialog>
    </Box>
  );
}
