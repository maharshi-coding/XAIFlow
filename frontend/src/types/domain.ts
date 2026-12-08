export type JsonValue =
  string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };
export type Parameters = Record<string, JsonValue>;
export interface Project {
  id: string;
  name: string;
  description: string;
  created_at: string;
  updated_at?: string;
  status?: string;
}
export interface ColumnStat {
  name: string;
  dtype: string;
  missing: number;
  unique: number;
}
export interface DatasetStatistics {
  missing_values: number;
  numeric: Record<string, Record<string, number | null>>;
  class_distribution: Record<string, number>;
}
export interface Dataset {
  id: string;
  project_id: string;
  name: string;
  filename?: string;
  row_count: number;
  column_count: number;
  target_column: string | null;
  columns: ColumnStat[];
  preview?: Record<string, JsonValue>[];
  statistics?: DatasetStatistics;
  checksum?: string;
  created_at: string;
}
export interface PipelineNode {
  id: string;
  type: string;
  label: string;
  parameters: Parameters;
  position: { x: number; y: number };
}
export interface PipelineEdge {
  id: string;
  source: string;
  target: string;
}
export interface Definition {
  nodes: PipelineNode[];
  edges: PipelineEdge[];
}
export interface Pipeline {
  id: string;
  project_id: string;
  name: string;
  description?: string;
  definition: Definition;
  created_at: string;
  updated_at?: string;
  version?: number;
}
export interface CatalogNode {
  type: string;
  label: string;
  category: string;
  description?: string;
  defaults?: Parameters;
  parameters?: Parameters;
  schema?: Record<string, unknown>;
}
export interface ValidationIssue {
  node_id?: string;
  code: string;
  message: string;
}
export interface Validation {
  valid: boolean;
  errors: ValidationIssue[];
  order?: string[];
}
export interface FeatureContribution {
  feature: string;
  value?: JsonValue;
  contribution?: number;
  importance?: number;
}
export interface Explanation {
  method: string;
  explainer?: string;
  scope?: string;
  sample_index?: number;
  prediction?: JsonValue;
  predicted_class?: JsonValue;
  probability?: number;
  confidence?: number;
  contributions?: FeatureContribution[];
  feature_contributions?: FeatureContribution[];
  features?: FeatureContribution[];
  global_importance?: FeatureContribution[];
  local?: Explanation[];
  global?: FeatureContribution[];
  [key: string]: unknown;
}
export interface NodeRun {
  id?: string;
  node_id: string;
  node_type?: string;
  label?: string;
  status: string;
  started_at?: string;
  finished_at?: string;
  duration?: number;
  error?: string;
  output?: Parameters;
}
export interface LogEntry {
  timestamp?: string;
  level?: string;
  message: string;
  node_id?: string;
}
export interface Artifact {
  id?: string;
  name?: string;
  type?: string;
  kind?: string;
  path?: string;
  url?: string;
  download_url?: string;
  size_bytes?: number;
}
export interface Metrics {
  accuracy?: number;
  precision?: number;
  recall?: number;
  f1?: number;
  roc_auc?: number | null;
  confusion_matrix?: number[][];
  classes?: JsonValue[];
  roc_curve?: { fpr: number[]; tpr: number[] };
  class_distribution?: Record<string, number>;
  prediction_distribution?: Record<string, number>;
  [key: string]: JsonValue | undefined;
}
export interface Run {
  id: string;
  project_id: string;
  pipeline_id: string;
  pipeline_name?: string;
  dataset_id?: string;
  dataset_name?: string;
  model_type?: string;
  status: string;
  created_at: string;
  started_at?: string;
  finished_at?: string;
  duration?: number;
  error?: string;
  metrics: Metrics;
  node_runs?: NodeRun[];
  logs?: (LogEntry | string)[];
  explanations?: Explanation[];
  artifacts?: Artifact[];
  definition?: Definition;
  parameters?: Parameters;
  preprocessing?: Parameters[];
  model_id?: string;
  environment?: Parameters;
  result?: {
    training_history?: { epoch: number; loss: number; accuracy?: number }[];
    training_duration?: number;
  };
}
export interface RegisteredModel {
  id: string;
  project_id: string;
  name: string;
  version: number;
  algorithm: string;
  framework: string;
  status: string;
  run_id: string;
  dataset_id?: string;
  pipeline_id?: string;
  created_at: string;
  metrics: Metrics;
  parameters?: Parameters;
  artifact_path?: string;
  explanations?: Explanation[];
  deployment_history?: Deployment[];
  deployments?: Deployment[];
  preprocessing?: Parameters[];
  input_schema?: ColumnStat[];
  baseline?: Parameters;
}
export interface Deployment {
  id: string;
  project_id: string;
  model_id: string;
  name: string;
  status: string;
  created_at: string;
  model_name?: string;
  model_version?: number;
  explanation_method?: string;
  feature_names?: string[];
  example_input?: Record<string, JsonValue>;
  endpoint?: string;
  predict_url?: string;
  model?: RegisteredModel;
  drift_threshold?: number;
  degradation_threshold?: number;
}
export interface Prediction {
  prediction: JsonValue;
  probabilities: Record<string, number>;
  confidence: number;
  explanation?: Explanation;
}
export interface PredictionResponse {
  predictions: Prediction[];
  model_id?: string;
  model_version?: number;
  latency_ms?: number;
  request_id?: string;
  metadata?: Record<string, unknown>;
  [key: string]: unknown;
}
export interface MonitoringPoint {
  created_at: string;
  request_count?: number;
  avg_latency_ms?: number;
  error_count?: number;
  drift_score?: number;
  [key: string]: unknown;
}
export interface DriftFeature {
  feature: string;
  psi: number;
  baseline_mean?: number;
  current_mean?: number;
  threshold?: number;
  drifted?: boolean;
}
export interface Monitoring {
  deployment_id: string;
  request_count: number;
  prediction_count?: number;
  avg_latency_ms: number;
  error_count: number;
  error_rate?: number;
  prediction_distribution?: Record<string, number>;
  history?: MonitoringPoint[];
  features?: DriftFeature[];
  drift_score?: number;
  drift_threshold?: number;
  baseline?: Parameters;
  performance?: Metrics;
  accuracy?: number;
  baseline_accuracy?: number;
  degradation?: number;
  alerts?: Alert[];
  [key: string]: unknown;
}
export interface Alert {
  id: string;
  project_id: string;
  deployment_id?: string;
  run_id?: string;
  kind?: string;
  type?: string;
  severity: string;
  status: string;
  message: string;
  created_at: string;
  details?: Parameters;
  title?: string;
  description?: string;
  source?: string;
  metric?: string;
  threshold?: number | null;
  observed_value?: number | null;
}
export interface Backup {
  id: string;
  project_id: string;
  created_at: string;
  name?: string;
  size_bytes?: number;
  status?: string;
  manifest?: Parameters;
}
export interface Overview {
  counts: Record<string, number>;
  recent_runs: Run[];
  recent_alerts: Alert[];
  projects?: Project[];
  model_performance?: RegisteredModel[];
  deployments?: Deployment[];
}

