import React from 'react';
import { Navigate, Route, Routes, useParams } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { WorkspaceProvider } from './contexts/WorkspaceContext';
import { AuthGuard } from './components/AuthGuard';
import { ConsolaLayout } from './components/ConsolaLayout';
import { LoginPage } from './pages/LoginPage';
import { RecoverPasswordPage } from './pages/RecoverPasswordPage';
import { SetupAdminPage } from './pages/SetupAdminPage';
import { AltaPage } from './pages/AltaPage';
import { platformApi } from './services/platformApi';
import { useAuth } from './contexts/AuthContext';

// Cada página de la consola viaja en su propio chunk: el bundle inicial solo carga
// el shell y la página visitada.
function lazyPage<T, K extends keyof T>(factory: () => Promise<T>, name: K) {
  return React.lazy(async () => ({ default: (await factory())[name] as unknown as React.ComponentType }));
}

const GeneradorPage = lazyPage(() => import('./pages/GeneradorPage'), 'GeneradorPage');
const AgentesPage = lazyPage(() => import('./pages/AgentesPage'), 'AgentesPage');
const CapacidadesPage = lazyPage(() => import('./pages/CapacidadesPage'), 'CapacidadesPage');
const ConocimientoPage = lazyPage(() => import('./pages/ConocimientoPage'), 'ConocimientoPage');
const DashboardPage = lazyPage(() => import('./pages/DashboardPage'), 'DashboardPage');
const CicloVidaPage = lazyPage(() => import('./pages/CicloVidaPage'), 'CicloVidaPage');
const GobiernoPage = lazyPage(() => import('./pages/GobiernoPage'), 'GobiernoPage');
const InboxPage = lazyPage(() => import('./pages/InboxPage'), 'InboxPage');
const ChatsPage = lazyPage(() => import('./pages/ChatsPage'), 'ChatsPage');
const DepartmentAppsPage = lazyPage(() => import('./pages/DepartmentAppsPage'), 'DepartmentAppsPage');
const RunPage = lazyPage(() => import('./pages/RunPage'), 'RunPage');
const McpsPage = lazyPage(() => import('./pages/McpsPage'), 'McpsPage');
const UsuariosPage = lazyPage(() => import('./pages/UsuariosPage'), 'UsuariosPage');
const AuditoriaPage = lazyPage(() => import('./pages/AuditoriaPage'), 'AuditoriaPage');
const MensajeriaPage = lazyPage(() => import('./pages/MensajeriaPage'), 'MensajeriaPage');
const ConfigPage = lazyPage(() => import('./pages/ConfigPage'), 'ConfigPage');
const OrganigramaPage = lazyPage(() => import('./pages/OrganigramaPage'), 'OrganigramaPage');
const ProcesosPage = lazyPage(() => import('./pages/ProcesosPage'), 'ProcesosPage');
const EmpresaPage = lazyPage(() => import('./pages/EmpresaPage'), 'EmpresaPage');
const PlataformaPage = lazyPage(() => import('./pages/PlataformaPage'), 'PlataformaPage');
const ProgramadasPage = lazyPage(() => import('./pages/ProgramadasPage'), 'ProgramadasPage');
const ExpedientesPage = lazyPage(() => import('./pages/ExpedientesPage'), 'ExpedientesPage');
const DescubrimientoPage = lazyPage(() => import('./pages/DescubrimientoPage'), 'DescubrimientoPage');
const TransformacionPage = lazyPage(() => import('./pages/TransformacionPage'), 'TransformacionPage');
const DepartamentosPage = lazyPage(() => import('./pages/DepartamentosPage'), 'DepartamentosPage');
const ConstelacionPage = lazyPage(() => import('./pages/ConstelacionPage'), 'ConstelacionPage');
const MisDocumentosPage = lazyPage(() => import('./pages/MisDocumentosPage'), 'MisDocumentosPage');
const SalasPage = lazyPage(() => import('./pages/SalasPage'), 'SalasPage');
const SalaPage = lazyPage(() => import('./pages/SalaPage'), 'SalaPage');
const TicketsPage = lazyPage(() => import('./pages/TicketsPage'), 'TicketsPage');

const DevCiclosPage = import.meta.env.DEV
  ? React.lazy(() => import('./pages/DevCiclosPage'))
  : null;

function DefaultRedirect() {
  const { access, isLoading } = useAuth();
  if (isLoading) return null;
  const first = access?.tabs_permitidas[0] || 'inbox';
  return <Navigate to={`/app/${first}`} replace />;
}

/** Dominio raíz de la plataforma → web pública de alta; subdominio de empresa → consola. */
function RootRedirect() {
  const [target, setTarget] = React.useState<string | null>(null);
  React.useEffect(() => {
    let alive = true;
    platformApi
      .info()
      .then((info) => {
        const host = window.location.hostname.toLowerCase();
        const base = (info.base_domain || '').toLowerCase().split(':')[0];
        const isRoot = Boolean(base) && (host === base || host === `www.${base}`);
        if (alive) setTarget(isRoot ? '/alta' : '/app');
      })
      .catch(() => alive && setTarget('/app'));
    return () => {
      alive = false;
    };
  }, []);
  if (!target) return null;
  return <Navigate to={target} replace />;
}

