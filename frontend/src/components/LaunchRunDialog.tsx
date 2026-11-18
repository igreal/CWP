import { Alert, Box, FormControlLabel, Switch, TextField, Typography } from '@mui/material';
import { useState } from 'react';
import { apiService } from '../services/api';
import { ConsultableAgent } from '../types/inbox';
import { RunDetail } from '../types/runs';
import { colors, typeScale } from '../theme/designTokens';
import { growingMultilineFieldSx } from '../theme/interactiveControls';
import { errorMessage } from '../utils/errorMessage';
import { CorporateButton } from './ui';
import { CorporateDialog, DialogSection } from './ui/dialog';

interface LaunchRunDialogProps {
  agent: ConsultableAgent | null;
  open: boolean;
  onClose: () => void;
  onLaunched: (run: RunDetail) => void;
}

/** Diálogo de lanzamiento: indicación opcional y elección explícita de modo. */
export function LaunchRunDialog({ agent, open, onClose, onLaunched }: LaunchRunDialogProps) {
  const [message, setMessage] = useState('');
  const [dryRun, setDryRun] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const reset = () => {
    setMessage('');
    setDryRun(false);
    setError('');
  };

  const handleClose = () => {
    if (busy) return;
    reset();
    onClose();
  };

  const handleLaunch = async () => {
    if (!agent) return;
    setBusy(true);
    setError('');
    try {
      const run = await apiService.launchRun(agent.slug, {
        message: message.trim() || undefined,
        dryRun,
      });
      reset();
      onLaunched(run);
    } catch (err: unknown) {
      setError(errorMessage(err, 'No se pudo lanzar el ciclo.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <CorporateDialog
      open={open}
      onClose={handleClose}
      maxWidth="sm"
      title={`Lanzar ciclo · ${agent?.icon ?? ''} ${agent?.name ?? ''}`.trim()}
      actions={
        <>
          <CorporateButton colorVariant="cancel" onClick={handleClose} disabled={busy}>
            Cancelar
          </CorporateButton>
          <CorporateButton
            colorVariant={dryRun ? 'primary' : 'warningFilled'}
            onClick={handleLaunch}
            loading={busy}
          >
            {dryRun ? 'Lanzar en modo prueba' : 'Lanzar en modo real'}
          </CorporateButton>
        </>
      }
    >
      {error && (
        <Alert severity="error">{error}</Alert>
      )}
      <DialogSection
        title="Indicación (opcional)"
        subtitle="Si no escribes nada, el agente arranca con su misión. Si necesita un fichero, te lo pedirá en el ciclo."
      >
        <TextField
          fullWidth
          multiline
          minRows={2}
          maxRows={5}
          placeholder="Indicación para el agente"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          sx={growingMultilineFieldSx(10)}
        />
      </DialogSection>
      <DialogSection
        title="Modo de ejecución"
        subtitle="Hay que elegirlo. El modo real ejecuta las tools con efecto externo."
      >
        <FormControlLabel
          control={<Switch checked={dryRun} onChange={(_, v) => setDryRun(v)} />}
          label={
            <Box>
              <Typography sx={{ fontSize: typeScale.body, fontWeight: 500 }}>Modo prueba (en seco)</Typography>
              <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary }}>
                Las tools con efecto externo no se ejecutan de verdad: devuelven una respuesta simulada
                y quedan marcadas en la traza.
              </Typography>
            </Box>
          }
          sx={{ alignItems: 'flex-start', ml: 0, '& .MuiSwitch-root': { mt: -0.25 } }}
        />
      </DialogSection>
    </CorporateDialog>
  );
}
