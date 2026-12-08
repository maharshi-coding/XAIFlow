import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Boxes, Brain, ScanEye, Share2 } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { useAction } from '../../hooks/useAction';
import { api, post, scoped } from '../../services/api';
import type { Dataset, Explanation, Metrics } from '../../types/domain';
import { Badge, Button, Card, Empty, Field, Notice, PageHeader } from '../../components/ui';
import { ConfusionMatrix, ContributionChart, MetricsGrid } from '../../components/charts';

interface TrainResult {
  model_type: string;
  framework: string;
  split: { method: string; train_rows: number; test_rows: number; classes: string[]; leakage_controls: string[] };
  metrics: Metrics & { false_positives?: number; false_negatives?: number; flagged_anomalies?: number };
  baseline_metrics: { accuracy: number; strategy: string } | null;
  comparison: { accuracy_delta: number; model_better: boolean } | null;
  explanation: Explanation | null;
  local_explanations: (Explanation & { actual?: unknown })[];
  notes: string[];
  dataset: { name: string };
}

export default function NetIntelligence() {
  const workspace = useWorkspace();
  const action = useAction();
  const [datasetId, setDatasetId] = useState('');
  const [modelType, setModelType] = useState('random_forest');
  const [result, setResult] = useState<TrainResult | null>(null);

  const datasets = useQuery({
    queryKey: ['datasets', workspace.projectId],
    queryFn: () => api<Dataset[]>(scoped('/datasets', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const networkDatasets = (datasets.data ?? []).filter(
    (d) => d.target_column === 'condition' || d.columns.some((c) => c.name === 'flow_duration' || c.name === 'throughput_mbps'),
  );

  async function train() {
    if (!datasetId) return;
    const outcome = await action.run(
      () => post<TrainResult>('/net/intelligence/train', { dataset_id: datasetId, model_type: modelType }),
      'Model trained and explained within XAIFlow Net.',
    );
    if (outcome) setResult(outcome);
  }

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Network Intelligence & Explainable Diagnostics"
        description="Classify network conditions from flow features and explain each decision — reusing the XAIFlow ML/XAI engine, without leaving the Net workspace."
      />
      {!workspace.projectId ? (
        <Card>
          <Empty title="Select a project" description="Choose a project in the sidebar to train network classifiers." />
        </Card>
      ) : (
        <>
          <Card title="Train & explain" subtitle="Reuses the shared ML adapters, evaluation and SHAP on a network dataset.">
            <div className="routing-controls">
              <Field label="Dataset">
                <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
                  <option value="">Select a network dataset…</option>
                  {networkDatasets.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.row_count} rows)
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Model">
                <select value={modelType} onChange={(e) => setModelType(e.target.value)}>
                  <option value="random_forest">Random Forest</option>
                  <option value="logistic_regression">Logistic Regression</option>
                  <option value="decision_tree">Decision Tree</option>
                  <option value="isolation_forest">Isolation Forest (anomaly)</option>
                </select>
              </Field>
              <Button onClick={() => void train()} loading={action.pending} disabled={!datasetId}>
                <Brain size={15} aria-hidden="true" /> Train & explain
              </Button>
            </div>
            <Notice error={action.error} success={action.success} />
            {!networkDatasets.length && (
              <p className="muted small">
                No network datasets yet. Build one in the Experiment Lab, or export flows from a capture.
              </p>
            )}
          </Card>

          {result && (
            <>
              <Card title={`${result.model_type.replace(/_/g, ' ')} · ${result.dataset.name}`} subtitle={`Split: ${result.split.method} (${result.split.train_rows} train / ${result.split.test_rows} test rows)`}>
                <MetricsGrid metrics={result.metrics} />
                {result.comparison && (
                  <p className="route-result">
                    Model accuracy vs majority-class baseline:{' '}
                    <strong className={result.comparison.model_better ? 'teal' : ''}>
                      {result.comparison.accuracy_delta >= 0 ? '+' : ''}
                      {(result.comparison.accuracy_delta * 100).toFixed(1)}%
                    </strong>{' '}
                    (baseline {((result.baseline_metrics?.accuracy ?? 0) * 100).toFixed(1)}%)
                  </p>
                )}
                <div className="leakage-controls">
                  {result.split.leakage_controls.map((note, i) => (
                    <p key={i} className="small muted">
                      <Badge status="completed" /> {note}
                    </p>
                  ))}
                </div>
              </Card>

              {result.metrics.confusion_matrix && <ConfusionMatrix metrics={result.metrics} />}

              {result.explanation?.global_importance && (
                <Card title="Global feature importance (SHAP)" subtitle="Which network features drive the classifier overall.">
                  <ContributionChart data={result.explanation.global_importance} signed={false} />
                  <p className="small muted">{String(result.explanation.notice ?? '')}</p>
                </Card>
              )}

              {!!result.local_explanations.length && (
                <Card title="Per-prediction explanations (SHAP local)" subtitle="Why individual flows were classified as they were.">
                  {result.local_explanations.map((local, index) => (
                    <div key={index} className="local-explanation">
                      <p>
                        Predicted <Badge status="active" /> <strong>{String(local.predicted_class)}</strong>
                        {local.actual !== undefined && <> · actual <strong>{String(local.actual)}</strong></>}
                        {typeof local.confidence === 'number' && <> · score {(local.confidence * 100).toFixed(1)}%</>}
                      </p>
                      <ContributionChart data={local.feature_contributions ?? []} />
                    </div>
                  ))}
                </Card>
              )}

              {!!result.notes.length && (
                <Card title="Notes">
                  {result.notes.map((note, i) => (
                    <p key={i} className="small muted">• {note}</p>
                  ))}
                </Card>
              )}
            </>
          )}

          <Card title="How the integrated workflow works">
            <ol className="flow-steps">
              <li>
                <Boxes size={18} aria-hidden="true" />
                <div><strong>Labelled dataset</strong><p>From the Experiment Lab (controlled conditions) or exported capture flows.</p></div>
              </li>
              <li>
                <Share2 size={18} aria-hidden="true" />
                <div><strong>Train on the shared ML engine</strong><p>Leakage-safe split, train-only preprocessing, metrics vs a rule-based baseline.</p></div>
              </li>
              <li>
                <ScanEye size={18} aria-hidden="true" />
                <div><strong>Explain with SHAP</strong><p>Attributions link each diagnosis to features like retransmissions or RTT — contributing evidence, not proven causation.</p></div>
              </li>
            </ol>
          </Card>
        </>
      )}
    </>
  );
}
