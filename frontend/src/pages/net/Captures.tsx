import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FileUp, Radar, ScanLine, Sparkles, Trash2, Upload } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { useAction } from '../../hooks/useAction';
import { api, post, remove, scoped } from '../../services/api';
import type { NetCapture } from '../../types/domain';
import { Badge, Button, Card, Empty, Field, Loading, Notice, PageHeader } from '../../components/ui';
import { bytes as formatBytes } from '../../utils/format';

const SCENARIOS = ['normal', 'high_latency', 'packet_loss', 'congested', 'mixed'];

export default function Captures() {
  const workspace = useWorkspace();
  const action = useAction();
  const client = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const [scenario, setScenario] = useState('congested');
  const [packets, setPackets] = useState(300);
  const [seed, setSeed] = useState(42);
  const [name, setName] = useState('');
  const captures = useQuery({
    queryKey: ['net-captures', workspace.projectId],
    queryFn: () => api<NetCapture[]>(scoped('/net/captures', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const refresh = () => client.invalidateQueries({ queryKey: ['net-captures'] });

  async function uploadFile(file: File) {
    if (!workspace.projectId) return;
    const form = new FormData();
    form.append('file', file);
    form.append('project_id', workspace.projectId);
    const result = await action.run(
      () => post<NetCapture>('/net/captures', form),
      'Capture imported and decoded.',
    );
    if (result) refresh();
  }

  async function generate() {
    if (!workspace.projectId) return;
    const result = await action.run(
      () =>
        post<NetCapture>('/net/captures/synthetic', {
          project_id: workspace.projectId,
          name: name || `Synthetic ${scenario}`,
          scenario,
          packets,
          seed,
        }),
      'Synthetic capture generated (labelled synthetic).',
    );
    if (result) refresh();
  }

  if (!workspace.projectId)
    return (
      <>
        <PageHeader
          eyebrow="XAIFLOW NET"
          title="Captures"
          description="Import real pcap/pcapng files or generate labelled synthetic traffic."
        />
        <Card>
          <Empty title="Select a project" description="Choose a project in the sidebar to manage captures." />
        </Card>
      </>
    );

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Captures"
        description="Import real pcap/pcapng files or generate labelled synthetic traffic for analysis."
      />
      <Notice error={action.error} success={action.success} />
      <div className="grid-two">
        <Card title="Import capture" subtitle="Upload a real .pcap or .pcapng file (decoded on the server).">
          <input
            ref={fileRef}
            type="file"
            accept=".pcap,.pcapng,.cap"
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void uploadFile(file);
              event.target.value = '';
            }}
          />
          <div
            className="dropzone"
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              const file = event.dataTransfer.files?.[0];
              if (file) void uploadFile(file);
            }}
          >
            <FileUp size={26} aria-hidden="true" />
            <p>Drag a capture here, or choose a file.</p>
            <Button variant="secondary" loading={action.pending} onClick={() => fileRef.current?.click()}>
              <Upload size={15} aria-hidden="true" /> Choose capture
            </Button>
          </div>
        </Card>
        <Card title="Generate synthetic traffic" subtitle="Deterministic, clearly-labelled synthetic capture for demos.">
          <Field label="Name">
            <input value={name} onChange={(event) => setName(event.target.value)} placeholder={`Synthetic ${scenario}`} />
          </Field>
          <div className="grid-two">
            <Field label="Scenario">
              <select value={scenario} onChange={(event) => setScenario(event.target.value)}>
                {SCENARIOS.map((item) => (
                  <option key={item} value={item}>
                    {item.replace('_', ' ')}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Packets">
              <input
                type="number"
                min={10}
                max={20000}
                value={packets}
                onChange={(event) => setPackets(Number(event.target.value))}
              />
            </Field>
          </div>
          <Field label="Seed" hint="Fixed seed → reproducible capture.">
            <input type="number" min={0} value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
          </Field>
          <Button onClick={() => void generate()} loading={action.pending}>
            <Sparkles size={15} aria-hidden="true" /> Generate capture
          </Button>
        </Card>
      </div>
      <Card title="Stored captures" subtitle="Decoded packet metadata is kept per project.">
        {captures.isLoading ? (
          <Loading label="Loading captures" />
        ) : !captures.data?.length ? (
          <Empty title="No captures yet" description="Import a pcap file or generate synthetic traffic above." />
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Source</th>
                  <th>Packets</th>
                  <th>Size</th>
                  <th>Top protocols</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {captures.data.map((capture) => (
                  <tr key={capture.id}>
                    <td>
                      <strong>{capture.name}</strong>
                      {capture.label && <div className="small muted">condition: {capture.label}</div>}
                    </td>
                    <td>
                      <Badge status={capture.source === 'synthetic' ? 'warning' : 'active'} />
                      {capture.source === 'synthetic' && <span className="small muted"> synthetic</span>}
                    </td>
                    <td className="mono">{capture.packet_count}</td>
                    <td className="mono">{formatBytes(capture.size_bytes)}</td>
                    <td className="small">
                      {Object.entries(capture.summary?.protocol_distribution ?? {})
                        .slice(0, 4)
                        .map(([proto, count]) => `${proto}:${count}`)
                        .join('  ') || '—'}
                    </td>
                    <td className="row-actions">
                      <Link className="button button-ghost" to={`/net/inspector?capture=${capture.id}`}>
                        <ScanLine size={14} aria-hidden="true" /> Inspect
                      </Link>
                      <Link className="button button-ghost" to={`/net/protocols?capture=${capture.id}`}>
                        <Radar size={14} aria-hidden="true" /> Analyze
                      </Link>
                      <Button
                        variant="ghost"
                        aria-label={`Delete ${capture.name}`}
                        onClick={async () => {
                          const ok = await action.run(async () => {
                            await remove(`/net/captures/${capture.id}`);
                            return true;
                          }, 'Capture deleted.');
                          if (ok) refresh();
                        }}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
