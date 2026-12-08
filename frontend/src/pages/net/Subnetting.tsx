import { useState } from 'react';
import { Calculator, Plus, Trash2 } from 'lucide-react';
import { useAction } from '../../hooks/useAction';
import { post } from '../../services/api';
import type { SubnetResult, VlsmResult } from '../../types/domain';
import { Button, Card, Field, Notice, PageHeader } from '../../components/ui';

export default function Subnetting() {
  const subnetAction = useAction();
  const vlsmAction = useAction();
  const [cidr, setCidr] = useState('192.168.1.0/24');
  const [subnet, setSubnet] = useState<SubnetResult | null>(null);
  const [base, setBase] = useState('10.0.0.0/22');
  const [requirements, setRequirements] = useState([
    { name: 'Engineering', hosts: 100 },
    { name: 'Sales', hosts: 50 },
    { name: 'Ops', hosts: 20 },
  ]);
  const [vlsm, setVlsm] = useState<VlsmResult | null>(null);

  async function analyze() {
    const result = await subnetAction.run(() => post<SubnetResult>('/net/subnet', { cidr }));
    if (result) setSubnet(result);
  }
  async function allocate() {
    const result = await vlsmAction.run(() =>
      post<VlsmResult>('/net/vlsm', { base_cidr: base, requirements }),
    );
    if (result) setVlsm(result);
  }

  return (
    <>
      <PageHeader
        eyebrow="XAIFLOW NET"
        title="IP Addressing & Subnetting"
        description="Deterministic IPv4/IPv6 subnet math and variable-length subnet allocation."
      />
      <div className="grid-two">
        <Card title="Subnet calculator" subtitle="IPv4 or IPv6 CIDR → network, broadcast and usable range.">
          <Field label="CIDR">
            <input value={cidr} onChange={(event) => setCidr(event.target.value)} placeholder="192.168.1.0/24" />
          </Field>
          <Button onClick={() => void analyze()} loading={subnetAction.pending}>
            <Calculator size={15} aria-hidden="true" /> Calculate
          </Button>
          <Notice error={subnetAction.error} />
          {subnet && (
            <div className="table-scroll" style={{ marginTop: 12 }}>
              <table>
                <tbody>
                  {Object.entries(subnet).map(([key, value]) => (
                    <tr key={key}>
                      <td>{key.replace(/_/g, ' ')}</td>
                      <td className="mono">{String(value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
        <Card title="VLSM allocation" subtitle="Allocate subnets for host requirements (largest first).">
          <Field label="Base network (IPv4 CIDR)">
            <input value={base} onChange={(event) => setBase(event.target.value)} placeholder="10.0.0.0/22" />
          </Field>
          {requirements.map((req, index) => (
            <div className="req-row" key={index}>
              <input
                aria-label="Subnet name"
                value={req.name}
                onChange={(event) =>
                  setRequirements((prev) => prev.map((r, i) => (i === index ? { ...r, name: event.target.value } : r)))
                }
              />
              <input
                aria-label="Required hosts"
                type="number"
                min={1}
                value={req.hosts}
                onChange={(event) =>
                  setRequirements((prev) =>
                    prev.map((r, i) => (i === index ? { ...r, hosts: Number(event.target.value) } : r)),
                  )
                }
              />
              <Button
                variant="ghost"
                aria-label="Remove requirement"
                onClick={() => setRequirements((prev) => prev.filter((_, i) => i !== index))}
              >
                <Trash2 size={14} aria-hidden="true" />
              </Button>
            </div>
          ))}
          <div className="form-actions-left">
            <Button variant="ghost" onClick={() => setRequirements((prev) => [...prev, { name: `Subnet ${prev.length + 1}`, hosts: 10 }])}>
              <Plus size={14} aria-hidden="true" /> Add requirement
            </Button>
            <Button onClick={() => void allocate()} loading={vlsmAction.pending}>
              Allocate
            </Button>
          </div>
          <Notice error={vlsmAction.error} />
          {vlsm && (
            <div className="table-scroll" style={{ marginTop: 12 }}>
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Network</th>
                    <th>Prefix</th>
                    <th>Usable</th>
                    <th>Range</th>
                  </tr>
                </thead>
                <tbody>
                  {vlsm.allocations.map((alloc) => (
                    <tr key={alloc.name}>
                      <td>{alloc.name}</td>
                      <td className="mono">{alloc.network_address}</td>
                      <td className="mono">/{alloc.prefix_length}</td>
                      <td className="mono">{alloc.usable_hosts}</td>
                      <td className="mono small">
                        {alloc.first_usable} – {alloc.last_usable}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
