import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, ShieldAlert } from 'lucide-react';
import { KpiCard } from '../components/KpiCard';
import { Panel } from '../components/Panel';
import { RiskBadge, StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { AlertItem } from '../types/finance';
import { formatINR, formatNumber, formatTimestamp } from '../utils/formatters';

interface RiskMonitoringPageProps {
  onOpenInvestigation: (investigationId: string) => void;
}

const RISK_COLORS: Record<string, string> = {
  LOW: '#10b981',
  MEDIUM: '#38bdf8',
  HIGH: '#f59e0b',
  CRITICAL: '#ef4444',
};

export const RiskMonitoringPage: React.FC<RiskMonitoringPageProps> = ({
  onOpenInvestigation,
}) => {
  const [summary, setSummary] = useState<any | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [severityFilter, setSeverityFilter] = useState('');

  useEffect(() => {
    api.getRiskSummary().then(setSummary).catch(() => {});
  }, []);

  useEffect(() => {
    api
      .getRiskAlerts({ severity: severityFilter || undefined })
      .then((r) => setAlerts(r.alerts || []))
      .catch(() => {});
  }, [severityFilter]);

  if (!summary) {
    return <div className="text-xs font-mono text-slate-400">Loading risk telemetry...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard
          label="High & Critical Risk Tx"
          value={formatNumber(summary.kpis.high_risk_transactions)}
          sublabel="Score >= 60 (Simulated threshold)"
          accent="amber"
          icon={<ShieldAlert className="w-4 h-4 text-amber-400" />}
        />
        <KpiCard
          label="Critical Alerts"
          value={formatNumber(summary.kpis.critical_alerts)}
          sublabel="Score >= 80 priority review"
          accent="red"
          icon={<AlertTriangle className="w-4 h-4 text-red-400" />}
        />
        <KpiCard
          label="Open Alert Queue"
          value={formatNumber(summary.kpis.open_alerts)}
          sublabel="Pending analyst triage"
          accent="red"
        />
        <KpiCard
          label="Total Scored Ledger"
          value={formatNumber(summary.kpis.total_scored)}
          sublabel="Evaluated by 5-indicator rule engine"
          accent="blue"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Risk Level Distribution" subtitle="LOW (0–29) · MEDIUM (30–59) · HIGH (60–79) · CRITICAL (80–100)">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.distribution}>
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="risk_level" tick={{ fill: '#cbd5e1', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }} />
                <Bar dataKey="count" radius={[3, 3, 0, 0]}>
                  {summary.distribution.map((d: any) => (
                    <Cell key={d.risk_level} fill={RISK_COLORS[d.risk_level] || '#3b82f6'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Daily High-Risk Trend" subtitle="Flagged transactions (>= 60) over time">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={summary.risk_trend}>
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 10 }} minTickGap={20} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }} />
                <Line type="monotone" dataKey="high_risk_count" stroke="#ef4444" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="High-Risk Merchant Categories" subtitle="Ranked by average risk score">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Flagged Tx</th>
                <th className="py-2 pr-3">Flagged Rate</th>
                <th className="py-2">Avg Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#152238] font-mono">
              {summary.by_category.map((c: any) => (
                <tr key={c.category}>
                  <td className="py-2 pr-3 font-sans text-slate-200">{c.category}</td>
                  <td className="py-2 pr-3">{formatNumber(c.flagged_tx)}</td>
                  <td className="py-2 pr-3 text-amber-300">{c.flagged_rate_pct}%</td>
                  <td className="py-2">{c.avg_risk_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="High-Risk Customer Segments" subtitle="Flagged anomalies by customer segment">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                <th className="py-2 pr-3">Segment</th>
                <th className="py-2 pr-3">Total Tx</th>
                <th className="py-2 pr-3">Flagged Tx</th>
                <th className="py-2">Avg Risk Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#152238] font-mono">
              {summary.by_segment.map((s: any) => (
                <tr key={s.segment}>
                  <td className="py-2 pr-3 font-sans text-slate-200">{s.segment}</td>
                  <td className="py-2 pr-3">{formatNumber(s.total_tx)}</td>
                  <td className="py-2 pr-3 text-amber-300">{formatNumber(s.flagged_tx)}</td>
                  <td className="py-2">{s.avg_risk_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>

      {/* Alert Investigation Queue */}
      <Panel
        title="Alert Investigation Queue"
        subtitle="Anomalies flagged for human triage — never auto-labeled as confirmed fraud"
        actions={
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-2.5 py-1 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
          </select>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                <th className="py-2 pr-3">Alert ID</th>
                <th className="py-2 pr-3">Triggered</th>
                <th className="py-2 pr-3">Customer</th>
                <th className="py-2 pr-3">Amount</th>
                <th className="py-2 pr-3">Score</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Reason</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#152238]">
              {alerts.map((al) => (
                <tr key={al.alert_id} className="hover:bg-[#132036]">
                  <td className="py-2 pr-3 font-mono text-blue-300">{al.alert_id}</td>
                  <td className="py-2 pr-3 font-mono whitespace-nowrap">
                    {formatTimestamp(al.triggered_at)}
                  </td>
                  <td className="py-2 pr-3">{al.customer_name}</td>
                  <td className="py-2 pr-3 font-mono whitespace-nowrap">{formatINR(al.amount)}</td>
                  <td className="py-2 pr-3">
                    <RiskBadge level={al.severity} score={al.risk_score} />
                  </td>
                  <td className="py-2 pr-3">
                    <StatusBadge value={al.alert_status} />
                  </td>
                  <td className="py-2 pr-3 max-w-xs truncate text-slate-300" title={al.alert_reason}>
                    {al.alert_reason}
                  </td>
                  <td className="py-2">
                    {al.investigation_id && (
                      <button
                        onClick={() => onOpenInvestigation(al.investigation_id!)}
                        className="px-2 py-1 text-[11px] rounded bg-blue-600/20 text-blue-300 border border-blue-500/40 hover:bg-blue-600/30"
                      >
                        Investigate
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
};