/** Compat: los enlaces antiguos /app/inbox/chats/:id apuntan ahora a /app/chats/:id. */
function ChatRedirect() {
  const { chatId } = useParams<{ chatId: string }>();
  return <Navigate to={`/app/chats/${chatId ?? ''}`} replace />;
}

function TabGuard({ tab, children }: { tab: string; children: React.ReactNode }) {
  const { canViewTab, isLoading } = useAuth();
  if (isLoading) return null;
  if (!canViewTab(tab)) return <Navigate to="/app" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <AuthProvider>
      <WorkspaceProvider>
      <Routes>
        {DevCiclosPage && (
          <Route
            path="/dev/ciclos"
            element={
              <React.Suspense fallback={null}>
                <DevCiclosPage />
              </React.Suspense>
            }
          />
        )}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/alta" element={<AltaPage />} />
        <Route path="/setup" element={<SetupAdminPage />} />
        <Route path="/recuperar-password" element={<RecoverPasswordPage />} />
        <Route path="/" element={<RootRedirect />} />
        <Route element={<AuthGuard />}>
          <Route path="/app" element={<ConsolaLayout />}>
            <Route index element={<DefaultRedirect />} />
            <Route path="inbox" element={<TabGuard tab="inbox"><InboxPage /></TabGuard>} />
            <Route path="constelacion" element={<TabGuard tab="constelacion"><ConstelacionPage /></TabGuard>} />
            <Route path="documentos" element={<TabGuard tab="documentos"><MisDocumentosPage /></TabGuard>} />
            <Route path="inbox/runs/:runId" element={<TabGuard tab="inbox"><RunPage /></TabGuard>} />
            <Route path="inbox/chats/:chatId" element={<ChatRedirect />} />
            <Route path="chats" element={<TabGuard tab="inbox"><ChatsPage /></TabGuard>} />
            <Route path="chats/:chatId" element={<TabGuard tab="inbox"><ChatsPage /></TabGuard>} />
            <Route path="salas" element={<TabGuard tab="inbox"><SalasPage /></TabGuard>} />
            <Route path="salas/:salaId" element={<TabGuard tab="inbox"><SalaPage /></TabGuard>} />
            <Route path="apps" element={<TabGuard tab="inbox"><DepartmentAppsPage /></TabGuard>} />
            <Route path="expedientes" element={<TabGuard tab="inbox"><ExpedientesPage /></TabGuard>} />
            <Route path="expedientes/:caseId" element={<TabGuard tab="inbox"><ExpedientesPage /></TabGuard>} />
            <Route path="tickets" element={<TabGuard tab="tickets"><TicketsPage /></TabGuard>} />
            <Route path="tickets/:ticketId" element={<TabGuard tab="tickets"><TicketsPage /></TabGuard>} />
            <Route path="organigrama" element={<TabGuard tab="organigrama"><OrganigramaPage /></TabGuard>} />
            <Route path="procesos" element={<TabGuard tab="procesos"><ProcesosPage /></TabGuard>} />
            <Route path="procesos/:processId" element={<TabGuard tab="procesos"><ProcesosPage /></TabGuard>} />
            <Route path="descubrimiento" element={<TabGuard tab="descubrimiento"><DescubrimientoPage /></TabGuard>} />
            <Route path="descubrimiento/:campaignId" element={<TabGuard tab="descubrimiento"><DescubrimientoPage /></TabGuard>} />
            <Route path="transformacion" element={<TabGuard tab="transformacion"><TransformacionPage /></TabGuard>} />
            <Route path="transformacion/:proposalId" element={<TabGuard tab="transformacion"><TransformacionPage /></TabGuard>} />
            <Route path="dashboard" element={<TabGuard tab="dashboard"><DashboardPage /></TabGuard>} />
            <Route path="ciclo-vida" element={<TabGuard tab="ciclo-vida"><CicloVidaPage /></TabGuard>} />
            <Route path="auditoria" element={<TabGuard tab="auditoria"><AuditoriaPage /></TabGuard>} />
            <Route path="mensajeria" element={<TabGuard tab="mensajeria"><MensajeriaPage /></TabGuard>} />
            <Route path="programadas" element={<TabGuard tab="agentes"><ProgramadasPage /></TabGuard>} />
            <Route path="generador" element={<TabGuard tab="agentes"><GeneradorPage /></TabGuard>} />
            <Route path="agentes" element={<TabGuard tab="agentes"><AgentesPage /></TabGuard>} />
            <Route path="capacidades" element={<TabGuard tab="capacidades"><CapacidadesPage /></TabGuard>} />
            <Route path="mcps" element={<TabGuard tab="mcps"><McpsPage /></TabGuard>} />
            <Route path="conocimiento" element={<TabGuard tab="conocimiento"><ConocimientoPage /></TabGuard>} />
            <Route path="usuarios" element={<TabGuard tab="usuarios"><UsuariosPage /></TabGuard>} />
            <Route path="gobierno" element={<TabGuard tab="gobierno"><GobiernoPage /></TabGuard>} />
            <Route path="config" element={<TabGuard tab="config"><ConfigPage /></TabGuard>} />
            <Route path="empresa" element={<TabGuard tab="config"><EmpresaPage /></TabGuard>} />
            <Route path="plataforma" element={<PlataformaPage />} />
            <Route path="departamentos" element={<DepartamentosPage />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/app" replace />} />
      </Routes>
      </WorkspaceProvider>
    </AuthProvider>
  );
}
