import { useState } from 'react';
import { Play } from 'lucide-react';
import { useAction } from '../../hooks/useAction';
import { post } from '../../services/api';
import { Button, Card, Field, Notice, PageHeader } from '../../components/ui';

interface TimelineEvent {
  event: string;
  seq: number;
  time: number;
  attempt?: number;
}
interface ArqResult {
  protocol: string;
  packets: number;
  window: number;
  timeline: TimelineEvent[];
  packets_sent: number;
  retransmissions: number;
  total_time: number;
  efficiency: number;
  delivered: number;
}

const EVENT_COLOR: Record<string, string> = {
  send: '#0d9488',
  receive: '#2563eb',
  ack: '#16a34a',
  data_lost: '#dc2626',
  ack_lost: '#dc2626',
  timeout: '#d08a3a',
};

function Ladder({ result, tProp }: { result: ArqResult; tProp: number }) {
  const events = result.timeline;
  const maxTime = Math.max(...events.map((e) => e.time), 1);
  const height = Math.max(260, Math.min(1400, events.length * 16));
  const senderX = 90;
  const receiverX = 440;
  const y = (t: number) => 24 + (t / maxTime) * (height - 48);

  const arrows: JSX.Element[] = [];
  events.forEach((event, index) => {
    if (event.event === 'send') {
      const recv = events.find((e) => e.event === 'receive' && e.seq === event.seq && e.time > event.time);
      const lost = events.find((e) => e.event === 'data_lost' && e.seq === event.seq && e.time >= event.time);
      const endX = recv ? receiverX : (senderX + receiverX) / 2;
      const endY = y((recv ?? lost ?? event).time);
      arrows.push(
        <g key={`s${index}`}>
          <line x1={senderX} y1={y(event.time)} x2={endX} y2={endY} stroke={EVENT_COLOR.send} strokeWidth={1.6} markerEnd={recv ? 'url(#arrow)' : undefined} />
          <text x={senderX + 6} y={y(event.time) - 3} fontSize={10} fill="var(--text-muted)">P{event.seq}{event.attempt ? `·r${event.attempt}` : ''}</text>
          {!recv && lost && <text x={endX + 4} y={endY + 4} fontSize={12} fill={EVENT_COLOR.data_lost}>✕ lost</text>}
        </g>,
      );
    } else if (event.event === 'ack') {
      const departY = y(Math.max(0, event.time - tProp));
      arrows.push(
        <line key={`a${index}`} x1={receiverX} y1={departY} x2={senderX} y2={y(event.time)} stroke={EVENT_COLOR.ack} strokeWidth={1.4} strokeDasharray="4 2" markerEnd="url(#arrowg)" />,
      );
    } else if (event.event === 'ack_lost') {
      arrows.push(<text key={`al${index}`} x={(senderX + receiverX) / 2} y={y(event.time)} fontSize={11} fill={EVENT_COLOR.ack_lost}>✕ ack lost (P{event.seq})</text>);
    } else if (event.event === 'timeout') {
      arrows.push(
        <g key={`t${index}`}>
          <circle cx={senderX} cy={y(event.time)} r={4} fill={EVENT_COLOR.timeout} />
          <text x={senderX - 70} y={y(event.time) + 3} fontSize={10} fill={EVENT_COLOR.timeout}>timeout P{event.seq}</text>
        </g>,
      );
    }
  });

  return (
    <svg viewBox={`0 0 520 ${height}`} className="arq-ladder" role="img" aria-label="ARQ transmission timeline">
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6 Z" fill={EVENT_COLOR.send} />
        </marker>
        <marker id="arrowg" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6 Z" fill={EVENT_COLOR.ack} />
        </marker>
      </defs>
      <line x1={senderX} y1={16} x2={senderX} y2={height - 16} stroke="var(--border)" strokeWidth={1.5} />
      <line x1={receiverX} y1={16} x2={receiverX} y2={height - 16} stroke="var(--border)" strokeWidth={1.5} />
      <text x={senderX} y={12} fontSize={11} textAnchor="middle" fill="var(--text)">Sender</text>
      <text x={receiverX} y={12} fontSize={11} textAnchor="middle" fill="var(--text)">Receiver</text>
      {arrows}
    </svg>
  );
}

