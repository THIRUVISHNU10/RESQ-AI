import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { MissionProvider } from './hooks/useMissionStore';
import { CommandLayout } from './layouts/CommandLayout';
import { AgentControlCenterPage } from './pages/AgentControlCenterPage';
import { DamageAssessmentPage } from './pages/DamageAssessmentPage';
import { GeoIntelligenceMapPage } from './pages/GeoIntelligenceMapPage';
import { MissionManagementPage } from './pages/MissionManagementPage';
import { OverviewDashboardPage } from './pages/OverviewDashboardPage';
import { ReportsAnalyticsPage } from './pages/ReportsAnalyticsPage';
import { ResourceAllocationPage } from './pages/ResourceAllocationPage';
import { RiskAnalysisPage } from './pages/RiskAnalysisPage';
import { RouteIntelligencePage } from './pages/RouteIntelligencePage';
import { SettingsPage } from './pages/SettingsPage';
import { VisionAnalysisPage } from './pages/VisionAnalysisPage';

export default function App() {
  return (
    <MissionProvider>
      <BrowserRouter>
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
      </BrowserRouter>
    </MissionProvider>
  );
}
