import { useEffect, useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Background, BackgroundVariant, ReactFlow, type Edge, type Node } from '@xyflow/react';
import { Plus, Route, Save, Trash2, Waypoints } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { useAction } from '../../hooks/useAction';
import { api, patch, post, scoped } from '../../services/api';
import type { LinkFailureResult, NetDevice, NetLink, RouteResult, Topology, TopologyDef } from '../../types/domain';
import { Badge, Button, Card, Empty, Field, Loading, Modal, Notice, PageHeader } from '../../components/ui';
import '@xyflow/react/dist/style.css';

const STARTER: TopologyDef = {
  devices: [
    { id: 'h1', name: 'Host A', type: 'host', interfaces: [{ ip: '10.0.0.1', prefix: 24, gateway: '10.0.0.254' }] },
    { id: 'r1', name: 'Router', type: 'router', interfaces: [{ ip: '10.0.0.254', prefix: 24 }] },
    { id: 'h2', name: 'Host B', type: 'host', interfaces: [{ ip: '10.0.1.1', prefix: 24, gateway: '10.0.1.254' }] },
  ],
  links: [
    { id: 'l1', source: 'h1', target: 'r1', delay_ms: 2, bandwidth_mbps: 100, loss_pct: 0, up: true },
    { id: 'l2', source: 'r1', target: 'h2', delay_ms: 10, bandwidth_mbps: 100, loss_pct: 0, up: true },
  ],
};

