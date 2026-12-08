import type { Evidence } from '../../types/domain';

const TONE: Record<string, string> = {
  observed: 'green',
  derived: 'teal',
  simulated: 'amber',
  user_configured: 'gray',
  model_predicted: 'teal',
  estimated: 'amber',
  ai_generated: 'amber',
  unavailable: 'red',
};

export function ProvenanceTag({ provenance, label }: { provenance: string; label?: string }) {
  return (
    <span className={`prov-tag prov-${TONE[provenance] ?? 'gray'}`}>
      {label ?? provenance.replace('_', ' ')}
    </span>
  );
}

function formatValue(value: number | null, unit: string): string {
  if (value === null || value === undefined) return '—';
  const abs = Math.abs(value);
  const text =
    abs !== 0 && (abs < 0.001 || abs >= 1_000_000)
      ? value.toExponential(2)
      : Number.isInteger(value)
        ? String(value)
        : value.toFixed(abs < 1 ? 4 : 2);
  return unit ? `${text} ${unit}` : text;
}

export function EvidenceValue({ evidence }: { evidence: Evidence }) {
  const unavailable = evidence.provenance === 'unavailable' || evidence.value === null;
  return (
    <span className="evidence-value" title={evidence.note || evidence.method}>
      <strong className={unavailable ? 'muted' : ''}>{formatValue(evidence.value, evidence.unit)}</strong>
      <ProvenanceTag provenance={evidence.provenance} label={evidence.provenance_label} />
    </span>
  );
}

export function EvidenceTable({ metrics }: { metrics: Record<string, Evidence> }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            <th>Value</th>
            <th>Provenance</th>
            <th>Method / limitation</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(metrics).map(([key, evidence]) => (
            <tr key={key}>
              <td>{key.replace(/_/g, ' ')}</td>
              <td className="mono">{formatValue(evidence.value, evidence.unit)}</td>
              <td>
                <ProvenanceTag provenance={evidence.provenance} label={evidence.provenance_label} />
              </td>
              <td className="muted small">{evidence.note || evidence.method}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
