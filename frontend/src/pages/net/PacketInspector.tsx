import { Fragment, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ChevronDown, ChevronRight, Layers } from 'lucide-react';
import { useWorkspace } from '../../hooks/useWorkspace';
import { api, scoped } from '../../services/api';
import type { DecodedPacket, NetCapture, PacketPage } from '../../types/domain';
import { Badge, Card, Empty, Loading, PageHeader } from '../../components/ui';

const PAGE = 50;

function ProtocolBadge({ protocol }: { protocol: string }) {
  return <span className={`proto-chip proto-${protocol.toLowerCase()}`}>{protocol}</span>;
}

function PacketLayers({ packet }: { packet: DecodedPacket }) {
  return (
    <div className="packet-layers">
      {packet.layers.map((layer, index) => (
        <div key={index} className="packet-layer">
          <strong>{layer.protocol}</strong>
          <dl>
            {Object.entries(layer.fields).map(([key, value]) => (
              <div key={key}>
                <dt>{key.replace(/_/g, ' ')}</dt>
                <dd className="mono">
                  {typeof value === 'object' ? JSON.stringify(value) : String(value)}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
    </div>
  );
}

export default function PacketInspector() {
  const workspace = useWorkspace();
  const [params, setParams] = useSearchParams();
  const captureId = params.get('capture') ?? '';
  const [offset, setOffset] = useState(0);
  const [expanded, setExpanded] = useState<number | null>(null);
  const captures = useQuery({
    queryKey: ['net-captures', workspace.projectId],
    queryFn: () => api<NetCapture[]>(scoped('/net/captures', workspace.projectId)),
    enabled: !!workspace.projectId,
  });
  const page = useQuery({
    queryKey: ['net-packets', captureId, offset],
    queryFn: () => api<PacketPage>(`/net/captures/${captureId}/packets?offset=${offset}&limit=${PAGE}`),
    enabled: !!captureId,
  });

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="Packet Inspector"
        description="Wireshark-style inspection: select a packet to expand its decoded protocol layers."
      />
      <Card>
        <label className="inline-field">
          <span>Capture</span>
          <select
            value={captureId}
            onChange={(event) => {
              setParams(event.target.value ? { capture: event.target.value } : {});
              setOffset(0);
              setExpanded(null);
            }}
          >
            <option value="">Select a capture…</option>
            {captures.data?.map((capture) => (
              <option key={capture.id} value={capture.id}>
                {capture.name} · {capture.packet_count} packets
              </option>
            ))}
          </select>
        </label>
      </Card>
      {!captureId ? (
        <Card>
          <Empty title="No capture selected" description="Choose a capture to inspect its packets." />
        </Card>
      ) : page.isLoading ? (
        <Loading label="Decoding packets" />
      ) : page.error ? (
        <Card>
          <Empty title="Could not load packets" description={(page.error as Error).message} />
        </Card>
      ) : (
        <Card
          title={`Packets ${offset + 1}–${Math.min(offset + PAGE, page.data!.total)} of ${page.data!.total}`}
          subtitle="Click a row to expand the Ethernet → IP → transport → application layers."
          action={
            <div className="pager">
              <button className="button button-ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
                Previous
              </button>
              <button
                className="button button-ghost"
                disabled={offset + PAGE >= (page.data?.total ?? 0)}
                onClick={() => setOffset(offset + PAGE)}
              >
                Next
              </button>
            </div>
          }
        >
          <div className="table-scroll">
            <table className="packet-table">
              <thead>
                <tr>
                  <th></th>
                  <th>#</th>
                  <th>Time (s)</th>
                  <th>Source</th>
                  <th>Destination</th>
                  <th>Protocol</th>
                  <th>Length</th>
                  <th>Info</th>
                </tr>
              </thead>
              <tbody>
                {page.data!.packets.map((packet) => (
                  <Fragment key={packet.number}>
                    <tr
                      className={`packet-row ${expanded === packet.number ? 'is-open' : ''}`}
                      onClick={() => setExpanded(expanded === packet.number ? null : packet.number)}
                    >
                      <td>
                        {expanded === packet.number ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                      </td>
                      <td className="mono">{packet.number}</td>
                      <td className="mono">{packet.time_relative.toFixed(6)}</td>
                      <td className="mono">
                        {packet.source ?? '—'}
                        {packet.src_port ? `:${packet.src_port}` : ''}
                      </td>
                      <td className="mono">
                        {packet.destination ?? '—'}
                        {packet.dst_port ? `:${packet.dst_port}` : ''}
                      </td>
                      <td>
                        <ProtocolBadge protocol={packet.protocol} />
                      </td>
                      <td className="mono">{packet.length}</td>
                      <td className="small packet-info">{packet.info}</td>
                    </tr>
                    {expanded === packet.number && (
                      <tr className="packet-detail-row">
                        <td colSpan={8}>
                          <div className="packet-detail-head">
                            <Layers size={15} aria-hidden="true" /> Decoded layers
                            {packet.tcp_flags && (
                              <span className="flag-row">
                                {Object.entries(packet.tcp_flags)
                                  .filter(([, on]) => on)
                                  .map(([flag]) => (
                                    <Badge key={flag} status="active" />
                                  ))}
                              </span>
                            )}
                          </div>
                          <PacketLayers packet={packet} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </>
  );
}
