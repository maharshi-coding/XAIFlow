import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router-dom';
import { AppShell } from './layouts/AppShell';
import { Empty, Loading } from './components/ui';

const Overview = lazy(() => import('./pages/Overview'));
const Projects = lazy(() => import('./pages/Projects'));
const Datasets = lazy(() => import('./pages/Datasets'));
const Pipelines = lazy(() => import('./pages/Pipelines'));
const Experiments = lazy(() => import('./pages/Experiments'));
const ExperimentDetail = lazy(() => import('./pages/ExperimentDetail'));
const Explainability = lazy(() => import('./pages/Explainability'));
const Models = lazy(() => import('./pages/Models'));
const Deployments = lazy(() => import('./pages/Deployments'));
const Monitoring = lazy(() => import('./pages/Monitoring'));
const Alerts = lazy(() => import('./pages/Alerts'));
const Backups = lazy(() => import('./pages/Backups'));
const Settings = lazy(() => import('./pages/Settings'));
const ModelDetail = lazy(() =>
  import('./pages/Models').then((module) => ({ default: module.ModelDetail })),
);
const NetOverview = lazy(() => import('./pages/net/NetOverview'));
const Captures = lazy(() => import('./pages/net/Captures'));
const PacketInspector = lazy(() => import('./pages/net/PacketInspector'));
const ProtocolAnalyzer = lazy(() => import('./pages/net/ProtocolAnalyzer'));
const NetStudio = lazy(() => import('./pages/net/NetStudio'));
const Topologies = lazy(() => import('./pages/net/Topologies'));
const Subnetting = lazy(() => import('./pages/net/Subnetting'));
const ExperimentLab = lazy(() => import('./pages/net/ExperimentLab'));
const NetIntelligence = lazy(() => import('./pages/net/NetIntelligence'));
const NetReports = lazy(() => import('./pages/net/NetReports'));
const DcnLab = lazy(() => import('./pages/net/DcnLab'));
const ReliableTransmission = lazy(() => import('./pages/net/ReliableTransmission'));
const LiveMonitoring = lazy(() => import('./pages/net/LiveMonitoring'));

export default function App() {
  return (
    <Suspense fallback={<Loading label="Opening workspace" />}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Overview />} />
          <Route path="projects" element={<Projects />} />
          <Route path="datasets" element={<Datasets />} />
          <Route path="pipelines" element={<Pipelines />} />
          <Route path="experiments" element={<Experiments />} />
          <Route path="experiments/:id" element={<ExperimentDetail />} />
          <Route path="explainability" element={<Explainability />} />
          <Route path="models" element={<Models />} />
          <Route path="models/:id" element={<ModelDetail />} />
          <Route path="deployments" element={<Deployments />} />
          <Route path="monitoring" element={<Monitoring />} />
          <Route path="alerts" element={<Alerts />} />
          <Route path="backups" element={<Backups />} />
          <Route path="settings" element={<Settings />} />
          <Route path="net" element={<NetOverview />} />
          <Route path="net/captures" element={<Captures />} />
          <Route path="net/inspector" element={<PacketInspector />} />
          <Route path="net/protocols" element={<ProtocolAnalyzer />} />
          <Route path="net/studio" element={<NetStudio />} />
          <Route path="net/topologies" element={<Topologies />} />
          <Route path="net/subnetting" element={<Subnetting />} />
          <Route path="net/lab" element={<ExperimentLab />} />
          <Route path="net/dcn" element={<DcnLab />} />
          <Route path="net/reliable" element={<ReliableTransmission />} />
          <Route path="net/monitoring" element={<LiveMonitoring />} />
          <Route path="net/intelligence" element={<NetIntelligence />} />
          <Route path="net/reports" element={<NetReports />} />
          <Route
            path="*"
            element={
              <Empty
                title="Page not found"
                description="Choose a workspace section from the navigation."
              />
            }
          />
        </Route>
      </Routes>
    </Suspense>
  );
}
