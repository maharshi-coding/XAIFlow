import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FlaskConical, GitCompare, Sparkles } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { useAction } from '../../hooks/useAction';
import { api, post, scoped } from '../../services/api';
import type { Capabilities, Dataset, ExperimentComparison, NetExperiment } from '../../types/domain';
import { Badge, Button, Card, Empty, Field, Loading, Notice, PageHeader } from '../../components/ui';

const DEFAULT_CONFIG = {
  protocol: 'tcp',
  bandwidth_mbps: 50,
  delay_ms: 20,
  loss_pct: 0,
  jitter_ms: 2,
  duration_s: 2,
  packet_size: 1200,
  offered_rate_mbps: 30,
};

export default function ExperimentLab() {
  const workspace = useWorkspace();
  const action = useAction();
  const datasetAction = useAction();
  const client = useQueryClient();
  const [config, setConfig] = useState(DEFAULT_CONFIG);
  const [provider, setProvider] = useState('software');
  const [trials, setTrials] = useState(3);
  const [name, setName] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ExperimentComparison | null>(null);
  const [builtDataset, setBuiltDataset] = useState<(Dataset & { classes: string[] }) | null>(null);

  const capabilities = useQuery({ queryKey: ['net-caps'], queryFn: () => api<Capabilities>('/net/capabilities') });
  const suiteCatalog = useQuery({
    queryKey: ['net-suite'],
    queryFn: () => api<{ name: string; title: string; description: string; variants: number; requires?: string }[]>('/net/experiments/suite'),
  });
  const verifyAction = useAction();
  const suiteAction = useAction();
  const [suiteName, setSuiteName] = useState('tcp_vs_udp');
  const [suiteResult, setSuiteResult] = useState<ExperimentComparison | null>(null);
  const [verified, setVerified] = useState<string | null>(null);

  async function verifyLinux() {
    const probe = await verifyAction.run(() => post<{ operational: boolean; detail: string; throughput_mbps?: number }>('/net/capabilities/verify', {}));
    if (probe) setVerified(probe.operational ? `Operational — probe measured ${probe.throughput_mbps} Mbit/s` : `Not operational: ${probe.detail}`);
  }

  async function runSuite() {
    if (!workspace.projectId) return;
    const outcome = await suiteAction.run(
      () => post<{ comparison: ExperimentComparison }>('/net/experiments/suite', { project_id: workspace.projectId, name: suiteName, provider, trials: 3 }),
      'Experiment suite completed and persisted.',
    );
    if (outcome) {
      setSuiteResult(outcome.comparison);
      refresh();
    }
  }
  const experiments = useQuery({
    queryKey: ['net-experiments', workspace.projectId],
    queryFn: () => api<NetExperiment[]>(scoped('/net/experiments', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const refresh = () => client.invalidateQueries({ queryKey: ['net-experiments'] });

  const update = (key: string, value: number | string) => setConfig((prev) => ({ ...prev, [key]: value }));

  async function runExperiment() {
    if (!workspace.projectId) return;
    const result = await action.run(
      () =>
        post<NetExperiment>('/net/experiments', {
          project_id: workspace.projectId,
          name: name || undefined,
          provider,
          trials,
          config,
        }),
      'Experiment completed with real measured results.',
    );
    if (result) refresh();
  }

  async function compare() {
    const result = await action.run(() =>
      post<ExperimentComparison>('/net/experiments/compare', { experiment_ids: selected }),
    );
    if (result) setComparison(result);
  }

  async function buildDataset() {
    if (!workspace.projectId) return;
    const conditions = [
      { label: 'normal', config: { protocol: 'udp', duration_s: 1, offered_rate_mbps: 10, packet_size: 1000, loss_pct: 0, delay_ms: 5 } },
      { label: 'high_latency', config: { protocol: 'udp', duration_s: 1, offered_rate_mbps: 10, packet_size: 1000, loss_pct: 0, delay_ms: 150 } },
      { label: 'packet_loss', config: { protocol: 'udp', duration_s: 1, offered_rate_mbps: 10, packet_size: 1000, loss_pct: 20, delay_ms: 10 } },
      { label: 'congested', config: { protocol: 'udp', duration_s: 1, offered_rate_mbps: 10, packet_size: 1000, loss_pct: 8, delay_ms: 80, jitter_ms: 30 } },
    ];
    const result = await datasetAction.run(
      () =>
        post<Dataset & { classes: string[] }>('/net/experiments/dataset', {
          project_id: workspace.projectId,
          name: 'Network conditions',
          provider,
          trials: 6,
          conditions,
        }),
      'Labelled dataset created from controlled experiments.',
    );
    if (result) setBuiltDataset(result);
  }

  if (!workspace.projectId)
    return (
      <>
        <PageHeader eyebrow="XAIFLOW NET" title="Experiment Lab" description="Run controlled TCP/UDP experiments and collect real measurements." />
        <Card>
          <Empty title="Select a project" description="Choose a project in the sidebar to run experiments." />
        </Card>
      </>
    );

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Experiment Lab"
        description="Configure link conditions, run a real TCP/UDP workload, and compare measured results."
      />
      {capabilities.data && (
        <Card>
          <div className="capability-row">
            <span>
              <Badge status="active" /> Software emulator (loopback sockets)
            </span>
            <span>
              <Badge status={capabilities.data.providers.linux ? 'active' : 'open'} />
              Linux netem/iperf3 {capabilities.data.providers.linux ? 'available' : '— not detected (software fallback)'}
            </span>
            <Button variant="ghost" onClick={() => void verifyLinux()} loading={verifyAction.pending}>
              Verify Linux backend
            </Button>
            {verified && <span className="small muted">{verified}</span>}
          </div>
        </Card>
      )}
      <Notice error={action.error} success={action.success} />
      <div className="grid-two">
        <Card title="Experiment configuration" subtitle="Bounded, allow-listed parameters. Results are real measurements.">
          <Field label="Name">
            <input value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. TCP 100ms 5% loss" />
          </Field>
          <div className="grid-two">
            <Field label="Protocol">
              <select value={config.protocol} onChange={(event) => update('protocol', event.target.value)}>
                <option value="tcp">TCP</option>
                <option value="udp">UDP</option>
              </select>
            </Field>
            <Field label="Provider">
              <select value={provider} onChange={(event) => setProvider(event.target.value)}>
                <option value="software">Software emulator</option>
                <option value="linux" disabled={!capabilities.data?.providers.linux}>
                  Linux (netem/iperf3)
                </option>
              </select>
            </Field>
          </div>
          <div className="grid-two">
            {(
              [
                ['bandwidth_mbps', 'Bandwidth (Mbit/s)'],
                ['delay_ms', 'One-way delay (ms)'],
                ['loss_pct', 'Loss (%)'],
                ['jitter_ms', 'Jitter (ms)'],
                ['offered_rate_mbps', 'Offered rate (Mbit/s)'],
                ['duration_s', 'Duration (s)'],
                ['packet_size', 'Packet size (bytes)'],
              ] as const
            ).map(([key, label]) => (
              <Field key={key} label={label}>
                <input
                  type="number"
                  value={config[key as keyof typeof config] as number}
                  onChange={(event) => update(key, Number(event.target.value))}
                />
              </Field>
            ))}
            <Field label="Trials">
              <input type="number" min={1} max={20} value={trials} onChange={(event) => setTrials(Number(event.target.value))} />
            </Field>
          </div>
          <Button onClick={() => void runExperiment()} loading={action.pending}>
            <FlaskConical size={15} aria-hidden="true" /> Run experiment
          </Button>
        </Card>
        <Card
          title="Build classification dataset"
          subtitle="Runs normal / high-latency / loss / congested conditions and labels each trial."
        >
          <p className="muted small">
            Produces a real, labelled dataset from controlled experiments — then classify and explain it in the ML
            workspace.
          </p>
          <Button variant="secondary" onClick={() => void buildDataset()} loading={datasetAction.pending}>
            <Sparkles size={15} aria-hidden="true" /> Build labelled dataset
          </Button>
          <Notice error={datasetAction.error} success={datasetAction.success} />
          {builtDataset && (
            <div className="built-dataset">
              <p>
                Created <strong>{builtDataset.name}</strong> · {builtDataset.row_count} rows · classes{' '}
                {builtDataset.classes.join(', ')}
              </p>
              <Link className="button button-secondary" to="/pipelines">
                Open ML Workspace to train & explain →
              </Link>
            </div>
          )}
        </Card>
      </div>

      <Card title="Research experiment suite (A–E)" subtitle="Predefined parameter sweeps; each variant is run, measured and persisted.">
        <div className="routing-controls">
          <Field label="Experiment">
            <select value={suiteName} onChange={(e) => setSuiteName(e.target.value)}>
              {(suiteCatalog.data ?? []).map((s) => (
                <option key={s.name} value={s.name} disabled={s.requires === 'linux' && !capabilities.data?.providers.linux}>
                  {s.title} ({s.variants} variants){s.requires === 'linux' ? ' — needs Linux' : ''}
                </option>
              ))}
            </select>
          </Field>
          <Button onClick={() => void runSuite()} loading={suiteAction.pending}>
            <FlaskConical size={15} aria-hidden="true" /> Run suite
          </Button>
        </div>
        <Notice error={suiteAction.error} success={suiteAction.success} />
        {suiteResult && (
          <div className="table-scroll" style={{ marginTop: 10 }}>
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  {suiteResult.labels.map((l, i) => (
                    <th key={i}>{l}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {suiteResult.rows.map((row) => (
                  <tr key={row.metric}>
                    <td>{row.metric.replace(/_/g, ' ')}</td>
                    {row.values.map((v, i) => (
                      <td key={i} className="mono">{v ?? '—'}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card
        title="Experiments"
        subtitle="Select two or more to compare measured statistics side by side."
        action={
          <Button variant="secondary" disabled={selected.length < 2} onClick={() => void compare()}>
            <GitCompare size={15} aria-hidden="true" /> Compare ({selected.length})
          </Button>
        }
      >
        {experiments.isLoading ? (
          <Loading label="Loading experiments" />
        ) : !experiments.data?.length ? (
          <Empty title="No experiments yet" description="Run your first experiment to collect measurements." />
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th></th>
                  <th>Name</th>
                  <th>Protocol</th>
                  <th>Provider</th>
                  <th>Throughput (mean)</th>
                  <th>Loss (mean)</th>
                  <th>Trials</th>
                </tr>
              </thead>
              <tbody>
                {experiments.data.map((exp) => {
                  const tp = exp.statistics.throughput_mbps;
                  const loss = exp.statistics.observed_loss_pct;
                  return (
                    <tr key={exp.id}>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Select ${exp.name}`}
                          checked={selected.includes(exp.id)}
                          onChange={(event) =>
                            setSelected((prev) =>
                              event.target.checked ? [...prev, exp.id] : prev.filter((id) => id !== exp.id),
                            )
                          }
                        />
                      </td>
                      <td>{exp.name}</td>
                      <td>{exp.protocol.toUpperCase()}</td>
                      <td>{exp.provider}</td>
                      <td className="mono">{tp ? `${tp.mean} Mbit/s` : '—'}</td>
                      <td className="mono">{loss ? `${loss.mean}%` : '—'}</td>
                      <td className="mono">{exp.trials.length}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {comparison && (
        <Card title="Experiment comparison" subtitle="Mean of each measured metric across the selected experiments.">
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  {comparison.labels.map((label, index) => (
                    <th key={index}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparison.rows.map((row) => (
                  <tr key={row.metric}>
                    <td>{row.metric.replace(/_/g, ' ')}</td>
                    {row.values.map((value, index) => (
                      <td key={index} className="mono">
                        {value ?? '—'}
                      </td>
                    ))}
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
