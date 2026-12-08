import { useState } from 'react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Binary, Calculator, Gauge, Waves } from 'lucide-react';
import { useAction } from '../../hooks/useAction';
import { post } from '../../services/api';
import { Button, Card, Field, Notice, PageHeader } from '../../components/ui';

type Tab = 'physical' | 'error' | 'congestion';

interface JsonResult {
  [key: string]: unknown;
}

function ResultTable({ data }: { data: JsonResult }) {
  return (
    <div className="table-scroll" style={{ marginTop: 12 }}>
      <table>
        <tbody>
          {Object.entries(data)
            .filter(([, v]) => typeof v !== 'object')
            .map(([key, value]) => (
              <tr key={key}>
                <td>{key.replace(/_/g, ' ')}</td>
                <td className="mono">{String(value)}</td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}

function PhysicalTab() {
  const action = useAction();
  const [shannon, setShannon] = useState({ bandwidth_hz: 3000, snr_db: 30 });
  const [shannonResult, setShannonResult] = useState<JsonResult | null>(null);
  const [nyquist, setNyquist] = useState({ bandwidth_hz: 3000, levels: 4 });
  const [nyquistResult, setNyquistResult] = useState<JsonResult | null>(null);
  const [delays, setDelays] = useState({ packet_bits: 12000, rate_bps: 1000000, distance_m: 2000000, speed_mps: 2e8, rtt_s: 0.05 });
  const [delayResult, setDelayResult] = useState<JsonResult | null>(null);

  return (
    <div className="grid-two">
      <Card title="Channel capacity" subtitle="Shannon–Hartley theoretical bound: C = B·log₂(1+SNR).">
        <div className="grid-two">
          <Field label="Bandwidth (Hz)">
            <input type="number" value={shannon.bandwidth_hz} onChange={(e) => setShannon({ ...shannon, bandwidth_hz: Number(e.target.value) })} />
          </Field>
          <Field label="SNR (dB)">
            <input type="number" value={shannon.snr_db} onChange={(e) => setShannon({ ...shannon, snr_db: Number(e.target.value) })} />
          </Field>
        </div>
        <Button onClick={() => void action.run(async () => setShannonResult(await post('/net/dcn/shannon', shannon)))}>
          <Calculator size={15} aria-hidden="true" /> Compute Shannon capacity
        </Button>
        {shannonResult && <ResultTable data={shannonResult} />}
      </Card>
      <Card title="Nyquist bit-rate" subtitle="Noiseless maximum: R = 2·B·log₂(L).">
        <div className="grid-two">
          <Field label="Bandwidth (Hz)">
            <input type="number" value={nyquist.bandwidth_hz} onChange={(e) => setNyquist({ ...nyquist, bandwidth_hz: Number(e.target.value) })} />
          </Field>
          <Field label="Signal levels (L)">
            <input type="number" min={2} value={nyquist.levels} onChange={(e) => setNyquist({ ...nyquist, levels: Number(e.target.value) })} />
          </Field>
        </div>
        <Button onClick={() => void action.run(async () => setNyquistResult(await post('/net/dcn/nyquist', nyquist)))}>
          <Calculator size={15} aria-hidden="true" /> Compute Nyquist rate
        </Button>
        {nyquistResult && <ResultTable data={nyquistResult} />}
      </Card>
      <Card title="Delays & bandwidth-delay product" subtitle="Transmission, propagation, and bits-in-flight.">
        <div className="grid-two">
          <Field label="Packet (bits)">
            <input type="number" value={delays.packet_bits} onChange={(e) => setDelays({ ...delays, packet_bits: Number(e.target.value) })} />
          </Field>
          <Field label="Rate (bps)">
            <input type="number" value={delays.rate_bps} onChange={(e) => setDelays({ ...delays, rate_bps: Number(e.target.value) })} />
          </Field>
          <Field label="Distance (m)">
            <input type="number" value={delays.distance_m} onChange={(e) => setDelays({ ...delays, distance_m: Number(e.target.value) })} />
          </Field>
          <Field label="RTT (s)">
            <input type="number" step="0.001" value={delays.rtt_s} onChange={(e) => setDelays({ ...delays, rtt_s: Number(e.target.value) })} />
          </Field>
        </div>
        <Button onClick={() => void action.run(async () => setDelayResult(await post('/net/dcn/delays', delays)))}>
          <Calculator size={15} aria-hidden="true" /> Compute delays
        </Button>
        {delayResult && (
          <div className="report-meta" style={{ marginTop: 12 }}>
            <span>Transmission <strong>{((delayResult.transmission as JsonResult)?.milliseconds as number)?.toFixed(3)} ms</strong></span>
            <span>Propagation <strong>{((delayResult.propagation as JsonResult)?.milliseconds as number)?.toFixed(3)} ms</strong></span>
            <span>BDP <strong>{((delayResult.bandwidth_delay_product as JsonResult)?.kilobytes as number)?.toFixed(2)} KB</strong></span>
          </div>
        )}
      </Card>
      <Notice error={action.error} />
    </div>
  );
}

function ErrorDetectionTab() {
  const action = useAction();
  const [operation, setOperation] = useState<'parity' | 'checksum' | 'crc'>('crc');
  const [bits, setBits] = useState('1101011111');
  const [generator, setGenerator] = useState('10011');
  const [dataHex, setDataHex] = useState('45000030');
  const [result, setResult] = useState<JsonResult | null>(null);

  async function run() {
    const body: JsonResult = { operation };
    if (operation === 'parity') body.bits = bits;
    else if (operation === 'checksum') body.data_hex = dataHex;
    else {
      body.bits = bits;
      body.generator = generator;
    }
    setResult(await action.run(async () => post('/net/dcn/error-detection', body)) ?? null);
  }

  return (
    <Card title="Error detection" subtitle="Parity, Internet checksum (RFC 1071), and CRC polynomial division.">
      <Field label="Method">
        <select value={operation} onChange={(e) => setOperation(e.target.value as typeof operation)}>
          <option value="crc">CRC (polynomial division)</option>
          <option value="checksum">Internet checksum</option>
          <option value="parity">Parity bit</option>
        </select>
      </Field>
      {operation === 'checksum' ? (
        <Field label="Data (hex)">
          <input value={dataHex} onChange={(e) => setDataHex(e.target.value)} placeholder="45000030" />
        </Field>
      ) : (
        <div className="grid-two">
          <Field label="Message bits">
            <input value={bits} onChange={(e) => setBits(e.target.value)} placeholder="1101011111" />
          </Field>
          {operation === 'crc' && (
            <Field label="Generator">
              <input value={generator} onChange={(e) => setGenerator(e.target.value)} placeholder="10011" />
            </Field>
          )}
        </div>
      )}
      <Button onClick={() => void run()}>
        <Binary size={15} aria-hidden="true" /> Compute
      </Button>
      <Notice error={action.error} />
      {result && <ResultTable data={result} />}
    </Card>
  );
}

const COLORS: Record<string, string> = { tahoe: '#0d9488', reno: '#6366f1', cubic: '#d08a3a' };

function CongestionTab() {
  const action = useAction();
  const [rounds, setRounds] = useState(24);
  const [ssthresh, setSsthresh] = useState(16);
  const [lossSpec, setLossSpec] = useState('8:triple_dup,16:timeout');
  const [data, setData] = useState<{ round: number; tahoe?: number; reno?: number; cubic?: number }[] | null>(null);

  async function run() {
    const loss_events: Record<string, string> = {};
    lossSpec.split(',').map((s) => s.trim()).filter(Boolean).forEach((entry) => {
      const [r, type] = entry.split(':');
      if (r && (type === 'triple_dup' || type === 'timeout')) loss_events[r.trim()] = type.trim();
    });
    const result = await action.run(async () =>
      post<Record<string, { trajectory: { round: number; cwnd: number }[] }>>('/net/dcn/congestion', {
        algorithm: 'compare',
        rounds,
        initial_ssthresh: ssthresh,
        loss_events,
      }),
    );
    if (result) {
      const merged: Record<number, { round: number; tahoe?: number; reno?: number; cubic?: number }> = {};
      (['tahoe', 'reno', 'cubic'] as const).forEach((algo) => {
        result[algo].trajectory.forEach((point) => {
          merged[point.round] = { ...(merged[point.round] ?? { round: point.round }), [algo]: point.cwnd };
        });
      });
      setData(Object.values(merged).sort((a, b) => a.round - b.round));
    }
  }

  return (
    <Card title="TCP congestion control" subtitle="Educational cwnd trajectories: slow start, congestion avoidance, fast recovery.">
      <div className="routing-controls">
        <Field label="Rounds (RTTs)">
          <input className="num-input" type="number" value={rounds} onChange={(e) => setRounds(Number(e.target.value))} />
        </Field>
        <Field label="Initial ssthresh">
          <input className="num-input" type="number" value={ssthresh} onChange={(e) => setSsthresh(Number(e.target.value))} />
        </Field>
        <Field label="Loss events (round:type)">
          <input value={lossSpec} onChange={(e) => setLossSpec(e.target.value)} placeholder="8:triple_dup,16:timeout" />
        </Field>
        <Button onClick={() => void run()}>
          <Gauge size={15} aria-hidden="true" /> Simulate
        </Button>
      </div>
      <Notice error={action.error} />
      {data && (
        <div className="chart" style={{ height: 320 }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ left: 0, right: 20, top: 10, bottom: 0 }}>
              <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
              <XAxis dataKey="round" tick={{ fontSize: 12 }} label={{ value: 'RTT round', position: 'insideBottom', offset: -4, fontSize: 11 }} />
              <YAxis tick={{ fontSize: 12 }} width={44} label={{ value: 'cwnd', angle: -90, position: 'insideLeft', fontSize: 11 }} />
              <Tooltip contentStyle={{ borderRadius: 10, borderColor: 'var(--border)', fontSize: 13 }} />
              <Legend />
              {(['tahoe', 'reno', 'cubic'] as const).map((algo) => (
                <Line key={algo} type="monotone" dataKey={algo} stroke={COLORS[algo]} strokeWidth={2.2} dot={false} isAnimationActive={false} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
      <p className="muted small">Educational algorithm simulation — distinct from a kernel TCP stack's measured cwnd.</p>
    </Card>
  );
}

export default function DcnLab() {
  const [tab, setTab] = useState<Tab>('physical');
  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Data Communications Laboratory"
        description="Interactive, mathematically-correct demonstrations of core DCN concepts. Educational simulations, clearly distinct from real measurements."
      />
      <div className="lab-tabs">
        {([['physical', 'Physical layer', Waves], ['error', 'Error detection', Binary], ['congestion', 'Congestion control', Gauge]] as const).map(
          ([key, label, Icon]) => (
            <button key={key} className={`lab-tab ${tab === key ? 'lab-tab-active' : ''}`} onClick={() => setTab(key)}>
              <Icon size={15} aria-hidden="true" /> {label}
            </button>
          ),
        )}
      </div>
      {tab === 'physical' && <PhysicalTab />}
      {tab === 'error' && <ErrorDetectionTab />}
      {tab === 'congestion' && <CongestionTab />}
    </>
  );
}
