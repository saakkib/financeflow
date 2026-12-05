import React, { useCallback, useEffect, useState } from 'react';
import { Panel } from '../components/Panel';
import { RiskBadge, StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { InvestigationItem } from '../types/finance';
import { formatINR, formatTimestamp } from '../utils/formatters';

interface InvestigationCenterPageProps {
  initialInvestigationId: string | null;
}

const STATUSES: Array<InvestigationItem['status']> = [
  'OPEN',
  'UNDER_REVIEW',
  'ESCALATED',
  'RESOLVED',
  'FALSE_POSITIVE',
];

export const InvestigationCenterPage: React.FC<InvestigationCenterPageProps> = ({
  initialInvestigationId,
}) => {
  const [cases, setCases] = useState<InvestigationItem[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(initialInvestigationId);
  const [detail, setDetail] = useState<any | null>(null);

  // Editable case form state
  const [editStatus, setEditStatus] = useState<InvestigationItem['status']>('OPEN');
  const [assignedAnalyst, setAssignedAnalyst] = useState('');
  const [outcome, setOutcome] = useState('');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const loadCases = useCallback(async () => {
    const res = await api.getInvestigations(statusFilter);
    setCases(res.investigations || []);
    if (!selectedId && res.investigations?.length > 0) {
      setSelectedId(res.investigations[0].investigation_id);
    }
  }, [statusFilter, selectedId]);

  useEffect(() => {
    loadCases().catch(() => {});
  }, [loadCases]);

  useEffect(() => {
    if (initialInvestigationId) {
      setSelectedId(initialInvestigationId);
    }
  }, [initialInvestigationId]);

  const loadDetail = useCallback(async (invId: string) => {
    const res = await api.getInvestigationDetail(invId);
    setDetail(res);
    setEditStatus(res.investigation.status);
    setAssignedAnalyst(res.investigation.assigned_analyst || 'Analyst');
    setOutcome(res.investigation.outcome || '');
    setNotes(res.investigation.analyst_notes || '');
    setSaveMessage(null);
  }, []);

  useEffect(() => {
    if (selectedId) {
      loadDetail(selectedId).catch(() => {});
    }
  }, [selectedId, loadDetail]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    setSaving(true);
    setSaveMessage(null);
    try {
      await api.updateInvestigation(selectedId, {
        status: editStatus,
        assigned_analyst: assignedAnalyst.trim() || 'Analyst',
        outcome: outcome.trim() || null,
        analyst_notes: notes,
        changed_by: assignedAnalyst.trim() || 'Analyst',
      });
      await Promise.all([loadDetail(selectedId), loadCases()]);
      setSaveMessage('Investigation updated and audit log recorded.');
    } catch (err: any) {
      setSaveMessage(err.message || 'Update failed');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      {/* Left Queue */}
      <Panel
        className="lg:col-span-5"
        title="Investigation Case Queue"
        subtitle={`${cases.length} flagged alert cases`}
        actions={
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-2 py-1 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
          >
            <option value="">All Statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        }
      >
        <div className="space-y-2 max-h-[75vh] overflow-y-auto pr-1">
          {cases.map((c) => {
            const active = c.investigation_id === selectedId;
            return (
              <button
                key={c.investigation_id}
                onClick={() => setSelectedId(c.investigation_id)}
                className={`w-full text-left p-3 rounded border transition-colors ${
                  active
                    ? 'bg-blue-600/15 border-blue-500/50'
                    : 'bg-[#08101e] border-[#1e2f4d] hover:bg-[#101c30]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-blue-300">{c.investigation_id}</span>
                  <RiskBadge level={c.severity} score={c.risk_score} />
                </div>
                <div className="mt-1 flex items-center justify-between text-xs">
                  <span className="text-slate-200 font-medium">{c.customer_name}</span>
                  <span className="font-mono text-slate-100">{formatINR(c.amount)}</span>
                </div>
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
                  <span>{c.merchant_name}</span>
                  <StatusBadge value={c.status} />
                </div>
              </button>
            );
          })}
        </div>
      </Panel>

      {/* Right Case Detail & Workflow */}
      <div className="lg:col-span-7 space-y-4">
        {!detail ? (
          <Panel title="Case Workspace">
            <div className="text-xs text-slate-400 py-10 text-center">
              Select an investigation case from the queue to review details and record outcomes.
            </div>
          </Panel>
        ) : (
          <>
            <Panel
              title={`Case ${detail.investigation.investigation_id}`}
              subtitle={`Transaction ${detail.transaction.transaction_id} · Triggered ${formatTimestamp(
                detail.alert.triggered_at
              )}`}
              actions={<StatusBadge value={detail.investigation.status} />}
            >
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs mb-4">
                <div className="p-2.5 rounded bg-[#070d18] border border-[#1e2f4d]">
                  <div className="text-[10px] uppercase text-slate-400">Amount</div>
                  <div className="font-mono font-semibold text-slate-100 mt-0.5">
                    {formatINR(detail.transaction.amount)}
                  </div>
                </div>
                <div className="p-2.5 rounded bg-[#070d18] border border-[#1e2f4d]">
                  <div className="text-[10px] uppercase text-slate-400">Customer</div>
                  <div className="text-slate-200 mt-0.5">{detail.customer.full_name}</div>
                  <div className="text-[10px] text-slate-400">{detail.customer.city}</div>
                </div>
                <div className="p-2.5 rounded bg-[#070d18] border border-[#1e2f4d]">
                  <div className="text-[10px] uppercase text-slate-400">Method / City</div>
                  <div className="font-mono text-slate-200 mt-0.5">
                    {detail.transaction.payment_method}
                  </div>
                  <div className="text-[10px] text-slate-400">{detail.transaction.location_city}</div>
                </div>
                <div className="p-2.5 rounded bg-[#070d18] border border-[#1e2f4d]">
                  <div className="text-[10px] uppercase text-slate-400">Risk Score</div>
                  <div className="mt-0.5">
                    <RiskBadge level={detail.alert.severity} score={detail.alert.risk_score} />
                  </div>
                </div>
              </div>

              {detail.risk && (
                <div className="p-3 rounded bg-[#070d18] border border-[#1e2f4d] mb-4 text-xs space-y-1.5">
                  <div className="font-semibold text-slate-300 uppercase text-[11px]">
                    Triggered Risk Indicators
                  </div>
                  <p className="text-slate-300">{detail.risk.explanation}</p>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {(detail.risk.triggered_rules || []).map((r: string) => (
                      <span
                        key={r}
                        className="px-2 py-0.5 text-[10px] font-mono rounded bg-amber-500/10 border border-amber-500/30 text-amber-300"
                      >
                        {r}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Analyst Update Form */}
              <form onSubmit={handleSave} className="space-y-3 border-t border-[#1e2f4d] pt-4">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[11px] uppercase text-slate-400 mb-1">
                      Investigation Status
                    </label>
                    <select
                      value={editStatus}
                      onChange={(e) => setEditStatus(e.target.value as InvestigationItem['status'])}
                      className="w-full px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] uppercase text-slate-400 mb-1">
                      Assigned Analyst
                    </label>
                    <input
                      value={assignedAnalyst}
                      onChange={(e) => setAssignedAnalyst(e.target.value)}
                      className="w-full px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] uppercase text-slate-400 mb-1">
                      Outcome Classification
                    </label>
                    <input
                      value={outcome}
                      onChange={(e) => setOutcome(e.target.value)}
                      placeholder="e.g., Customer Confirmed, Escalated"
                      className="w-full px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] uppercase text-slate-400 mb-1">
                    Analyst Investigation Notes
                  </label>
                  <textarea
                    rows={3}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Record verification steps, customer contact outcome, or anomaly context..."
                    className="w-full px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
                  />
                </div>

                <div className="flex items-center justify-between gap-3">
                  <span className="text-xs text-emerald-400">{saveMessage}</span>
                  <button
                    type="submit"
                    disabled={saving}
                    className="px-4 py-1.5 text-xs font-medium rounded bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50"
                  >
                    {saving ? 'Saving...' : 'Save Review & Log Audit'}
                  </button>
                </div>
              </form>
            </Panel>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <Panel title="Customer Recent History" subtitle="Prior transactions for context">
                <div className="space-y-1.5 max-h-56 overflow-y-auto text-xs">
                  {detail.customer_recent_history.map((h: any) => (
                    <div
                      key={h.transaction_id}
                      className="flex items-center justify-between py-1.5 border-b border-[#152238]"
                    >
                      <div>
                        <div className="font-mono text-[11px] text-slate-200">{h.merchant_name}</div>
                        <div className="text-[10px] text-slate-400">
                          {formatTimestamp(h.tx_timestamp)} · {h.location_city} · {h.device_id}
                        </div>
                      </div>
                      <div className="font-mono text-slate-100">{formatINR(h.amount)}</div>
                    </div>
                  ))}
                </div>
              </Panel>

              <Panel title="Immutable Audit History" subtitle="Every status change & note recorded">
                <div className="space-y-2 max-h-56 overflow-y-auto text-xs">
                  {detail.audit_history.map((a: any) => (
                    <div
                      key={a.audit_id}
                      className="p-2 rounded bg-[#070d18] border border-[#1e2f4d]"
                    >
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-semibold text-blue-300">{a.changed_by}</span>
                        <span className="font-mono text-slate-400">
                          {formatTimestamp(a.changed_at)}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-300 mt-0.5">
                        {a.previous_status ? `${a.previous_status} → ` : ''}
                        <strong>{a.new_status}</strong> ({a.action_type})
                      </div>
                      {a.note_snapshot && (
                        <div className="text-[11px] text-slate-400 mt-0.5">{a.note_snapshot}</div>
                      )}
                    </div>
                  ))}
                </div>
              </Panel>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
