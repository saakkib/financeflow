import React, { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Panel } from '../components/Panel';
import { api } from '../services/api';
import { formatCompactINR, formatINR, formatNumber } from '../utils/formatters';

const TOOLTIP_STYLE = {
  backgroundColor: '#ffffff',
  borderColor: '#d1d9e6',
  color: '#0f172a',
  fontSize: 12,
  borderRadius: 4,
};

export const MerchantAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [category, setCategory] = useState('');

  useEffect(() => {
    api.getMerchantAnalytics(category).then(setData).catch(() => {});
  }, [category]);

  if (!data) {
    return <div className="text-xs font-mono text-slate-500">Loading merchant analytics...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Merchant Category Value" subtitle="Total transaction value by category">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.categories} layout="vertical">
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tick={{ fill: '#64748b', fontSize: 10 }} tickFormatter={(v) => formatCompactINR(v)} />
                <YAxis dataKey="category" type="category" width={115} tick={{ fill: '#334155', fontSize: 10 }} />
                <Tooltip formatter={(v: number) => formatINR(v)} contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="total_value" fill="#0d9488" radius={[0, 2, 2, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Category Operational Performance" subtitle="Success, failure, and refund rates">
          <div className="overflow-x-auto max-h-64 overflow-y-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                  <th className="py-2 px-2">Category</th>
                  <th className="py-2 px-2">Volume</th>
                  <th className="py-2 px-2">Avg Ticket</th>
                  <th className="py-2 px-2">Success %</th>
                  <th className="py-2 px-2">Fail %</th>
                  <th className="py-2 px-2">Refund %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#eef1f6] font-mono">
                {data.categories.map((c: any) => (
                  <tr key={c.category}>
                    <td className="py-2 px-2 font-sans font-medium text-slate-800">{c.category}</td>
                    <td className="py-2 px-2">{formatNumber(c.tx_count)}</td>
                    <td className="py-2 px-2">{formatINR(c.avg_ticket)}</td>
                    <td className="py-2 px-2 text-emerald-700 font-medium">{c.success_rate_pct}%</td>
                    <td className="py-2 px-2 text-red-700">{c.failure_rate_pct}%</td>
                    <td className="py-2 px-2 text-amber-700">{c.refund_rate_pct}%</td>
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
            className="px-2.5 py-1 text-xs bg-white border border-[#d6dce5] rounded-sm text-slate-800"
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
              <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                <th className="py-2 px-2">Merchant</th>
                <th className="py-2 px-2">Category</th>
                <th className="py-2 px-2">Tx Count</th>
                <th className="py-2 px-2">Total Value</th>
                <th className="py-2 px-2">Avg Ticket</th>
                <th className="py-2 px-2">Success %</th>
                <th className="py-2 px-2">Failure %</th>
                <th className="py-2 px-2">Refund %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#eef1f6] font-mono">
              {data.merchants.map((m: any) => (
                <tr key={m.merchant_id} className="hover:bg-[#f8fafc]">
                  <td className="py-2 px-2 font-sans">
                    <div className="font-medium text-slate-800">{m.merchant_name}</div>
                    <div className="text-[10px] text-slate-400 font-mono">
                      {m.merchant_id} · {m.city}
                    </div>
                  </td>
                  <td className="py-2 px-2 font-sans text-slate-700">{m.merchant_category}</td>
                  <td className="py-2 px-2">{formatNumber(m.tx_count)}</td>
                  <td className="py-2 px-2 font-medium text-[#0a2540]">{formatINR(m.total_value)}</td>
                  <td className="py-2 px-2">{formatINR(m.avg_ticket)}</td>
                  <td className="py-2 px-2 text-emerald-700 font-medium">{m.success_rate_pct}%</td>
                  <td className="py-2 px-2 text-red-700">{m.failure_rate_pct}%</td>
                  <td className="py-2 px-2 text-amber-700">{m.refund_rate_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
};