// ---------------------------------------------------------------- XAIFlow Net
export interface CapabilityInfo {
  available: boolean;
  note?: string;
  distro?: string | null;
}
export interface Capabilities {
  capabilities: Record<string, CapabilityInfo>;
  providers: Record<string, boolean>;
}
export interface CaptureSummary {
  packet_count: number;
  protocol_distribution: Record<string, number>;
  transport_distribution: Record<string, number>;
  total_bytes: number;
  capture_duration: number;
  average_packet_size?: number;
  endpoints: { address: string; packets: number }[];
  conversations: number;
  format?: string;
  synthetic?: boolean;
  scenario?: string;
}
export interface NetCapture {
  id: string;
  project_id: string;
  name: string;
  source: string;
  label?: string | null;
  format: string;
  packet_count: number;
  size_bytes: number;
  summary: CaptureSummary;
  created_at: string;
}
export interface PacketLayer {
  protocol: string;
  fields: Record<string, JsonValue>;
}
export interface DecodedPacket {
  number: number;
  timestamp: number;
  time_relative: number;
  length: number;
  captured_length: number;
  protocol: string;
  transport?: string | null;
  source?: string | null;
  destination?: string | null;
  src_port?: number | null;
  dst_port?: number | null;
  info: string;
  tcp_flags?: Record<string, boolean>;
  layers: PacketLayer[];
}
export interface PacketPage {
  total: number;
  offset: number;
  limit: number;
  summary: CaptureSummary;
  packets: DecodedPacket[];
}
export interface Evidence {
  value: number | null;
  provenance: string;
  provenance_label: string;
  unit: string;
  method: string;
  note: string;
}
export interface Flow {
  index: number;
  src_ip: string;
  src_port: number;
  dst_ip: string;
  dst_port: number;
  transport: string;
  protocol: string;
  packet_count: number;
  start_time: number;
  end_time: number;
  features: Record<string, number | null>;
  evidence: Record<string, Evidence>;
}
export interface FlowResponse {
  capture_id: string;
  flow_count: number;
  flows: Flow[];
}
export interface PerformanceReport {
  packet_count: number;
  flow_count: number;
  total_bytes: number;
  duration: number;
  metrics: Record<string, Evidence>;
  throughput_timeline: { t: number; bytes: number; bits_per_second: number }[];
}
export interface NetInterface {
  name?: string;
  ip?: string;
  prefix?: number;
  gateway?: string;
}
export interface NetDevice {
  id: string;
  name: string;
  type: string;
  interfaces: NetInterface[];
}
export interface NetLink {
  id: string;
  source: string;
  target: string;
  delay_ms: number;
  bandwidth_mbps: number;
  loss_pct: number;
  queue?: number;
  up: boolean;
}
export interface TopologyDef {
  devices: NetDevice[];
  links: NetLink[];
}
export interface TopologyValidation {
  valid: boolean;
  errors: { ref?: string; code: string; message: string }[];
  warnings: { ref?: string; code: string; message: string }[];
}
export interface Topology {
  id: string;
  project_id: string;
  name: string;
  description: string;
  definition: TopologyDef;
  validation: TopologyValidation;
  created_at: string;
}
export interface RouteResult {
  reachable: boolean;
  path?: string[];
  hops?: number;
  total_delay_ms?: number | null;
  reason?: string;
}
export interface LinkFailureResult {
  link_id: string;
  before: RouteResult;
  after: RouteResult;
  path_changed: boolean;
  still_reachable: boolean;
  note: string;
}
export interface SubnetResult {
  cidr: string;
  network_address: string;
  broadcast_address?: string;
  netmask?: string;
  prefix_length: number;
  total_addresses: number;
  usable_hosts?: number;
  first_usable?: string | null;
  last_usable?: string | null;
}
export interface VlsmResult {
  base: string;
  allocations: (SubnetResult & { name: string; required_hosts: number })[];
}
export interface StatSummary {
  mean: number;
  median: number;
  std: number;
  min: number;
  max: number;
  n: number;
  ci95?: [number, number];
  ci_note?: string;
}
export interface ExperimentTrial {
  provider: string;
  protocol: string;
  configured: Record<string, JsonValue>;
  measured: Record<string, number | null>;
  note?: string;
  error?: string | null;
}
export interface NetExperiment {
  id: string;
  project_id: string;
  name: string;
  protocol: string;
  provider: string;
  config: Record<string, JsonValue>;
  trials: ExperimentTrial[];
  statistics: Record<string, StatSummary>;
  created_at: string;
}
export interface ExperimentComparison {
  labels: string[];
  configs: Record<string, JsonValue>[];
  rows: { metric: string; values: (number | null)[] }[];
}
