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
  LOW: '#059669',
  MEDIUM: '#0284c7',
  HIGH: '#d97706',
  CRITICAL: '#dc2626',
};

const TOOLTIP_STYLE = {
  backgroundColor: '#ffffff',
  borderColor: '#d1d9e6',
  color: '#0f172a',
  fontSize: 12,
  borderRadius: 4,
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
    return <div className="text-xs font-mono text-slate-500">Loading risk telemetry...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <KpiCard
          label="High & Critical Risk Tx"
          value={formatNumber(summary.kpis.high_risk_transactions)}
          sublabel="Score >= 60 (Simulated threshold)"
          accent="amber"
          icon={<ShieldAlert className="w-4 h-4 text-amber-600" />}
        />
        <KpiCard
          label="Critical Alerts"
          value={formatNumber(summary.kpis.critical_alerts)}
          sublabel="Score >= 80 priority review"
          accent="red"
          icon={<AlertTriangle className="w-4 h-4 text-red-600" />}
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
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="risk_level" tick={{ fill: '#334155', fontSize: 11 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="count" radius={[2, 2, 0, 0]}>
                  {summary.distribution.map((d: any) => (
                    <Cell key={d.risk_level} fill={RISK_COLORS[d.risk_level] || '#0a2540'} />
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
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={20} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Line type="monotone" dataKey="high_risk_count" stroke="#dc2626" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="High-Risk Merchant Categories" subtitle="Ranked by average risk score">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                <th className="py-2 px-2">Category</th>
                <th className="py-2 px-2">Flagged Tx</th>
                <th className="py-2 px-2">Flagged Rate</th>
                <th className="py-2 px-2">Avg Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#eef1f6] font-mono">
              {summary.by_category.map((c: any) => (
                <tr key={c.category}>
                  <td className="py-2 px-2 font-sans font-medium text-slate-800">{c.category}</td>
                  <td className="py-2 px-2">{formatNumber(c.flagged_tx)}</td>
                  <td className="py-2 px-2 text-amber-700">{c.flagged_rate_pct}%</td>
                  <td className="py-2 px-2">{c.avg_risk_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="High-Risk Customer Segments" subtitle="Flagged anomalies by customer segment">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                <th className="py-2 px-2">Segment</th>
                <th className="py-2 px-2">Total Tx</th>
                <th className="py-2 px-2">Flagged Tx</th>
                <th className="py-2 px-2">Avg Risk Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#eef1f6] font-mono">
              {summary.by_segment.map((s: any) => (
                <tr key={s.segment}>
                  <td className="py-2 px-2 font-sans font-medium text-slate-800">{s.segment}</td>
                  <td className="py-2 px-2">{formatNumber(s.total_tx)}</td>
                  <td className="py-2 px-2 text-amber-700">{formatNumber(s.flagged_tx)}</td>
                  <td className="py-2 px-2">{s.avg_risk_score}</td>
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
            className="px-2.5 py-1 text-xs bg-white border border-[#d6dce5] rounded-sm text-slate-800"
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
              <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                <th className="py-2 px-2">Alert ID</th>
                <th className="py-2 px-2">Triggered</th>
                <th className="py-2 px-2">Customer</th>
                <th className="py-2 px-2">Amount</th>
                <th className="py-2 px-2">Score</th>
                <th className="py-2 px-2">Status</th>
                <th className="py-2 px-2">Reason</th>
                <th className="py-2 px-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#eef1f6]">
              {alerts.map((al) => (
                <tr key={al.alert_id} className="hover:bg-[#f8fafc]">
                  <td className="py-2 px-2 font-mono text-[#1d4ed8]">{al.alert_id}</td>
                  <td className="py-2 px-2 font-mono text-slate-600 whitespace-nowrap">
                    {formatTimestamp(al.triggered_at)}
                  </td>
                  <td className="py-2 px-2 font-medium text-slate-800">{al.customer_name}</td>
                  <td className="py-2 px-2 font-mono text-[#0a2540] whitespace-nowrap">{formatINR(al.amount)}</td>
                  <td className="py-2 px-2">
                    <RiskBadge level={al.severity} score={al.risk_score} />
                  </td>
                  <td className="py-2 px-2">
                    <StatusBadge value={al.alert_status} />
                  </td>
                  <td className="py-2 px-2 max-w-xs truncate text-slate-600" title={al.alert_reason}>
                    {al.alert_reason}
                  </td>
                  <td className="py-2 px-2">
                    {al.investigation_id && (
                      <button
                        onClick={() => onOpenInvestigation(al.investigation_id!)}
                        className="px-2.5 py-1 text-[11px] font-medium rounded-sm bg-[#0a2540] text-white hover:bg-[#123456]"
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
