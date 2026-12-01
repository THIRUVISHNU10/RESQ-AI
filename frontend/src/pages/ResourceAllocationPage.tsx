import React, { useEffect, useState } from 'react';
import { Check, Plus, ShieldCheck, Truck, X } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api } from '../services/api';
import type { RescueResource, ResourceDeployment } from '../types';

const CATEGORIES = [
  'Ambulances',
  'Rescue teams',
  'Boats',
  'Medical kits',
  'Food packets',
  'Water packets',
  'Emergency vehicles',
];

export function ResourceAllocationPage() {
  const { activeMission } = useMissionStore();
  const [resources, setResources] = useState<RescueResource[]>([]);
  const [deployments, setDeployments] = useState<ResourceDeployment[]>([]);
  const [newName, setNewName] = useState('');
  const [newCat, setNewCat] = useState(CATEGORIES[0]);
  const [newQty, setNewQty] = useState('5');
  const [newStation, setNewStation] = useState('Chennai Central Staging');
  const [approver, setApprover] = useState('Command Officer');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadAll = async () => {
    const [resList, depList] = await Promise.all([
      api.listResources(),
      api.listDeployments(activeMission?.id),
    ]);
    setResources(resList);
    setDeployments(depList);
  };

  useEffect(() => {
    void loadAll();
  }, [activeMission?.id]);

  const handleAddResource = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      const qty = Math.max(1, Number(newQty) || 1);
      await api.createResource({
        name: newName,
        category: newCat,
        total_quantity: qty,
        available_quantity: qty,
        station_name: newStation,
      });
      setNewName('');
      setMsg('Resource added to SQLite inventory.');
      await loadAll();
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Failed to add resource');
    } finally {
      setBusy(false);
    }
  };

  const handleRecommend = async () => {
    if (!activeMission) return;
    setBusy(true);
    setErr(null);
    try {
      await api.recommendDeployments(activeMission.id);
      setMsg('Allocation proposals generated. Human approval required before dispatch.');
      await loadAll();
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Allocation failed');
    } finally {
      setBusy(false);
    }
  };

  const handleDecision = async (id: number, decision: 'approved' | 'rejected') => {
    setBusy(true);
    setErr(null);
    try {
      await api.approveDeployment(id, decision, approver || 'Command Officer');
      setMsg(`Deployment #${id} marked ${decision.toUpperCase()}.`);
      await loadAll();
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : 'Decision failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Emergency Resource Allocation"
        description="Inventory-constrained optimization with mandatory human-in-the-loop approval before deployment."
        actions={
          <button
            type="button"
            disabled={busy || !activeMission}
            aria-busy={busy}
            onClick={() => void handleRecommend()}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 font-mono text-xs font-bold uppercase text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            GENERATE ALLOCATION PROPOSALS
          </button>
        }
      />

      {msg && <DisclaimerBanner tone="info" title="Allocation Engine" text={msg} />}
      {err && <DisclaimerBanner tone="warning" title="Inventory Alert" text={err} />}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Panel
          title="Add Emergency Inventory"
          subtitle="Never allocates beyond available stock"
          rightSlot={<Plus className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
        >
          <form onSubmit={handleAddResource} className="space-y-3 text-xs">
            <div>
              <label htmlFor="res-name" className="mb-1 block text-slate-300">
                Resource Label
              </label>
              <input
                id="res-name"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="e.g. NDRF Swift Boat Unit-B"
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100"
              />
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label htmlFor="res-category" className="mb-1 block text-slate-300">
                  Category
                </label>
                <select
                  id="res-category"
                  value={newCat}
                  onChange={(e) => setNewCat(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-2 text-slate-100"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="res-quantity" className="mb-1 block text-slate-300">
                  Quantity
                </label>
                <input
                  id="res-quantity"
                  type="number"
                  min={1}
                  value={newQty}
                  onChange={(e) => setNewQty(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-2 font-mono text-slate-100"
                />
              </div>
            </div>
            <div>
              <label htmlFor="res-station" className="mb-1 block text-slate-300">
                Staging Station
              </label>
              <input
                id="res-station"
                required
                value={newStation}
                onChange={(e) => setNewStation(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100"
              />
            </div>
            <button
              type="submit"
              disabled={busy}
              aria-busy={busy}
              className="w-full rounded-lg border border-cyan-500/40 bg-cyan-500/15 py-2 font-mono font-semibold text-cyan-100 hover:bg-cyan-500/25"
            >
              ADD TO INVENTORY
            </button>
          </form>
        </Panel>

        <Panel
          title="Current Emergency Inventory"
          subtitle={`${resources.length} inventory line items`}
          className="lg:col-span-2"
          rightSlot={<Truck className="h-4 w-4 text-emerald-400" aria-hidden="true" />}
        >
          <div className="max-h-72 overflow-auto rounded-lg border border-slate-800">
            <table aria-label="Emergency resource inventory" className="w-full text-left text-xs">
              <thead className="bg-navy-900 font-mono text-[11px] uppercase text-slate-300">
                <tr>
                  <th scope="col" className="px-3 py-2">Resource</th>
                  <th scope="col" className="px-3 py-2">Category</th>
                  <th scope="col" className="px-3 py-2">Station</th>
                  <th scope="col" className="px-3 py-2">Available / Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {resources.map((r) => (
                  <tr key={r.id}>
                    <td className="px-3 py-2 font-semibold text-slate-100">
                      {r.name} {r.is_demo && <span className="text-yellow-200">[DEMO]</span>}
                    </td>
                    <td className="px-3 py-2 text-cyan-300">{r.category}</td>
                    <td className="px-3 py-2 text-slate-300">{r.station_name}</td>
                    <td className="px-3 py-2 font-mono">
                      <span className="text-emerald-300 font-bold">{r.available_quantity}</span>
                      <span className="text-slate-300"> / {r.total_quantity}</span>
                    </td>
                  </tr>
                ))}
                {resources.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-3 py-6 text-center text-slate-300">
                      No inventory added yet. Add resources or load demo mission.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>

      <Panel
        title="Deployment Recommendations & Approval Queue"
        subtitle="Human operator approval is mandatory before confirming deployment and deducting inventory"
        rightSlot={
          <div className="flex items-center gap-2">
            <label htmlFor="approving-officer-input" className="sr-only">
              Approving Officer Name
            </label>
            <input
              id="approving-officer-input"
              value={approver}
              onChange={(e) => setApprover(e.target.value)}
              placeholder="Approving Officer"
              className="rounded border border-slate-700 bg-navy-900 px-2.5 py-1 text-xs text-slate-100"
            />
          </div>
        }
      >
        <div className="space-y-2.5">
          {deployments.length === 0 ? (
            <p className="py-6 text-center font-mono text-xs text-slate-300">
              No deployment recommendations for this mission yet.
            </p>
          ) : (
            deployments.map((d) => (
              <div
                key={d.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-navy-900/75 p-3.5 text-xs"
              >
                <div className="space-y-1 max-w-2xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-white">
                      {d.quantity_recommended} × {d.resource_name}
                    </span>
                    <span className="font-mono text-cyan-300">→ {d.zone_name}</span>
                    <StatusPill status={d.status} />
                  </div>
                  <p className="text-slate-300">{d.rationale}</p>
                  {d.approved_by && (
                    <div className="font-mono text-[10px] text-slate-300">
                      Decision by: {d.approved_by}
                    </div>
                  )}
                </div>

                {d.status === 'pending_approval' && (
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={`Approve deployment of ${d.quantity_recommended} ${d.resource_name} to ${d.zone_name}`}
                      onClick={() => void handleDecision(d.id, 'approved')}
                      className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/20 px-3 py-1.5 font-mono text-[11px] font-semibold text-emerald-100 hover:bg-emerald-500/30"
                    >
                      <Check className="h-3.5 w-3.5" aria-hidden="true" /> APPROVE
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={`Reject deployment of ${d.quantity_recommended} ${d.resource_name} to ${d.zone_name}`}
                      onClick={() => void handleDecision(d.id, 'rejected')}
                      className="inline-flex items-center gap-1 rounded border border-red-500/40 bg-red-500/15 px-3 py-1.5 font-mono text-[11px] font-semibold text-red-100 hover:bg-red-500/25"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" /> REJECT
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}
