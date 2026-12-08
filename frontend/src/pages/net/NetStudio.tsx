import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  addEdge,
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
} from '@xyflow/react';
import { CheckCircle2, CirclePlay, GitBranch, Plus, Save, Trash2, TriangleAlert, X } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { useAction } from '../../hooks/useAction';
import { api, patch, post, scoped } from '../../services/api';
import type { CatalogNode, NetCapture, Parameters, Pipeline, Run, Validation } from '../../types/domain';
import { Button, Empty, Field, Loading, Modal, Notice, PageHeader } from '../../components/ui';
import { createStage, fromFlow, toFlow, type FlowNode } from '../../features/pipelines/graph';
import { StageNode } from '../../features/pipelines/StageNode';
import { RunPanel } from '../../features/pipelines/RunPanel';
import '@xyflow/react/dist/style.css';

const nodeTypes = { stage: StageNode };

const TEMPLATES: Record<string, string[]> = {
  packet_intelligence: ['synthetic_capture', 'protocol_analyzer', 'flow_extraction', 'performance_analysis', 'net_report'],
  anomaly_dataset: ['synthetic_capture', 'flow_extraction', 'flow_feature_export'],
  blank: [],
};

function NetNodeConfig({
  node,
  captures,
  update,
  remove: removeNode,
  close,
}: {
  node: FlowNode;
  captures: NetCapture[];
  update: (label: string, parameters: Parameters) => void;
  remove: () => void;
  close: () => void;
}) {
  const [label, setLabel] = useState(node.data.label);
  const [params, setParams] = useState<Parameters>(node.data.parameters);
  useEffect(() => {
    setLabel(node.data.label);
    setParams(node.data.parameters);
  }, [node.id, node.data.label, node.data.parameters]);
  const set = (key: string, value: Parameters[string]) => {
    const next = { ...params, [key]: value };
    setParams(next);
    update(label, next);
  };
  return (
    <aside className="node-config" aria-label="Node settings">
      <div className="node-config-head">
        <strong>{node.data.category}</strong>
        <button className="icon-button" aria-label="Close settings" onClick={close}>
          <X size={16} />
        </button>
      </div>
      <Field label="Label">
        <input
          value={label}
          onChange={(event) => {
            setLabel(event.target.value);
            update(event.target.value, params);
          }}
        />
      </Field>
      {Object.entries(params).map(([key, value]) => {
        if (key === 'capture_id')
          return (
            <Field key={key} label="Capture">
              <select value={String(value ?? '')} onChange={(event) => set(key, event.target.value)}>
                <option value="">Select a capture…</option>
                {captures.map((capture) => (
                  <option key={capture.id} value={capture.id}>
                    {capture.name}
                  </option>
                ))}
              </select>
            </Field>
          );
        if (key === 'scenario')
          return (
            <Field key={key} label="Scenario">
              <select value={String(value)} onChange={(event) => set(key, event.target.value)}>
                {['normal', 'high_latency', 'packet_loss', 'congested', 'mixed'].map((item) => (
                  <option key={item} value={item}>
                    {item.replace('_', ' ')}
                  </option>
                ))}
              </select>
            </Field>
          );
        if (key === 'protocol')
          return (
            <Field key={key} label="Protocol">
              <select value={String(value)} onChange={(event) => set(key, event.target.value)}>
                {['TCP', 'UDP', 'ICMP', 'DNS', 'ARP', 'TLS', 'HTTP'].map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </Field>
          );
        if (typeof value === 'boolean')
          return (
            <Field key={key} label={key.replace(/_/g, ' ')}>
              <input type="checkbox" checked={value} onChange={(event) => set(key, event.target.checked)} />
            </Field>
          );
        if (typeof value === 'number')
          return (
            <Field key={key} label={key.replace(/_/g, ' ')}>
              <input type="number" value={value} onChange={(event) => set(key, Number(event.target.value))} />
            </Field>
          );
        return (
          <Field key={key} label={key.replace(/_/g, ' ')}>
            <input value={String(value ?? '')} onChange={(event) => set(key, event.target.value)} />
          </Field>
        );
      })}
      <Button variant="danger" onClick={removeNode}>
        <Trash2 size={14} aria-hidden="true" /> Remove node
      </Button>
    </aside>
  );
}

export default function NetStudio() {
  const workspace = useWorkspace();
  const action = useAction();
  const [pipelineId, setPipelineId] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [nodes, setNodes, nodesChange] = useNodesState<FlowNode>([]);
  const [edges, setEdges, edgesChange] = useEdgesState<Edge>([]);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [validation, setValidation] = useState<Validation | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [showRun, setShowRun] = useState(true);
  const [newOpen, setNewOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [template, setTemplate] = useState('packet_intelligence');
  const loaded = useRef<string | null>(null);

  const pipelines = useQuery({
    queryKey: ['net-pipelines', workspace.projectId],
    queryFn: () => api<Pipeline[]>(scoped('/net/pipelines', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const catalog = useQuery({ queryKey: ['net-nodes'], queryFn: () => api<CatalogNode[]>('/net/nodes') });
  const captures = useQuery({
    queryKey: ['net-captures', workspace.projectId],
    queryFn: () => api<NetCapture[]>(scoped('/net/captures', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const run = useQuery({
    queryKey: ['net-run', runId],
    queryFn: () => api<Run>(`/net/runs/${runId}`),
    enabled: !!runId,
    refetchInterval: (query) => (['queued', 'running'].includes(query.state.data?.status ?? '') ? 1000 : false),
  });

  const currentId = pipelineId && pipelines.data?.some((p) => p.id === pipelineId) ? pipelineId : (pipelines.data?.[0]?.id ?? null);
  const current = pipelines.data?.find((p) => p.id === currentId);

  useEffect(() => {
    if (current && catalog.data && loaded.current !== current.id) {
      const graph = toFlow(current.definition, catalog.data);
      setNodes(graph.nodes);
      setEdges(graph.edges);
      setName(current.name);
      setSelectedNode(null);
      setValidation(null);
      setRunId(null);
      loaded.current = current.id;
    }
  }, [current, catalog.data, setEdges, setNodes]);

  const connect = useCallback(
    (connection: Connection) => {
      setEdges((prev) => addEdge({ ...connection, id: crypto.randomUUID(), type: 'smoothstep' }, prev));
      setValidation(null);
    },
    [setEdges],
  );

  function addStage(item: CatalogNode) {
    const stage = createStage(item, { x: 90 + (nodes.length % 3) * 250, y: 80 + Math.floor(nodes.length / 3) * 150 });
    setNodes((prev) => [...prev, stage]);
    setSelectedNode(stage.id);
    setValidation(null);
  }

  const liveNodes = useMemo(
    () =>
      nodes.map((node) => ({
        ...node,
        data: {
          ...node.data,
          status: run.data?.node_runs?.find((stage) => stage.node_id === node.id)?.status ?? 'idle',
          invalid: validation?.errors.some((error) => error.node_id === node.id) ?? false,
        },
      })),
    [nodes, run.data?.node_runs, validation],
  );
  const running = ['queued', 'running'].includes(run.data?.status ?? '');
  const activeNode = nodes.find((node) => node.id === selectedNode);

  async function save() {
    if (!currentId) return null;
    return patch<Pipeline>(`/net/pipelines/${currentId}`, { name, definition: fromFlow(nodes, edges) });
  }
  async function validate() {
    const result = await action.run(async () => {
      await save();
      return post<Validation>(`/net/pipelines/${currentId}/validate`);
    });
    if (result) setValidation(result);
  }
  async function execute() {
    const result = await action.run(async () => {
      await save();
      const valid = await post<Validation>(`/net/pipelines/${currentId}/validate`);
      setValidation(valid);
      if (!valid.valid) throw new Error('Resolve validation errors before running.');
      return post<Run>(`/net/pipelines/${currentId}/runs`);
    }, 'Network workflow submitted.');
    if (result) {
      setRunId(result.id);
      setShowRun(true);
    }
  }
  async function createPipeline() {
    if (!workspace.projectId) return;
    const types = TEMPLATES[template] ?? [];
    const made = types.flatMap((type, index) => {
      const item = catalog.data?.find((entry) => entry.type === type);
      if (!item) return [];
      return [createStage(item, { x: 90 + (index % 3) * 250, y: 80 + Math.floor(index / 3) * 150 })];
    });
    const definition = fromFlow(
      made,
      made.slice(1).map((node, index) => ({ id: crypto.randomUUID(), source: made[index].id, target: node.id })),
    );
    const result = await action.run(
      () => post<Pipeline>('/net/pipelines', { project_id: workspace.projectId, name: newName, definition }),
      'Networking workflow created.',
    );
    if (result) {
      setPipelineId(result.id);
      setNewOpen(false);
    }
  }

  if (!workspace.projectId)
    return (
      <>
        <PageHeader eyebrow="XAIFLOW NET" title="Workflow Studio" description="Build visual packet-to-report networking pipelines." />
        <div className="card">
          <Empty title="Select a project" description="Choose a project in the sidebar to build networking workflows." />
        </div>
      </>
    );

  return (
    <div className="pipeline-page">
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Network Workflow Studio"
        description="Compose capture → analysis → flows → report pipelines on the shared execution engine."
        actions={
          <Button variant="secondary" onClick={() => setNewOpen(true)}>
            <Plus size={16} aria-hidden="true" /> New workflow
          </Button>
        }
      />
      <Notice error={action.error} success={action.success} />
      {pipelines.isLoading || catalog.isLoading ? (
        <Loading label="Loading workflow studio" />
      ) : !current ? (
        <div className="card">
          <Empty
            title="Build your first network workflow"
            description="Start from a template: packet intelligence or an anomaly-detection dataset."
            action={<Button onClick={() => setNewOpen(true)}>Create workflow</Button>}
          />
        </div>
      ) : (
        <>
          <div className="editor-toolbar">
            <div className="editor-identity">
              <GitBranch size={18} aria-hidden="true" />
              <select value={currentId ?? ''} onChange={(event) => setPipelineId(event.target.value)}>
                {pipelines.data?.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="editor-toolbar-actions">
              <Button variant="secondary" onClick={() => void action.run(save, 'Workflow saved.')}>
                <Save size={15} aria-hidden="true" /> Save
              </Button>
              <Button variant="secondary" onClick={() => void validate()}>
                <CheckCircle2 size={15} aria-hidden="true" /> Validate
              </Button>
              <Button onClick={() => void execute()} loading={running}>
                <CirclePlay size={15} aria-hidden="true" /> {running ? 'Running' : 'Run workflow'}
              </Button>
            </div>
          </div>
          <div className="editor-layout">
            <aside className="node-palette palette-visible" aria-label="Node library">
              <div className="palette-heading">
                <strong>Node library</strong>
                <span>{catalog.data?.length}</span>
              </div>
              <div className="palette-scroll">
                {Array.from(new Set(catalog.data?.map((item) => item.category))).map((category) => (
                  <div key={category} className="palette-category">
                    <span>{category}</span>
                    {catalog.data
                      ?.filter((item) => item.category === category)
                      .map((item) => (
                        <button key={item.type} onClick={() => addStage(item)} title={item.description}>
                          <span className="palette-dot" />
                          <span>{item.label}</span>
                          <Plus size={14} aria-hidden="true" />
                        </button>
                      ))}
                  </div>
                ))}
              </div>
            </aside>
            <div className="flow-container">
              <ReactFlow<FlowNode>
                nodes={liveNodes}
                edges={edges}
                nodeTypes={nodeTypes}
                onNodesChange={(changes) => {
                  nodesChange(changes);
                  if (changes.some((change) => change.type !== 'select' && change.type !== 'dimensions')) setValidation(null);
                }}
                onEdgesChange={(changes) => {
                  edgesChange(changes);
                  if (changes.some((change) => change.type !== 'select')) setValidation(null);
                }}
                onConnect={connect}
                onNodeClick={(_, node) => setSelectedNode(node.id)}
                onPaneClick={() => setSelectedNode(null)}
                fitView
                minZoom={0.3}
                maxZoom={1.8}
                defaultEdgeOptions={{ type: 'smoothstep', style: { stroke: 'var(--pipeline-edge, #8da8b1)', strokeWidth: 1.8 } }}
                deleteKeyCode={['Backspace', 'Delete']}
              >
                <Background variant={BackgroundVariant.Dots} gap={20} size={1} color="var(--pipeline-grid, #ccd6df)" />
                <Controls position="bottom-left" />
                <MiniMap position="bottom-right" pannable zoomable />
              </ReactFlow>
              {!nodes.length && (
                <div className="canvas-empty">
                  <GitBranch size={30} aria-hidden="true" />
                  <strong>Add a capture source to begin.</strong>
                </div>
              )}
            </div>
            {activeNode && (
              <NetNodeConfig
                key={activeNode.id}
                node={activeNode}
                captures={captures.data ?? []}
                update={(label, parameters) => {
                  setNodes((prev) =>
                    prev.map((node) => (node.id === activeNode.id ? { ...node, data: { ...node.data, label, parameters } } : node)),
                  );
                  setValidation(null);
                }}
                remove={() => {
                  setNodes((prev) => prev.filter((node) => node.id !== activeNode.id));
                  setEdges((prev) => prev.filter((edge) => edge.source !== activeNode.id && edge.target !== activeNode.id));
                  setSelectedNode(null);
                  setValidation(null);
                }}
                close={() => setSelectedNode(null)}
              />
            )}
          </div>
          {validation && !validation.valid && (
            <div className="validation-result validation-invalid" role="alert">
              <div>
                <TriangleAlert size={17} aria-hidden="true" />
                <strong>{validation.errors.length} validation issue(s)</strong>
              </div>
              <ul>
                {validation.errors.map((error, index) => (
                  <li key={index}>
                    <span className="mono">{error.code}</span> {error.message}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {validation?.valid && (
            <div className="validation-result validation-valid" role="status">
              <div>
                <CheckCircle2 size={17} aria-hidden="true" />
                <strong>Workflow valid · {validation.order?.length ?? nodes.length} nodes in execution order</strong>
              </div>
            </div>
          )}
          {run.data && showRun && <RunPanel run={run.data} close={() => setShowRun(false)} />}
        </>
      )}
      {newOpen && (
        <Modal title="Create a network workflow" onClose={() => setNewOpen(false)}>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void createPipeline();
            }}
          >
            <Field label="Workflow name">
              <input value={newName} onChange={(event) => setNewName(event.target.value)} required placeholder="e.g. PCAP intelligence" />
            </Field>
            <Field label="Template">
              <select value={template} onChange={(event) => setTemplate(event.target.value)}>
                <option value="packet_intelligence">Packet intelligence (capture → report)</option>
                <option value="anomaly_dataset">Anomaly dataset (capture → flows → export)</option>
                <option value="blank">Blank canvas</option>
              </select>
            </Field>
            <Notice error={action.error} />
            <div className="form-actions">
              <Button type="button" variant="secondary" onClick={() => setNewOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" loading={action.pending} disabled={!newName}>
                Create workflow
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
