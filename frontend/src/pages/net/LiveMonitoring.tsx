import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Antenna, Radar, ScanLine } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { useAction } from '../../hooks/useAction';
import { api, post } from '../../services/api';
import type { NetCapture } from '../../types/domain';
import { Badge, Button, Card, Empty, Field, Notice, PageHeader } from '../../components/ui';

interface CaptureStatus {
  available: boolean;
  method: string;
  note: string;
  filters: string[];
}

export default function LiveMonitoring() {
  const workspace = useWorkspace();
  const action = useAction();
  const [duration, setDuration] = useState(6);
  const [preset, setPreset] = useState('all');
  const [probe, setProbe] = useState(true);
  const [result, setResult] = useState<NetCapture | null>(null);

  const status = useQuery({ queryKey: ['net-capture-status'], queryFn: () => api<CaptureStatus>('/net/capture/status') });

  async function capture() {
    if (!workspace.projectId) return;
    const outcome = await action.run(
      () => post<NetCapture>('/net/capture/live', { project_id: workspace.projectId, duration, preset, probe }),
      'Live capture complete.',
    );
    if (outcome) setResult(outcome);
  }

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Live Monitoring"
        description="Authorized live packet capture into the analysis pipeline. Every control works or states why it is unavailable."
      />
      {status.data && (
        <Card>
          <div className="capability-row">
            <span>
              <Badge status={status.data.available ? 'active' : 'open'} /> {status.data.method}{' '}
              {status.data.available ? '— available' : '— unavailable'}
            </span>
            <span className="small muted">{status.data.note}</span>
          </div>
        </Card>
      )}
      {!workspace.projectId ? (
        <Card>
          <Empty title="Select a project" description="Choose a project in the sidebar to capture live traffic." />
        </Card>
      ) : !status.data?.available ? (
        <Card>
          <Empty
            title="Live capture unavailable on this host"
            description="Live capture needs WSL2 + tshark (or Npcap on the Windows host). Offline PCAP analysis and synthetic captures are fully functional — import or generate a capture in Captures."
            action={
              <Link className="button button-secondary" to="/net/captures">
                Go to Captures
              </Link>
            }
          />
        </Card>
      ) : (
        <>
          <Card title="Capture live traffic" subtitle="Bounded capture on the WSL2 interface; an active probe generates ICMP/DNS/HTTP so the window is never empty.">
            <div className="routing-controls">
              <Field label="Duration (s)">
                <input className="num-input" type="number" min={1} max={30} value={duration} onChange={(e) => setDuration(Number(e.target.value))} />
              </Field>
              <Field label="Filter">
                <select value={preset} onChange={(e) => setPreset(e.target.value)}>
                  {status.data.filters.map((f) => (
                    <option key={f} value={f}>{f}</option>
                  ))}
                </select>
              </Field>
              <Field label="Active probe">
                <input type="checkbox" checked={probe} onChange={(e) => setProbe(e.target.checked)} />
              </Field>
              <Button onClick={() => void capture()} loading={action.pending}>
                <Antenna size={15} aria-hidden="true" /> Start capture
              </Button>
            </div>
            <Notice error={action.error} success={action.success} />
          </Card>
          {result && (
            <Card title={`Captured: ${result.name}`} subtitle={`${result.packet_count} packets on the live interface`}>
              <div className="report-meta">
                <span>Packets <strong>{result.packet_count}</strong></span>
                <span>Conversations <strong>{result.summary?.conversations ?? 0}</strong></span>
                <span>Protocols <strong>{Object.keys(result.summary?.protocol_distribution ?? {}).length}</strong></span>
              </div>
              <p className="small muted" style={{ marginTop: 8 }}>
                {Object.entries(result.summary?.protocol_distribution ?? {}).map(([k, v]) => `${k}:${v}`).join('  ')}
              </p>
              <div className="row-actions" style={{ marginTop: 12 }}>
                <Link className="button button-secondary" to={`/net/inspector?capture=${result.id}`}>
                  <ScanLine size={14} aria-hidden="true" /> Inspect packets
                </Link>
                <Link className="button button-secondary" to={`/net/protocols?capture=${result.id}`}>
                  <Radar size={14} aria-hidden="true" /> Analyze protocols
                </Link>
              </div>
            </Card>
          )}
        </>
      )}
    </>
  );
}
