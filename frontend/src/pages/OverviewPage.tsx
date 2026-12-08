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
import { Activity, AlertOctagon, CheckCircle2, Clock, IndianRupee, RefreshCw, ShieldAlert, XCircle } from 'lucide-react';
import { KpiCard } from '../components/KpiCard';
import { Panel } from '../components/Panel';
import { api } from '../services/api';
import { BusinessInsight, OverviewResponse, TransactionRow } from '../types/finance';
import { formatCompactINR, formatINR, formatNumber } from '../utils/formatters';

interface OverviewPageProps {
  liveTransactions: TransactionRow[];
}

const STATUS_COLORS: Record<string, string> = {
  SUCCESS: '#059669',
  FAILED: '#dc2626',
  PENDING: '#d97706',
};

const TOOLTIP_STYLE = {
  backgroundColor: '#ffffff',
  borderColor: '#d1d9e6',
  color: '#0f172a',
  fontSize: 12,
  borderRadius: 4,
};

export const OverviewPage: React.FC<OverviewPageProps> = ({ liveTransactions }) => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [insights, setInsights] = useState<BusinessInsight[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [ov, ins] = await Promise.all([api.getOverview(90), api.getInsights()]);
      setData(ov);
      setInsights(ins.insights || []);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Unable to connect to analytics service');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (liveTransactions.length > 0) {
      const t = window.setTimeout(load, 1500);
      return () => window.clearTimeout(t);
    }
  }, [liveTransactions.length]);

  if (loading && !data) {
    return (
      <div className="bg-white border border-[#e2e6ed] rounded p-6 flex items-center gap-3 text-xs text-slate-600">
        <RefreshCw className="w-4 h-4 animate-spin text-[#0a2540]" />
        <span>Loading transaction intelligence telemetry (waking server if idle)...</span>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="bg-white border border-red-200 rounded p-5 flex items-center justify-between gap-4">
        <div className="text-xs text-red-700">
          <div className="font-semibold text-sm text-red-800">Analytics Service Unreachable</div>
          <div className="mt-1">{error || 'Unable to load overview data.'}</div>
        </div>
        <button
          onClick={load}
          className="px-3.5 py-1.5 text-xs font-medium rounded-sm bg-[#0a2540] text-white hover:bg-[#123456] shrink-0"
        >
          Retry Connection
        </button>
      </div>
    );
  }

  const { kpis } = data;

  return (
    <div className="space-y-5">
      {/* 8 Executive KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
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
          icon={<CheckCircle2 className="w-4 h-4 text-emerald-600" />}
        />
        <KpiCard
          label="Failed Transactions"
          value={formatNumber(kpis.failed_transactions)}
          sublabel={`Pending: ${formatNumber(kpis.pending_transactions)}`}
          accent="red"
          icon={<XCircle className="w-4 h-4 text-red-600" />}
        />
        <KpiCard
          label="Pending Transactions"
          value={formatNumber(kpis.pending_transactions)}
          sublabel="Awaiting settlement confirmation"
          accent="amber"
          icon={<Clock className="w-4 h-4 text-amber-600" />}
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
          icon={<ShieldAlert className="w-4 h-4 text-red-600" />}
        />
      </div>

      {/* Primary Time Series Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Transactions Over Time" subtitle="Daily settled, pending, and failed volume">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.daily_series}>
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={24} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Area type="monotone" dataKey="transactions" stroke="#0a2540" strokeWidth={1.75} fill="#0a2540" fillOpacity={0.08} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Transaction Value Over Time (INR)" subtitle="Daily gross monetary throughput">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.daily_series}>
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={24} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} tickFormatter={(v) => `₹${(v / 1e5).toFixed(0)}L`} />
                <Tooltip formatter={(v: number) => formatINR(v)} contentStyle={TOOLTIP_STYLE} />
                <Line type="monotone" dataKey="value" stroke="#1d4ed8" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Operational & Channel Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel title="Status Distribution" subtitle="Success vs Failed vs Pending">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.status_distribution}
                  dataKey="count"
                  nameKey="status"
                  innerRadius={50}
                  outerRadius={78}
                  paddingAngle={2}
                >
                  {data.status_distribution.map((entry) => (
                    <Cell key={entry.status} fill={STATUS_COLORS[entry.status] || '#0a2540'} />
                  ))}
                </Pie>
                <Tooltip formatter={(v: number) => formatNumber(v)} contentStyle={TOOLTIP_STYLE} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex justify-center gap-4 text-[11px] font-mono pt-1">
            {data.status_distribution.map((s) => (
              <div key={s.status} className="flex items-center gap-1.5">
                <span
                  className="w-2.5 h-2.5 rounded-sm"
                  style={{ backgroundColor: STATUS_COLORS[s.status] }}
                />
                <span className="text-slate-700">
                  {s.status}: {formatNumber(s.count)}
                </span>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Volume by Payment Method" subtitle="Transaction count across rails">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_payment_method} layout="vertical">
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis dataKey="payment_method" type="category" width={92} tick={{ fill: '#334155', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="count" fill="#0a2540" radius={[0, 2, 2, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Regional Distribution" subtitle="Transactions by Indian city">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_region}>
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="count" fill="#0d9488" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Category Volume + Automated Management Insights */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Value by Merchant Category" subtitle="Total gross INR value per category">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_merchant_category} layout="vertical">
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tick={{ fill: '#64748b', fontSize: 10 }} tickFormatter={(v) => `₹${(v / 1e5).toFixed(0)}L`} />
                <YAxis dataKey="category" type="category" width={115} tick={{ fill: '#334155', fontSize: 10 }} />
                <Tooltip formatter={(v: number) => formatINR(v)} contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="value" fill="#1d4ed8" radius={[0, 2, 2, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Automated Management Insights"
          subtitle="Database-backed analytical observations (correlation distinguished from causation)"
        >
          <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
            {insights.map((ins) => (
              <div
                key={ins.insight_id}
                className="p-3 rounded-sm border border-[#e2e6ed] bg-[#fafbfd]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[#0a2540] flex items-center gap-1.5">
                    {ins.severity === 'WARNING' && (
                      <AlertOctagon className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                    )}
                    {ins.title}
                  </span>
                  <span className="text-xs font-mono font-semibold text-[#1d4ed8] shrink-0">
                    {ins.metric_value}
                  </span>
                </div>
                <p className="text-[11px] text-slate-600 mt-1">{ins.summary}</p>
                <p className="text-[10px] text-slate-400 mt-1 italic">{ins.caveat}</p>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
};