export default function Topologies() {
  const workspace = useWorkspace();
  const action = useAction();
  const client = useQueryClient();
  const [topologyId, setTopologyId] = useState<string | null>(null);
  const [definition, setDefinition] = useState<TopologyDef>({ devices: [], links: [] });
  const [newOpen, setNewOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [route, setRoute] = useState<RouteResult | null>(null);
  const [failure, setFailure] = useState<LinkFailureResult | null>(null);
  const [routeSrc, setRouteSrc] = useState('');
  const [routeDst, setRouteDst] = useState('');
  const [failLink, setFailLink] = useState('');

  const topologies = useQuery({
    queryKey: ['net-topologies', workspace.projectId],
    queryFn: () => api<Topology[]>(scoped('/net/topologies', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const currentId = topologyId && topologies.data?.some((t) => t.id === topologyId) ? topologyId : (topologies.data?.[0]?.id ?? null);
  const current = topologies.data?.find((t) => t.id === currentId);

  useEffect(() => {
    if (current) {
      setDefinition(current.definition);
      setRoute(null);
      setFailure(null);
    }
  }, [current?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const refresh = () => client.invalidateQueries({ queryKey: ['net-topologies'] });

  const flowNodes: Node[] = useMemo(
    () =>
      definition.devices.map((device, index) => ({
        id: device.id,
        position: { x: 60 + (index % 4) * 190, y: 60 + Math.floor(index / 4) * 150 },
        data: {
          label: `${device.name}\n${device.type}${device.interfaces[0]?.ip ? `\n${device.interfaces[0].ip}/${device.interfaces[0].prefix}` : ''}`,
        },
        style: { whiteSpace: 'pre-line', fontSize: 11, borderRadius: 10, width: 150 },
      })),
    [definition.devices],
  );
  const flowEdges: Edge[] = useMemo(
    () =>
      definition.links.map((link) => ({
        id: link.id,
        source: link.source,
        target: link.target,
        label: `${link.delay_ms}ms · ${link.bandwidth_mbps}Mb${link.loss_pct ? ` · ${link.loss_pct}%` : ''}`,
        animated: link.up,
        style: { opacity: link.up ? 1 : 0.3, strokeDasharray: link.up ? undefined : '4 4' },
      })),
    [definition.links],
  );

  async function save() {
    if (!currentId) return;
    const result = await action.run(
      () => patch<Topology>(`/net/topologies/${currentId}`, { definition }),
      'Topology saved and validated.',
    );
    if (result) refresh();
  }
  async function createTopology() {
    if (!workspace.projectId) return;
    const result = await action.run(
      () => post<Topology>('/net/topologies', { project_id: workspace.projectId, name: newName, definition: STARTER }),
      'Topology created.',
    );
    if (result) {
      setTopologyId(result.id);
      setNewOpen(false);
      refresh();
    }
  }
  async function computeRoute() {
    if (!currentId) return;
    await save();
    const result = await action.run(() =>
      post<RouteResult>(`/net/topologies/${currentId}/route`, { source: routeSrc, target: routeDst, weight: 'delay' }),
    );
    if (result) setRoute(result);
  }
  async function computeFailure() {
    if (!currentId) return;
    await save();
    const result = await action.run(() =>
      post<LinkFailureResult>(`/net/topologies/${currentId}/link-failure`, { source: routeSrc, target: routeDst, link_id: failLink }),
    );
    if (result) setFailure(result);
  }
  async function saveRoutingExperiment() {
    if (!currentId || !workspace.projectId) return;
    await action.run(
      () => post('/net/experiments/routing', { project_id: workspace.projectId, topology_id: currentId, source: routeSrc, target: routeDst, link_id: failLink }),
      'Saved as Experiment F (routing / link failure).',
    );
  }

  const updateDevice = (id: string, patchDevice: Partial<NetDevice>) =>
    setDefinition((prev) => ({ ...prev, devices: prev.devices.map((d) => (d.id === id ? { ...d, ...patchDevice } : d)) }));
  const updateInterface = (id: string, field: string, value: string | number) =>
    setDefinition((prev) => ({
      ...prev,
      devices: prev.devices.map((d) =>
        d.id === id ? { ...d, interfaces: [{ ...(d.interfaces[0] ?? {}), [field]: value }] } : d,
      ),
    }));
  const updateLink = (id: string, patchLink: Partial<NetLink>) =>
    setDefinition((prev) => ({ ...prev, links: prev.links.map((l) => (l.id === id ? { ...l, ...patchLink } : l)) }));

  if (!workspace.projectId)
    return (
      <>
        <PageHeader eyebrow="XAIFLOW NET" title="Topologies" description="Design and validate network topologies." />
        <Card>
          <Empty title="Select a project" description="Choose a project in the sidebar to design topologies." />
        </Card>
      </>
    );

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Topology Designer"
        description="Design devices and links, validate addressing, and run routing and link-failure analysis."
        actions={
          <Button variant="secondary" onClick={() => setNewOpen(true)}>
            <Plus size={16} aria-hidden="true" /> New topology
          </Button>
        }
      />
      <Notice error={action.error} success={action.success} />
      {topologies.isLoading ? (
        <Loading label="Loading topologies" />
      ) : !current ? (
        <Card>
          <Empty title="No topologies yet" description="Create one to start designing." action={<Button onClick={() => setNewOpen(true)}>Create topology</Button>} />
        </Card>
      ) : (
        <>
          <Card
            action={
              <Button variant="secondary" onClick={() => void save()} loading={action.pending}>
                <Save size={15} aria-hidden="true" /> Save & validate
              </Button>
            }
          >
            <label className="inline-field">
              <span>Topology</span>
              <select value={currentId ?? ''} onChange={(event) => setTopologyId(event.target.value)}>
                {topologies.data?.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </label>
            <div className="topology-canvas">
              <ReactFlow nodes={flowNodes} edges={flowEdges} fitView nodesDraggable={false} nodesConnectable={false} minZoom={0.4} maxZoom={1.5}>
                <Background variant={BackgroundVariant.Dots} gap={18} size={1} color="var(--pipeline-grid, #ccd6df)" />
              </ReactFlow>
            </div>
          </Card>

          {current.validation && (
            <Card title="Validation" subtitle="Deterministic addressing and connectivity checks.">
              <p>
                {current.validation.valid ? <Badge status="completed" /> : <Badge status="failed" />}{' '}
                {current.validation.valid ? 'Topology is valid.' : `${current.validation.errors.length} error(s).`}
              </p>
              {current.validation.errors.map((error, index) => (
                <p key={index} className="validation-line error">
                  <span className="mono">{error.code}</span> {error.message}
                </p>
              ))}
              {current.validation.warnings.map((warning, index) => (
                <p key={index} className="validation-line warn">
                  <span className="mono">{warning.code}</span> {warning.message}
                </p>
              ))}
            </Card>
          )}

          <div className="grid-two">
            <Card
              title="Devices"
              action={
                <Button
                  variant="ghost"
                  onClick={() =>
                    setDefinition((prev) => ({
                      ...prev,
                      devices: [
                        ...prev.devices,
                        { id: `d${Date.now()}`, name: `Device ${prev.devices.length + 1}`, type: 'host', interfaces: [{ ip: '', prefix: 24 }] },
                      ],
                    }))
                  }
                >
                  <Plus size={14} aria-hidden="true" /> Add
                </Button>
              }
            >
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Type</th>
                      <th>IP / prefix</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {definition.devices.map((device) => (
                      <tr key={device.id}>
                        <td>
                          <input value={device.name} onChange={(event) => updateDevice(device.id, { name: event.target.value })} />
                        </td>
                        <td>
                          <select value={device.type} onChange={(event) => updateDevice(device.id, { type: event.target.value })}>
                            {['host', 'client', 'server', 'router', 'switch'].map((type) => (
                              <option key={type} value={type}>
                                {type}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="ip-cell">
                          <input
                            placeholder="10.0.0.1"
                            value={device.interfaces[0]?.ip ?? ''}
                            onChange={(event) => updateInterface(device.id, 'ip', event.target.value)}
                          />
                          /
                          <input
                            className="prefix-input"
                            type="number"
                            value={device.interfaces[0]?.prefix ?? 24}
                            onChange={(event) => updateInterface(device.id, 'prefix', Number(event.target.value))}
                          />
                        </td>
                        <td>
                          <Button
                            variant="ghost"
                            aria-label="Remove device"
                            onClick={() => setDefinition((prev) => ({ ...prev, devices: prev.devices.filter((d) => d.id !== device.id) }))}
                          >
                            <Trash2 size={13} aria-hidden="true" />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card
              title="Links"
              action={
                <Button
                  variant="ghost"
                  onClick={() =>
                    setDefinition((prev) => ({
                      ...prev,
                      links: [
                        ...prev.links,
                        {
                          id: `k${Date.now()}`,
                          source: prev.devices[0]?.id ?? '',
                          target: prev.devices[1]?.id ?? '',
                          delay_ms: 5,
                          bandwidth_mbps: 100,
                          loss_pct: 0,
                          up: true,
                        },
                      ],
                    }))
                  }
                >
                  <Plus size={14} aria-hidden="true" /> Add
                </Button>
              }
            >
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Source</th>
                      <th>Target</th>
                      <th>Delay</th>
                      <th>BW</th>
                      <th>Loss%</th>
                      <th>Up</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {definition.links.map((link) => (
                      <tr key={link.id}>
                        <td>
                          <select value={link.source} onChange={(event) => updateLink(link.id, { source: event.target.value })}>
                            {definition.devices.map((d) => (
                              <option key={d.id} value={d.id}>
                                {d.name}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td>
                          <select value={link.target} onChange={(event) => updateLink(link.id, { target: event.target.value })}>
                            {definition.devices.map((d) => (
                              <option key={d.id} value={d.id}>
                                {d.name}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td>
                          <input className="num-input" type="number" value={link.delay_ms} onChange={(event) => updateLink(link.id, { delay_ms: Number(event.target.value) })} />
                        </td>
                        <td>
                          <input className="num-input" type="number" value={link.bandwidth_mbps} onChange={(event) => updateLink(link.id, { bandwidth_mbps: Number(event.target.value) })} />
                        </td>
                        <td>
                          <input className="num-input" type="number" value={link.loss_pct} onChange={(event) => updateLink(link.id, { loss_pct: Number(event.target.value) })} />
                        </td>
                        <td>
                          <input type="checkbox" checked={link.up} onChange={(event) => updateLink(link.id, { up: event.target.checked })} />
                        </td>
                        <td>
                          <Button
                            variant="ghost"
                            aria-label="Remove link"
                            onClick={() => setDefinition((prev) => ({ ...prev, links: prev.links.filter((l) => l.id !== link.id) }))}
                          >
                            <Trash2 size={13} aria-hidden="true" />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>

          <Card title="Routing & link-failure analysis" subtitle="Dijkstra shortest path and reconvergence over the topology graph.">
            <div className="routing-controls">
              <Field label="Source">
                <select value={routeSrc} onChange={(event) => setRouteSrc(event.target.value)}>
                  <option value="">—</option>
                  {definition.devices.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Target">
                <select value={routeDst} onChange={(event) => setRouteDst(event.target.value)}>
                  <option value="">—</option>
                  {definition.devices.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Button variant="secondary" disabled={!routeSrc || !routeDst} onClick={() => void computeRoute()}>
                <Route size={15} aria-hidden="true" /> Shortest path
              </Button>
              <Field label="Fail link">
                <select value={failLink} onChange={(event) => setFailLink(event.target.value)}>
                  <option value="">—</option>
                  {definition.links.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.source} → {l.target}
                    </option>
                  ))}
                </select>
              </Field>
              <Button variant="secondary" disabled={!routeSrc || !routeDst || !failLink} onClick={() => void computeFailure()}>
                <Waypoints size={15} aria-hidden="true" /> Simulate failure
              </Button>
            </div>
            {route && (
              <p className="route-result">
                {route.reachable
                  ? `Path: ${route.path?.join(' → ')} · ${route.hops} hops · ${route.total_delay_ms} ms`
                  : `Unreachable: ${route.reason}`}
              </p>
            )}
            {failure && (
              <div className="route-result">
                <p>
                  Before: {failure.before.path?.join(' → ') ?? 'unreachable'} ({failure.before.total_delay_ms ?? '—'} ms)
                </p>
                <p>
                  After link down: {failure.after.reachable ? `${failure.after.path?.join(' → ')} (${failure.after.total_delay_ms} ms)` : 'unreachable'}
                </p>
                <p className="muted small">
                  {failure.path_changed ? 'Path rerouted after failure.' : 'Path unchanged.'} {failure.note}
                </p>
                <Button variant="secondary" onClick={() => void saveRoutingExperiment()}>
                  Save as Experiment F
                </Button>
              </div>
            )}
          </Card>
        </>
      )}
      {newOpen && (
        <Modal title="Create a topology" onClose={() => setNewOpen(false)}>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void createTopology();
            }}
          >
            <Field label="Name">
              <input value={newName} onChange={(event) => setNewName(event.target.value)} required placeholder="e.g. Two-LAN lab" />
            </Field>
            <p className="muted small">Starts with a two-LAN router topology you can edit.</p>
            <Notice error={action.error} />
            <div className="form-actions">
              <Button type="button" variant="secondary" onClick={() => setNewOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" loading={action.pending} disabled={!newName}>
                Create topology
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
