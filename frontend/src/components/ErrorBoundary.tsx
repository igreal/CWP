import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Box, Typography } from '@mui/material';
import { colors, typography, typeScale } from '../theme/designTokens';
import { CorporateButton } from './ui';

type Props = {
  children: ReactNode;
};

type State = {
  hasError: boolean;
};

/**
 * Frontera de error en la raíz: un fallo de render (p. ej. React #31 al pintar
 * un `detail` de FastAPI que es objeto) no debe desmontar toda la consola.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(_error: Error): State {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('ErrorBoundary', error, info.componentStack);
  }

  private handleReload = () => {
    this.setState({ hasError: false });
    window.location.reload();
  };

  render() {
    if (!this.state.hasError) return this.props.children;
    return (
      <Box
        role="alert"
        sx={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 2,
          px: 3,
          backgroundColor: colors.background.secondary,
        }}
      >
        <Typography
          sx={{
            fontFamily: typography.fontFamily,
            fontSize: typeScale.title,
            fontWeight: 700,
            color: colors.text.primary,
            textAlign: 'center',
          }}
        >
          Algo ha fallado al pintar esta pantalla
        </Typography>
        <Typography
          sx={{
            fontFamily: typography.fontFamily,
            fontSize: typeScale.body,
            color: colors.text.secondary,
            textAlign: 'center',
            maxWidth: 440,
          }}
        >
          La aplicación sigue en pie. Recarga para volver al punto en el que estabas.
        </Typography>
        <CorporateButton colorVariant="primary" onClick={this.handleReload}>
          Recargar
        </CorporateButton>
      </Box>
    );
  }
}
