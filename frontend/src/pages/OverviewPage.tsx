import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, AlertOctagon, CheckCircle2, Clock, IndianRupee, ShieldAlert, XCircle } from 'lucide-react';
import { KpiCard } from '../components/KpiCard';
import { Panel } from '../components/Panel';
import { api } from '../services/api';
import { BusinessInsight, OverviewResponse, TransactionRow } from '../types/finance';
import { formatCompactINR, formatINR, formatNumber } from '../utils/formatters';

interface OverviewPageProps {
  liveTransactions: TransactionRow[];
}

const STATUS_COLORS: Record<string, string> = {
  SUCCESS: '#10b981',
  FAILED: '#ef4444',
  PENDING: '#f59e0b',
};

export const OverviewPage: React.FC<OverviewPageProps> = ({ liveTransactions }) => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [insights, setInsights] = useState<BusinessInsight[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const [ov, ins] = await Promise.all([api.getOverview(90), api.getInsights()]);
      setData(ov);
      setInsights(ins.insights || []);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Failed to load overview metrics');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  // Refresh KPIs periodically when live batches arrive
  useEffect(() => {
    if (liveTransactions.length > 0) {
      const t = window.setTimeout(load, 1500);
      return () => window.clearTimeout(t);
    }
  }, [liveTransactions.length]);

  if (loading && !data) {
    return <div className="text-xs font-mono text-slate-400">Loading database telemetry...</div>;
  }

  if (error || !data) {
    return (
      <div className="p-4 border border-red-500/40 bg-red-500/10 rounded text-xs text-red-300">
        {error || 'Unable to load overview data.'}
      </div>
    );
  }

  const { kpis } = data;

  return (
    <div className="space-y-5">
      {/* 8 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard
          label="Total Transactions"
          value={formatNumber(kpis.total_transactions)}
          sublabel={`Avg Latency: ${kpis.average_processing_time_ms} ms`}
          accent="blue"
          icon={<Activity className="w-4 h-4" />}
        />
        <KpiCard
          label="Total Transaction Value"
          value={formatCompactINR(kpis.total_transaction_value)}
          sublabel={formatINR(kpis.total_transaction_value)}
          accent="blue"
          icon={<IndianRupee className="w-4 h-4" />}
        />
        <KpiCard
          label="Successful Transactions"
          value={formatNumber(kpis.successful_transactions)}
          sublabel={`Success Rate: ${kpis.success_rate_pct}%`}
          accent="emerald"
          icon={<CheckCircle2 className="w-4 h-4 text-emerald-400" />}
        />
        <KpiCard
          label="Failed Transactions"
          value={formatNumber(kpis.failed_transactions)}
          sublabel={`Pending: ${formatNumber(kpis.pending_transactions)}`}
          accent="red"
          icon={<XCircle className="w-4 h-4 text-red-400" />}
        />
        <KpiCard
          label="Pending Transactions"
          value={formatNumber(kpis.pending_transactions)}
          sublabel="Awaiting settlement confirmation"
          accent="amber"
          icon={<Clock className="w-4 h-4 text-amber-400" />}
        />
        <KpiCard
          label="Success Rate"
          value={`${kpis.success_rate_pct.toFixed(2)}%`}
          sublabel="Across all payment rails"
          accent="emerald"
        />
        <KpiCard
          label="Avg Transaction Value"
          value={formatINR(kpis.average_transaction_value)}
          sublabel="Gross portfolio mean"
          accent="blue"
        />
        <KpiCard
          label="Open High-Risk Alerts"
          value={formatNumber(kpis.open_high_risk_alerts)}
          sublabel={`${formatNumber(kpis.high_risk_transactions)} scored >= 60`}
          accent="red"
          icon={<ShieldAlert className="w-4 h-4 text-red-400" />}
        />
      </div>

      {/* Primary Time Series Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Transactions Over Time" subtitle="Daily settled + pending + failed volume">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.daily_series}>
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 10 }} minTickGap={24} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }}
                />
                <Area type="monotone" dataKey="transactions" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.18} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Transaction Value Over Time (INR)" subtitle="Daily gross monetary throughput">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.daily_series}>
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 10 }} minTickGap={24} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} tickFormatter={(v) => `₹${(v / 1e5).toFixed(0)}L`} />
                <Tooltip
                  formatter={(v: number) => formatINR(v)}
                  contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }}
                />
                <Line type="monotone" dataKey="value" stroke="#06b6d4" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Operational & Channel Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel title="Status Distribution" subtitle="Success vs Failed vs Pending">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.status_distribution}
                  dataKey="count"
                  nameKey="status"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={2}
                >
                  {data.status_distribution.map((entry) => (
                    <Cell key={entry.status} fill={STATUS_COLORS[entry.status] || '#3b82f6'} />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(v: number) => formatNumber(v)}
                  contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex justify-center gap-4 text-[11px] font-mono">
            {data.status_distribution.map((s) => (
              <div key={s.status} className="flex items-center gap-1.5">
                <span
                  className="w-2.5 h-2.5 rounded-sm"
                  style={{ backgroundColor: STATUS_COLORS[s.status] }}
                />
                <span className="text-slate-300">
                  {s.status}: {formatNumber(s.count)}
                </span>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Volume by Payment Method" subtitle="Count & failure rate comparison">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_payment_method} layout="vertical">
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis dataKey="payment_method" type="category" width={92} tick={{ fill: '#cbd5e1', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }} />
                <Bar dataKey="count" fill="#3b82f6" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Regional Distribution" subtitle="Transactions by Indian city">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_region}>
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="city" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }} />
                <Bar dataKey="count" fill="#06b6d4" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Category Volume + Automated Management Insights */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Volume by Merchant Category" subtitle="Total transaction value per category">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_merchant_category} layout="vertical">
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 10 }} tickFormatter={(v) => `₹${(v / 1e5).toFixed(0)}L`} />
                <YAxis dataKey="category" type="category" width={115} tick={{ fill: '#cbd5e1', fontSize: 10 }} />
                <Tooltip
                  formatter={(v: number) => formatINR(v)}
                  contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }}
                />
                <Bar dataKey="value" fill="#2563eb" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Automated Business Intelligence Insights"
          subtitle="Derived from live database queries (distinguishes correlation from causation)"
        >
          <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
            {insights.map((ins) => (
              <div
                key={ins.insight_id}
                className="p-3 rounded border border-[#1e2f4d] bg-[#08101e]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-100 flex items-center gap-1.5">
                    {ins.severity === 'WARNING' && (
                      <AlertOctagon className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                    )}
                    {ins.title}
                  </span>
                  <span className="text-xs font-mono text-blue-300 shrink-0">
                    {ins.metric_value}
                  </span>
                </div>
                <p className="text-[11px] text-slate-300 mt-1">{ins.summary}</p>
                <p className="text-[10px] text-slate-500 mt-1 italic">{ins.caveat}</p>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
};
