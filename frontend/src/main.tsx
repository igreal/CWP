import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { CssBaseline, ThemeProvider } from '@mui/material';
import App from './App';
import { ErrorBoundary } from './components/ErrorBoundary';
import { theme } from './theme';
import { installThemeMode } from './theme/themeMode';
import './index.css';

installThemeMode();

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <ErrorBoundary>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </ErrorBoundary>
    </ThemeProvider>
  </React.StrictMode>
);

(window as unknown as { __cwpBootReady?: () => void }).__cwpBootReady?.();
