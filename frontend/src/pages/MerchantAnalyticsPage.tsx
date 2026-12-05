import React, { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Panel } from '../components/Panel';
import { api } from '../services/api';
import { formatCompactINR, formatINR, formatNumber } from '../utils/formatters';

export const MerchantAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [category, setCategory] = useState('');

  useEffect(() => {
    api.getMerchantAnalytics(category).then(setData).catch(() => {});
  }, [category]);

  if (!data) {
    return <div className="text-xs font-mono text-slate-400">Loading merchant analytics...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Merchant Category Value" subtitle="Total transaction value by category">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.categories} layout="vertical">
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 10 }} tickFormatter={(v) => formatCompactINR(v)} />
                <YAxis dataKey="category" type="category" width={115} tick={{ fill: '#cbd5e1', fontSize: 10 }} />
                <Tooltip
                  formatter={(v: number) => formatINR(v)}
                  contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }}
                />
                <Bar dataKey="total_value" fill="#06b6d4" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Category Operational Performance" subtitle="Success, failure, and refund rates">
          <div className="overflow-x-auto max-h-64 overflow-y-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                  <th className="py-2 pr-3">Category</th>
                  <th className="py-2 pr-3">Volume</th>
                  <th className="py-2 pr-3">Avg Ticket</th>
                  <th className="py-2 pr-3">Success %</th>
                  <th className="py-2 pr-3">Fail %</th>
                  <th className="py-2">Refund %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#152238] font-mono">
                {data.categories.map((c: any) => (
                  <tr key={c.category}>
                    <td className="py-2 pr-3 font-sans text-slate-200">{c.category}</td>
                    <td className="py-2 pr-3">{formatNumber(c.tx_count)}</td>
                    <td className="py-2 pr-3">{formatINR(c.avg_ticket)}</td>
                    <td className="py-2 pr-3 text-emerald-400">{c.success_rate_pct}%</td>
                    <td className="py-2 pr-3 text-red-400">{c.failure_rate_pct}%</td>
                    <td className="py-2 text-amber-300">{c.refund_rate_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>

      <Panel
        title="Merchant Performance Leaderboard"
        subtitle="Volume, value, average ticket size, success/failure/refund rates"
        actions={
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="px-2.5 py-1 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
          >
            <option value="">All Categories</option>
            {data.categories.map((c: any) => (
              <option key={c.category} value={c.category}>
                {c.category}
              </option>
            ))}
          </select>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                <th className="py-2 pr-3">Merchant</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Tx Count</th>
                <th className="py-2 pr-3">Total Value</th>
                <th className="py-2 pr-3">Avg Ticket</th>
                <th className="py-2 pr-3">Success %</th>
                <th className="py-2 pr-3">Failure %</th>
                <th className="py-2">Refund %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#152238] font-mono">
              {data.merchants.map((m: any) => (
                <tr key={m.merchant_id} className="hover:bg-[#132036]">
                  <td className="py-2 pr-3 font-sans">
                    <div className="text-slate-200">{m.merchant_name}</div>
                    <div className="text-[10px] text-slate-500 font-mono">
                      {m.merchant_id} · {m.city}
                    </div>
                  </td>
                  <td className="py-2 pr-3 font-sans text-slate-300">{m.merchant_category}</td>
                  <td className="py-2 pr-3">{formatNumber(m.tx_count)}</td>
                  <td className="py-2 pr-3">{formatINR(m.total_value)}</td>
                  <td className="py-2 pr-3">{formatINR(m.avg_ticket)}</td>
                  <td className="py-2 pr-3 text-emerald-400">{m.success_rate_pct}%</td>
                  <td className="py-2 pr-3 text-red-400">{m.failure_rate_pct}%</td>
                  <td className="py-2 text-amber-300">{m.refund_rate_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
};
