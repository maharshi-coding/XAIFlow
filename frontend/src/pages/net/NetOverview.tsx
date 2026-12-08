import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  Database,
  FlaskConical,
  Network,
  Radar,
  ScanLine,
  Waypoints,
} from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { api, scoped } from '../../services/api';
import type { Capabilities, NetCapture, NetExperiment, Topology } from '../../types/domain';
import { Card, Empty, Metric, PageHeader } from '../../components/ui';

function CapabilityPill({ label, ok, note }: { label: string; ok: boolean; note?: string }) {
  return (
    <div className={`capability-pill ${ok ? 'cap-ok' : 'cap-off'}`} title={note}>
      <span className="cap-dot" />
      <div>
        <strong>{label}</strong>
        <small>{ok ? 'Available' : 'Unavailable'}</small>
      </div>
    </div>
  );
}

export default function NetOverview() {
  const workspace = useWorkspace();
  const capabilities = useQuery({ queryKey: ['net-caps'], queryFn: () => api<Capabilities>('/net/capabilities') });
  const captures = useQuery({
    queryKey: ['net-captures', workspace.projectId],
    queryFn: () => api<NetCapture[]>(scoped('/net/captures', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const experiments = useQuery({
    queryKey: ['net-experiments', workspace.projectId],
    queryFn: () => api<NetExperiment[]>(scoped('/net/experiments', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const topologies = useQuery({
    queryKey: ['net-topologies', workspace.projectId],
    queryFn: () => api<Topology[]>(scoped('/net/topologies', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const caps = capabilities.data?.capabilities ?? {};

  const shortcuts = [
    { to: '/net/captures', icon: Database, label: 'Captures', desc: 'Import pcap or generate traffic' },
    { to: '/net/inspector', icon: ScanLine, label: 'Packet Inspector', desc: 'Decode every protocol layer' },
    { to: '/net/protocols', icon: Radar, label: 'Protocol Analyzer', desc: 'Flows, metrics, provenance' },
    { to: '/net/topologies', icon: Waypoints, label: 'Topologies', desc: 'Design, validate, route' },
    { to: '/net/lab', icon: FlaskConical, label: 'Experiment Lab', desc: 'TCP/UDP real measurements' },
    { to: '/net/intelligence', icon: Network, label: 'Network Intelligence', desc: 'ML + explainability' },
  ];

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Network intelligence overview"
        description="Visual, explainable network communication analysis, experimentation and diagnostics."
      />
      {!workspace.projectId && (
        <Card>
          <Empty
            title="Select a project"
            description="Choose or create a project in the sidebar. Captures, topologies and experiments are stored per project."
          />
        </Card>
      )}
      <div className="metric-grid">
        <Metric label="Captures" value={captures.data?.length ?? 0} icon={<Database size={16} />} />
        <Metric label="Experiments" value={experiments.data?.length ?? 0} icon={<FlaskConical size={16} />} />
        <Metric label="Topologies" value={topologies.data?.length ?? 0} icon={<Waypoints size={16} />} />
        <Metric
          label="Packets decoded"
          value={(captures.data ?? []).reduce((total, capture) => total + capture.packet_count, 0)}
          icon={<Activity size={16} />}
        />
      </div>
      <Card title="Environment capabilities" subtitle="Detected on this host — offline analysis always works.">
        <div className="capability-grid">
          <CapabilityPill label="Software emulator" ok={caps.software_emulator?.available ?? true} note={caps.software_emulator?.note} />
          <CapabilityPill label="Linux netem/iperf3" ok={caps.linux_netem?.available ?? false} note={caps.linux_netem?.note} />
          <CapabilityPill label="WSL2" ok={caps.wsl?.available ?? false} note={caps.wsl?.distro ?? undefined} />
          <CapabilityPill label="Docker" ok={caps.docker?.available ?? false} />
          <CapabilityPill label="Live capture" ok={caps.live_capture?.available ?? false} note={caps.live_capture?.note} />
          <CapabilityPill label="PDF reports" ok={caps.pdf_reports?.available ?? false} />
        </div>
      </Card>
      <Card title="Workspace" subtitle="Jump into any part of the network workflow.">
        <div className="shortcut-grid">
          {shortcuts.map((shortcut) => (
            <Link key={shortcut.to} to={shortcut.to} className="shortcut-card">
              <span className="shortcut-icon">
                <shortcut.icon size={20} aria-hidden="true" />
              </span>
              <strong>{shortcut.label}</strong>
              <small>{shortcut.desc}</small>
            </Link>
          ))}
        </div>
      </Card>
      {!!experiments.data?.length && (
        <Card title="Recent experiments">
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Protocol</th>
                  <th>Throughput (mean)</th>
                  <th>Trials</th>
                </tr>
              </thead>
              <tbody>
                {experiments.data.slice(0, 6).map((exp) => (
                  <tr key={exp.id}>
                    <td>{exp.name}</td>
                    <td>{exp.protocol.toUpperCase()}</td>
                    <td className="mono">
                      {exp.statistics.throughput_mbps ? `${exp.statistics.throughput_mbps.mean} Mbit/s` : '—'}
                    </td>
                    <td className="mono">{exp.trials.length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </>
  );
}
