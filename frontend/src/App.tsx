import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useAuthStore } from './store/authStore';
import { CommandLayout } from './layouts/CommandLayout';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/Dashboard/DashboardPage';
import { MissionsPage } from './pages/Missions/MissionsPage';
import { LiveMonitoringPage } from './pages/LiveMonitoring/LiveMonitoringPage';
import { DetectionPage } from './pages/Detection/DetectionPage';
import { AutonomyPage } from './pages/Autonomy/AutonomyPage';
import { SafetyPage } from './pages/Safety/SafetyPage';
import { AssetsPage } from './pages/Assets/AssetsPage';
import { DigitalTwinPage } from './pages/DigitalTwin/DigitalTwinPage';
import { ChangeDetectionPage } from './pages/ChangeDetection/ChangeDetectionPage';
import { ReportsPage } from './pages/Reports/ReportsPage';
import { FleetPage } from './pages/Fleet/FleetPage';
import { SimulationPage } from './pages/Simulation/SimulationPage';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token);
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <CommandLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="missions" element={<MissionsPage />} />
            <Route path="fleet/live" element={<LiveMonitoringPage />} />
            <Route path="ai/detection" element={<DetectionPage />} />
            <Route path="autonomy" element={<AutonomyPage />} />
            <Route path="safety" element={<SafetyPage />} />
            <Route path="assets" element={<AssetsPage />} />
            <Route path="digital-twin" element={<DigitalTwinPage />} />
            <Route path="analytics/change-detection" element={<ChangeDetectionPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="fleet" element={<FleetPage />} />
            <Route path="simulation" element={<SimulationPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
