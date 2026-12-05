import React, { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Search } from 'lucide-react';
import { KpiCard } from '../components/KpiCard';
import { Panel } from '../components/Panel';
import { RiskBadge, StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { formatCompactINR, formatINR, formatNumber, formatTimestamp } from '../utils/formatters';

export const CustomerAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [search, setSearch] = useState('');
  const [selectedHistory, setSelectedHistory] = useState<any | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => {
      api.getCustomerAnalytics(search).then(setData).catch(() => {});
    }, 200);
    return () => window.clearTimeout(t);
  }, [search]);

  const loadCustomer = async (customerId: string) => {
    const res = await api.getCustomerHistory(customerId);
    setSelectedHistory(res);
  };

  if (!data) {
    return <div className="text-xs font-mono text-slate-400">Loading customer analytics...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <KpiCard
          label="Total Customers"
          value={formatNumber(data.summary.total_customers)}
          sublabel="Synthetic banking identities"
          accent="blue"
        />
        <KpiCard
          label="Active Customers"
          value={formatNumber(data.summary.active_customers)}
          sublabel="With >= 1 recorded transaction"
          accent="emerald"
        />
        <KpiCard
          label="Avg Transaction Spend"
          value={formatINR(data.summary.avg_transaction_spend)}
          sublabel="Across settled transactions"
          accent="blue"
        />
      </div>

      <Panel title="Spending Patterns by Customer Segment" subtitle="Total settled spend across RETAIL, AFFLUENT, HNI, and SME">
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.by_segment}>
              <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
              <XAxis dataKey="segment" tick={{ fill: '#cbd5e1', fontSize: 11 }} />
              <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} tickFormatter={(v) => formatCompactINR(v)} />
              <Tooltip
                formatter={(v: number) => formatINR(v)}
                contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }}
              />
              <Bar dataKey="total_spend" fill="#3b82f6" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel
          title="Top & Searchable Customers"
          subtitle="Click any customer to inspect transaction history"
          actions={
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2 top-2" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search ID, name, city..."
                className="pl-7 pr-2.5 py-1 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
              />
            </div>
          }
        >
          <div className="overflow-x-auto max-h-96 overflow-y-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                  <th className="py-2 pr-3">Customer</th>
                  <th className="py-2 pr-3">Segment</th>
                  <th className="py-2 pr-3">Tx</th>
                  <th className="py-2 pr-3">Total Spend</th>
                  <th className="py-2">Max Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#152238]">
                {data.customers.map((c: any) => (
                  <tr
                    key={c.customer_id}
                    onClick={() => loadCustomer(c.customer_id)}
                    className="hover:bg-[#132036] cursor-pointer"
                  >
                    <td className="py-2 pr-3">
                      <div className="text-slate-200">{c.full_name}</div>
                      <div className="text-[10px] font-mono text-slate-400">
                        {c.customer_id} · {c.city}
                      </div>
                    </td>
                    <td className="py-2 pr-3 font-mono text-slate-300">{c.customer_segment}</td>
                    <td className="py-2 pr-3 font-mono">{formatNumber(c.tx_count)}</td>
                    <td className="py-2 pr-3 font-mono">{formatINR(c.total_spend)}</td>
                    <td className="py-2 font-mono">{c.max_risk_score}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel
          title={
            selectedHistory
              ? `Customer History: ${selectedHistory.customer.full_name}`
              : 'Customer Transaction History'
          }
          subtitle={
            selectedHistory
              ? `${selectedHistory.customer.customer_id} · ${selectedHistory.customer.city} · Segment: ${selectedHistory.customer.customer_segment}`
              : 'Select a customer on the left to inspect recent activity'
          }
        >
          {!selectedHistory ? (
            <div className="text-xs text-slate-400 py-10 text-center">
              Click any row in the customer leaderboard to inspect their historical transactions.
            </div>
          ) : (
            <div className="overflow-x-auto max-h-96 overflow-y-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                    <th className="py-2 pr-2">Timestamp</th>
                    <th className="py-2 pr-2">Merchant</th>
                    <th className="py-2 pr-2">Amount</th>
                    <th className="py-2 pr-2">Status</th>
                    <th className="py-2">Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#152238]">
                  {selectedHistory.transactions.map((t: any) => (
                    <tr key={t.transaction_id}>
                      <td className="py-2 pr-2 font-mono whitespace-nowrap">
                        {formatTimestamp(t.tx_timestamp)}
                      </td>
                      <td className="py-2 pr-2">
                        <div>{t.merchant_name}</div>
                        <div className="text-[10px] text-slate-500">
                          {t.location_city} · {t.payment_method}
                        </div>
                      </td>
                      <td className="py-2 pr-2 font-mono whitespace-nowrap">{formatINR(t.amount)}</td>
                      <td className="py-2 pr-2">
                        <StatusBadge value={t.transaction_status} />
                      </td>
                      <td className="py-2">
                        <RiskBadge level={t.risk_level} score={t.risk_score} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
};
