import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useWorkspace } from '../../hooks/useWorkspace';
import { api, scoped } from '../../services/api';
import type { FlowResponse, NetCapture, PacketPage, PerformanceReport } from '../../types/domain';
import { Card, Empty, Loading, Metric, PageHeader } from '../../components/ui';
import { DistributionChart, Timeseries } from '../../components/charts';
import { EvidenceTable } from '../../features/net/evidence';

export default function ProtocolAnalyzer() {
  const workspace = useWorkspace();
  const [params, setParams] = useSearchParams();
  const captureId = params.get('capture') ?? '';
  const captures = useQuery({
    queryKey: ['net-captures', workspace.projectId],
    queryFn: () => api<NetCapture[]>(scoped('/net/captures', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const summary = useQuery({
    queryKey: ['net-packets-head', captureId],
    queryFn: () => api<PacketPage>(`/net/captures/${captureId}/packets?offset=0&limit=1`),
    enabled: !!captureId,
  });
  const flows = useQuery({
    queryKey: ['net-flows', captureId],
    queryFn: () => api<FlowResponse>(`/net/captures/${captureId}/flows`),
    enabled: !!captureId,
  });
  const performance = useQuery({
    queryKey: ['net-performance', captureId],
    queryFn: () => api<PerformanceReport>(`/net/captures/${captureId}/performance`),
    enabled: !!captureId,
  });

  const dist = summary.data?.summary.protocol_distribution ?? {};
  const distData = Object.entries(dist).map(([label, count]) => ({ label, count }));
  const timeline = (performance.data?.throughput_timeline ?? []).map((point) => ({
    label: point.t.toFixed(1),
    mbps: Number((point.bits_per_second / 1_000_000).toFixed(3)),
  }));

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Protocol Analyzer"
        description="Protocol distribution, conversations, extracted flows and deterministic performance metrics."
      />
      <Card>
        <label className="inline-field">
          <span>Capture</span>
          <select value={captureId} onChange={(event) => setParams(event.target.value ? { capture: event.target.value } : {})}>
            <option value="">Select a capture…</option>
            {captures.data?.map((capture) => (
              <option key={capture.id} value={capture.id}>
                {capture.name} · {capture.packet_count} packets
              </option>
            ))}
          </select>
        </label>
      </Card>
      {!captureId ? (
        <Card>
          <Empty title="No capture selected" description="Choose a capture to analyze its protocols and flows." />
        </Card>
      ) : summary.isLoading ? (
        <Loading label="Analyzing capture" />
      ) : (
        <>
          <div className="metric-grid">
            <Metric label="Packets" value={summary.data?.summary.packet_count ?? 0} />
            <Metric label="Conversations" value={summary.data?.summary.conversations ?? 0} />
            <Metric label="Flows" value={flows.data?.flow_count ?? '…'} />
            <Metric label="Total bytes" value={summary.data?.summary.total_bytes ?? 0} />
            <Metric
              label="Duration"
              value={`${(summary.data?.summary.capture_duration ?? 0).toFixed(3)} s`}
            />
          </div>
          <div className="grid-two">
            <Card title="Protocol distribution" subtitle="Packets observed per highest-layer protocol.">
              {distData.length ? (
                <DistributionChart data={distData} label="Protocol distribution" />
              ) : (
                <p className="muted pad">No protocols decoded.</p>
              )}
            </Card>
            <Card title="Top endpoints" subtitle="Most active addresses in the capture.">
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Address</th>
                      <th>Packets</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(summary.data?.summary.endpoints ?? []).map((endpoint) => (
                      <tr key={endpoint.address}>
                        <td className="mono">{endpoint.address}</td>
                        <td className="mono">{endpoint.packets}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
          {performance.data && (
            <Card title="Deterministic performance metrics" subtitle="Every figure carries its provenance and limitations.">
              {timeline.length > 0 && <Timeseries data={timeline} dataKey="mbps" label="Throughput (Mbit/s)" />}
              <EvidenceTable metrics={performance.data.metrics} />
            </Card>
          )}
          {flows.data && (
            <Card title={`Extracted flows (${flows.data.flow_count})`} subtitle="Bidirectional five-tuple flows with computed features.">
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Flow</th>
                      <th>Transport</th>
                      <th>Packets</th>
                      <th>Duration (s)</th>
                      <th>Fwd/Bwd pkts</th>
                      <th>Retransmits</th>
                      <th>RTT (s)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {flows.data.flows.slice(0, 50).map((flow) => (
                      <tr key={flow.index}>
                        <td className="mono small">
                          {flow.src_ip}:{flow.src_port} ↔ {flow.dst_ip}:{flow.dst_port}
                        </td>
                        <td>{flow.transport.toUpperCase()}</td>
                        <td className="mono">{flow.packet_count}</td>
                        <td className="mono">{flow.features.flow_duration ?? '—'}</td>
                        <td className="mono">
                          {flow.features.fwd_packets}/{flow.features.bwd_packets}
                        </td>
                        <td className="mono">{flow.features.retransmission_count}</td>
                        <td className="mono">{flow.features.observed_rtt ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </>
  );
}
