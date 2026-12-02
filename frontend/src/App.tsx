import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { LiveUpdatesProvider } from './hooks/useLiveUpdates';
import { NocLayout } from './layouts/NocLayout';
import { AlertsPage } from './pages/AlertsPage';
import { DeviceDetailPage } from './pages/DeviceDetailPage';
import { DevicesPage } from './pages/DevicesPage';
import { FaultDetectionPage } from './pages/FaultDetectionPage';
import { InterfacesPage } from './pages/InterfacesPage';
import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { PerformancePage } from './pages/PerformancePage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';
import { TopologyPage } from './pages/TopologyPage';
import { TrafficAnalysisPage } from './pages/TrafficAnalysisPage';
import { TroubleshootingPage } from './pages/TroubleshootingPage';

function AppRoutes() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-[#090D16] flex items-center justify-center text-xs text-slate-400 font-mono">
        Initializing NetPulse NOC session...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Routes>
      <Route element={<NocLayout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/topology" element={<TopologyPage />} />
        <Route path="/devices" element={<DevicesPage />} />
        <Route path="/devices/:id" element={<DeviceDetailPage />} />
        <Route path="/performance" element={<PerformancePage />} />
        <Route path="/interfaces" element={<InterfacesPage />} />
        <Route path="/traffic" element={<TrafficAnalysisPage />} />
        <Route path="/faults" element={<FaultDetectionPage />} />
        <Route path="/troubleshooting" element={<TroubleshootingPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <LiveUpdatesProvider>
          <AppRoutes />
        </LiveUpdatesProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