export default function ReliableTransmission() {
  const action = useAction();
  const [config, setConfig] = useState({ protocol: 'go_back_n', packets: 8, window: 4, t_frame: 1, t_prop: 3, timeout: 12 });
  const [lossSpec, setLossSpec] = useState('2');
  const [result, setResult] = useState<ArqResult | null>(null);

  async function run() {
    const drop_data = lossSpec.split(',').map((s) => Number(s.trim())).filter((n) => !Number.isNaN(n));
    const outcome = await action.run(async () => post<ArqResult>('/net/dcn/arq', { ...config, drop_data }));
    if (outcome) setResult(outcome);
  }

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Reliable Transmission Laboratory"
        description="Educational ARQ / sliding-window simulations with a transmission timeline. Mathematically correct and independently tested."
      />
      <Card title="Configuration" subtitle="Configure the protocol and which packets are lost on first transmission.">
        <div className="routing-controls">
          <Field label="Protocol">
            <select value={config.protocol} onChange={(e) => setConfig({ ...config, protocol: e.target.value })}>
              <option value="stop_and_wait">Stop-and-Wait</option>
              <option value="go_back_n">Go-Back-N</option>
              <option value="selective_repeat">Selective Repeat</option>
            </select>
          </Field>
          <Field label="Packets">
            <input className="num-input" type="number" value={config.packets} onChange={(e) => setConfig({ ...config, packets: Number(e.target.value) })} />
          </Field>
          <Field label="Window">
            <input className="num-input" type="number" value={config.window} onChange={(e) => setConfig({ ...config, window: Number(e.target.value) })} />
          </Field>
          <Field label="t_frame">
            <input className="num-input" type="number" value={config.t_frame} onChange={(e) => setConfig({ ...config, t_frame: Number(e.target.value) })} />
          </Field>
          <Field label="t_prop">
            <input className="num-input" type="number" value={config.t_prop} onChange={(e) => setConfig({ ...config, t_prop: Number(e.target.value) })} />
          </Field>
          <Field label="Timeout">
            <input className="num-input" type="number" value={config.timeout} onChange={(e) => setConfig({ ...config, timeout: Number(e.target.value) })} />
          </Field>
          <Field label="Lost packets (seq, comma-sep)">
            <input value={lossSpec} onChange={(e) => setLossSpec(e.target.value)} placeholder="2,5" />
          </Field>
          <Button onClick={() => void run()} loading={action.pending}>
            <Play size={15} aria-hidden="true" /> Run simulation
          </Button>
        </div>
        <Notice error={action.error} />
      </Card>
      {result && (
        <>
          <div className="metric-grid">
            <div className="metric"><div className="metric-top"><span>Packets sent</span></div><strong className="metric-value">{result.packets_sent}</strong></div>
            <div className="metric"><div className="metric-top"><span>Retransmissions</span></div><strong className="metric-value">{result.retransmissions}</strong></div>
            <div className="metric"><div className="metric-top"><span>Total time</span></div><strong className="metric-value">{result.total_time}</strong></div>
            <div className="metric"><div className="metric-top"><span>Efficiency</span></div><strong className="metric-value">{(result.efficiency * 100).toFixed(1)}%</strong></div>
            <div className="metric"><div className="metric-top"><span>Delivered</span></div><strong className="metric-value">{result.delivered}/{result.packets}</strong></div>
          </div>
          <Card title="Transmission timeline" subtitle={`${result.protocol.replace(/_/g, ' ')} · data frames (teal) and acknowledgments (green); ✕ marks loss.`}>
            <div className="ladder-wrap">
              <Ladder result={result} tProp={config.t_prop} />
            </div>
          </Card>
        </>
      )}
    </>
  );
}
