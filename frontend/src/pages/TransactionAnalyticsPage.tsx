import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Panel } from '../components/Panel';
import { api } from '../services/api';
import { formatINR, formatNumber } from '../utils/formatters';

const TOOLTIP_STYLE = {
  backgroundColor: '#ffffff',
  borderColor: '#d1d9e6',
  color: '#0f172a',
  fontSize: 12,
  borderRadius: 4,
};

export const TransactionAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [sqlQueries, setSqlQueries] = useState<any[]>([]);
  const [selectedQueryId, setSelectedQueryId] = useState<string>('');
  const [queryResult, setQueryResult] = useState<any | null>(null);
  const [queryError, setQueryError] = useState<string | null>(null);

  useEffect(() => {
    api.getTransactionAnalytics().then(setData).catch(() => {});
    api.getSqlQueries().then((r) => setSqlQueries(r.queries || [])).catch(() => {});
  }, []);

  const handleRunQuery = async (qid: string) => {
    setSelectedQueryId(qid);
    setQueryError(null);
    setQueryResult(null);
    if (!qid) return;
    try {
      const res = await api.runSqlQuery(qid);
      setQueryResult(res);
    } catch (err: any) {
      setQueryError(err.message);
    }
  };

  if (!data) {
    return <div className="text-xs font-mono text-slate-500">Loading transaction analytics...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Daily Transaction Trends & Growth" subtitle="Daily count and day-over-day growth %">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.daily_trends}>
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={24} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Line type="monotone" dataKey="tx_count" stroke="#0a2540" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Monthly Transaction Volume & Avg Ticket" subtitle="Monthly rollups with MoM delta">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.monthly_trends}>
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="tx_count" fill="#1d4ed8" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Hourly Activity Distribution (0–23)" subtitle="Peak hours vs failure rate %">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.hourly_distribution}>
                <CartesianGrid stroke="#e5e9f0" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="hour" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="tx_count" fill="#0d9488" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Payment Channel Comparison" subtitle="Volume, success rate, and average processing time">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                  <th className="py-2 px-2">Channel</th>
                  <th className="py-2 px-2">Transactions</th>
                  <th className="py-2 px-2">Total Value</th>
                  <th className="py-2 px-2">Success %</th>
                  <th className="py-2 px-2">Avg ms</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#eef1f6] font-mono">
                {data.by_channel.map((ch: any) => (
                  <tr key={ch.channel}>
                    <td className="py-2 px-2 text-[#0a2540] font-sans font-semibold">{ch.channel}</td>
                    <td className="py-2 px-2">{formatNumber(ch.tx_count)}</td>
                    <td className="py-2 px-2">{formatINR(ch.total_value)}</td>
                    <td className="py-2 px-2 text-emerald-700 font-medium">{ch.success_rate_pct}%</td>
                    <td className="py-2 px-2 text-slate-700">{ch.avg_processing_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>

      {/* Category Comparison + SQL Catalog Runner */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Merchant Category Comparison" subtitle="Ticket size, volume, and failure rates">
          <div className="overflow-x-auto max-h-72 overflow-y-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                  <th className="py-2 px-2">Category</th>
                  <th className="py-2 px-2">Volume</th>
                  <th className="py-2 px-2">Avg Ticket</th>
                  <th className="py-2 px-2">Failure %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#eef1f6] font-mono">
                {data.by_category.map((cat: any) => (
                  <tr key={cat.category}>
                    <td className="py-2 px-2 font-sans font-medium text-slate-800">{cat.category}</td>
                    <td className="py-2 px-2">{formatNumber(cat.tx_count)}</td>
                    <td className="py-2 px-2">{formatINR(cat.avg_ticket)}</td>
                    <td className="py-2 px-2 text-amber-700">{cat.failure_rate_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel
          title="PostgreSQL SQL Analytics Runner"
          subtitle="Execute any of the 26 documented analytical queries from sql/*.sql"
        >
          <select
            value={selectedQueryId}
            onChange={(e) => handleRunQuery(e.target.value)}
            className="w-full mb-3 px-2.5 py-1.5 text-xs bg-white border border-[#d6dce5] rounded-sm text-slate-800"
          >
            <option value="">Select a documented PostgreSQL query (Q1–Q26)...</option>
            {sqlQueries.map((q) => (
              <option key={q.query_id} value={q.query_id}>
                {q.query_id}: {q.title} ({q.source_file})
              </option>
            ))}
          </select>

          {queryError && (
            <div className="p-2.5 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-sm">
              {queryError}
            </div>
          )}

          {queryResult && (
            <div className="space-y-2">
              <div className="text-[11px] text-slate-600">
                <span className="font-semibold text-[#0a2540]">{queryResult.query_id}:</span>{' '}
                {queryResult.business_question}{' '}
                <span className="font-mono text-slate-500">
                  ({queryResult.row_count} rows in {queryResult.execution_time_ms} ms)
                </span>
              </div>
              <div className="overflow-x-auto max-h-52 overflow-y-auto border border-[#e2e6ed] rounded-sm">
                <table className="w-full text-left text-[11px] font-mono">
                  <thead className="bg-[#f8fafc] text-slate-600">
                    <tr>
                      {queryResult.rows[0] &&
                        Object.keys(queryResult.rows[0]).map((col) => (
                          <th key={col} className="px-2 py-1.5 border-b border-[#e2e6ed]">
                            {col}
                          </th>
                        ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#eef1f6]">
                    {queryResult.rows.slice(0, 15).map((r: any, idx: number) => (
                      <tr key={idx}>
                        {Object.values(r).map((val: any, cIdx: number) => (
                          <td key={cIdx} className="px-2 py-1 text-slate-800 whitespace-nowrap">
                            {val === null ? 'NULL' : String(val)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
};
