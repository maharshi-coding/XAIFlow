import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { FileDown, FileJson, FileText } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { useAction } from '../../hooks/useAction';
import { api, post, scoped } from '../../services/api';
import type { Dataset, FlowResponse, NetCapture, PerformanceReport } from '../../types/domain';
import { Button, Card, Empty, Field, Loading, Notice, PageHeader } from '../../components/ui';
import { EvidenceTable } from '../../features/net/evidence';

function download(filename: string, content: string, type: string) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export default function NetReports() {
  const workspace = useWorkspace();
  const pdfAction = useAction();
  const [captureId, setCaptureId] = useState('');
  const [pdfDatasetId, setPdfDatasetId] = useState('');
  const [pdf, setPdf] = useState<{ download_url: string; name: string; included: Record<string, unknown> } | null>(null);
  const captures = useQuery({
    queryKey: ['net-captures', workspace.projectId],
    queryFn: () => api<NetCapture[]>(scoped('/net/captures', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const datasets = useQuery({
    queryKey: ['datasets', workspace.projectId],
    queryFn: () => api<Dataset[]>(scoped('/datasets', workspace.projectId)),
    enabled: !!workspace.projectId,
  });

  async function generatePdf() {
    if (!workspace.projectId) return;
    const result = await pdfAction.run(
      () =>
        post<{ download_url: string; name: string; included: Record<string, unknown> }>('/net/reports/generate', {
          project_id: workspace.projectId,
          dataset_id: pdfDatasetId || null,
        }),
      'Research report generated.',
    );
    if (result) {
      setPdf(result);
      window.open(result.download_url, '_blank'); // already an /api/v1/... path
    }
  }
  const capture = captures.data?.find((item) => item.id === captureId);
  const performance = useQuery({
    queryKey: ['net-performance', captureId],
    queryFn: () => api<PerformanceReport>(`/net/captures/${captureId}/performance`),
    enabled: !!captureId,
  });
  const flows = useQuery({
    queryKey: ['net-flows', captureId],
    queryFn: () => api<FlowResponse>(`/net/captures/${captureId}/flows`),
    enabled: !!captureId,
  });

  function buildReport() {
    return {
      report: 'XAIFlow Net — Network Diagnostic Report',
      generated_at: new Date().toISOString(),
      capture: capture ? { id: capture.id, name: capture.name, source: capture.source, packets: capture.packet_count } : null,
      summary: capture?.summary,
      performance: performance.data,
      flows: flows.data?.flows,
      provenance_note:
        'Measured and derived values are tagged with provenance. Unavailable metrics are reported as such, never fabricated.',
    };
  }

  function exportHtml() {
    const report = buildReport();
    const html = `<!doctype html><html><head><meta charset="utf-8"><title>${report.report}</title>
<style>body{font-family:system-ui,sans-serif;margin:40px;color:#102a30}h1{font-size:22px}table{border-collapse:collapse;width:100%;margin:12px 0}td,th{border:1px solid #cbd5d9;padding:6px 10px;font-size:13px;text-align:left}code{background:#eef3f4;padding:2px 5px;border-radius:4px}</style>
</head><body>
<h1>${report.report}</h1>
<p>Generated ${report.generated_at}</p>
<h2>Capture</h2><p>${capture?.name ?? ''} — ${capture?.packet_count ?? 0} packets (${capture?.source ?? ''})</p>
<h2>Performance metrics</h2>
<table><tr><th>Metric</th><th>Value</th><th>Provenance</th><th>Note</th></tr>
${Object.entries(performance.data?.metrics ?? {})
  .map(
    ([key, ev]) =>
      `<tr><td>${key}</td><td>${ev.value ?? '—'} ${ev.unit}</td><td>${ev.provenance_label}</td><td>${ev.note}</td></tr>`,
  )
  .join('')}
</table>
<p><em>${report.provenance_note}</em></p>
</body></html>`;
    download(`${capture?.name ?? 'network-report'}.html`, html, 'text/html');
  }

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Reports"
        description="Assemble a reproducible, provenance-tagged diagnostic report and export it."
      />
      {!workspace.projectId ? (
        <Card>
          <Empty title="Select a project" description="Choose a project in the sidebar to build reports." />
        </Card>
      ) : (
        <>
          <Card title="Academic research report (PDF)" subtitle="Server-generated from saved captures, experiments and an optional trained classifier.">
            <div className="routing-controls">
              <Field label="Include ML dataset (optional)">
                <select value={pdfDatasetId} onChange={(e) => setPdfDatasetId(e.target.value)}>
                  <option value="">None (captures + experiments only)</option>
                  {(datasets.data ?? [])
                    .filter((d) => d.target_column === 'condition' || d.columns.some((c) => c.name === 'throughput_mbps'))
                    .map((d) => (
                      <option key={d.id} value={d.id}>{d.name}</option>
                    ))}
                </select>
              </Field>
              <Button onClick={() => void generatePdf()} loading={pdfAction.pending}>
                <FileDown size={15} aria-hidden="true" /> Generate PDF report
              </Button>
            </div>
            <Notice error={pdfAction.error} success={pdfAction.success} />
            {pdf && (
              <p className="built-dataset">
                Generated <strong>{pdf.name}</strong> — included {String(pdf.included.captures)} capture(s),{' '}
                {String(pdf.included.experiments)} experiment(s){pdf.included.intelligence ? ', ML + SHAP' : ''}.{' '}
                <a className="text-link" href={pdf.download_url} target="_blank" rel="noreferrer">Download again</a>
              </p>
            )}
          </Card>
          <Card
            action={
              <div className="row-actions">
                <Button variant="secondary" disabled={!captureId} onClick={() => download(`${capture?.name ?? 'report'}.json`, JSON.stringify(buildReport(), null, 2), 'application/json')}>
                  <FileJson size={15} aria-hidden="true" /> JSON
                </Button>
                <Button variant="secondary" disabled={!captureId} onClick={exportHtml}>
                  <FileText size={15} aria-hidden="true" /> HTML
                </Button>
              </div>
            }
          >
            <label className="inline-field">
              <span>Capture</span>
              <select value={captureId} onChange={(event) => setCaptureId(event.target.value)}>
                <option value="">Select a capture…</option>
                {captures.data?.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
          </Card>
          {captureId &&
            (performance.isLoading ? (
              <Loading label="Assembling report" />
            ) : (
              <>
                <Card title="Report preview" subtitle={`${capture?.name ?? ''} · ${capture?.packet_count ?? 0} packets`}>
                  <div className="report-meta">
                    <span>
                      Flows <strong>{flows.data?.flow_count ?? '…'}</strong>
                    </span>
                    <span>
                      Duration <strong>{performance.data?.duration ?? 0} s</strong>
                    </span>
                    <span>
                      Total bytes <strong>{performance.data?.total_bytes ?? 0}</strong>
                    </span>
                  </div>
                </Card>
                {performance.data && (
                  <Card title="Performance metrics with provenance">
                    <EvidenceTable metrics={performance.data.metrics} />
                  </Card>
                )}
              </>
            ))}
        </>
      )}
    </>
  );
}
