import { CssBaseline, ThemeProvider } from '@mui/material';
import { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { api, getToken } from './api/client';
import AppShell from './components/AppShell';
import { AgentsPage, NewAgentPage } from './pages/AgentsPage';
import LoginPage from './pages/LoginPage';
import SetupPage from './pages/SetupPage';
import StageBoardPage from './pages/StageBoardPage';
import { AuditPage, ChatsPage, ConfigPage, DashboardPage, InboxPage } from './pages/SimplePages';
import { theme } from './theme/palette';

export default function App() {
  const [needsSetup, setNeedsSetup] = useState<boolean | null>(null);
  const [profile, setProfile] = useState<string>('user');
  const [ready, setReady] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const s = await api('/api/setup/status');
        setNeedsSetup(s.needs_setup);
        if (getToken()) {
          const me = await api('/api/me');
          setProfile(me.profile);
        }
      } catch { /* token caducado → login */ }
      setReady(true);
    })();
  }, []);

  if (!ready) return null;
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <BrowserRouter>
        <Routes>
          {needsSetup && <Route path="*" element={<SetupPage />} />}
          <Route path="/login" element={<LoginPage onLogin={setProfile} />} />
          <Route path="/app" element={getToken() ? <AppShell profile={profile} /> : <Navigate to="/login" />}>
            <Route index element={<Navigate to="inbox" replace />} />
            <Route path="inbox" element={<InboxPage />} />
            <Route path="chats" element={<ChatsPage />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="lifecycle" element={<StageBoardPage />} />
            <Route path="auditoria" element={<AuditPage />} />
            <Route path="agentes" element={<AgentsPage />} />
            <Route path="agentes/nuevo" element={<NewAgentPage profile={profile} />} />
            <Route path="config" element={<ConfigPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/app" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
}
