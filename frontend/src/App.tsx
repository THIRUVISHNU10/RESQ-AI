import { Suspense, lazy } from 'react';
import { MotionConfig } from 'framer-motion';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { MissionProvider } from './hooks/useMissionStore';
import { CommandLayout } from './layouts/CommandLayout';

const OverviewDashboardPage = lazy(() =>
  import('./pages/OverviewDashboardPage').then((m) => ({ default: m.OverviewDashboardPage }))
);
const MissionManagementPage = lazy(() =>
  import('./pages/MissionManagementPage').then((m) => ({ default: m.MissionManagementPage }))
);
const VisionAnalysisPage = lazy(() =>
  import('./pages/VisionAnalysisPage').then((m) => ({ default: m.VisionAnalysisPage }))
);
const DamageAssessmentPage = lazy(() =>
  import('./pages/DamageAssessmentPage').then((m) => ({ default: m.DamageAssessmentPage }))
);
const GeoIntelligenceMapPage = lazy(() =>
  import('./pages/GeoIntelligenceMapPage').then((m) => ({ default: m.GeoIntelligenceMapPage }))
);
const AgentControlCenterPage = lazy(() =>
  import('./pages/AgentControlCenterPage').then((m) => ({ default: m.AgentControlCenterPage }))
);
const RiskAnalysisPage = lazy(() =>
  import('./pages/RiskAnalysisPage').then((m) => ({ default: m.RiskAnalysisPage }))
);
const RouteIntelligencePage = lazy(() =>
  import('./pages/RouteIntelligencePage').then((m) => ({ default: m.RouteIntelligencePage }))
);
const ResourceAllocationPage = lazy(() =>
  import('./pages/ResourceAllocationPage').then((m) => ({ default: m.ResourceAllocationPage }))
);
const ReportsAnalyticsPage = lazy(() =>
  import('./pages/ReportsAnalyticsPage').then((m) => ({ default: m.ReportsAnalyticsPage }))
);
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage }))
);

function RouteLoadingFallback() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex min-h-[280px] items-center justify-center font-mono text-xs uppercase tracking-widest text-cyan-300"
    >
      Loading tactical module...
    </div>
  );
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <MissionProvider>
        <BrowserRouter>
          <Suspense fallback={<RouteLoadingFallback />}>
            <Routes>
              <Route path="/" element={<CommandLayout />}>
                <Route index element={<OverviewDashboardPage />} />
                <Route path="missions" element={<MissionManagementPage />} />
                <Route path="vision" element={<VisionAnalysisPage />} />
                <Route path="damage" element={<DamageAssessmentPage />} />
                <Route path="map" element={<GeoIntelligenceMapPage />} />
                <Route path="agents" element={<AgentControlCenterPage />} />
                <Route path="risk" element={<RiskAnalysisPage />} />
                <Route path="routes" element={<RouteIntelligencePage />} />
                <Route path="resources" element={<ResourceAllocationPage />} />
                <Route path="reports" element={<ReportsAnalyticsPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </MissionProvider>
    </MotionConfig>
  );
}
