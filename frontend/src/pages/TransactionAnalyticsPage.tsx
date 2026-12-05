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
    return <div className="text-xs font-mono text-slate-400">Loading transaction analytics...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Daily Transaction Trends & Growth" subtitle="Daily count and day-over-day growth %">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.daily_trends}>
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 10 }} minTickGap={24} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }} />
                <Line type="monotone" dataKey="tx_count" stroke="#3b82f6" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Monthly Transaction Volume & Avg Ticket" subtitle="Monthly rollups with MoM delta">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.monthly_trends}>
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="month" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }} />
                <Bar dataKey="tx_count" fill="#06b6d4" radius={[3, 3, 0, 0]} />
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
                <CartesianGrid stroke="#1e2f4d" strokeDasharray="3 3" />
                <XAxis dataKey="hour" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1220', borderColor: '#1e2f4d', fontSize: 12 }} />
                <Bar dataKey="tx_count" fill="#3b82f6" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Payment Channel Comparison" subtitle="Volume, success rate, and average processing time">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                  <th className="py-2 pr-3">Channel</th>
                  <th className="py-2 pr-3">Transactions</th>
                  <th className="py-2 pr-3">Total Value</th>
                  <th className="py-2 pr-3">Success %</th>
                  <th className="py-2">Avg ms</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#152238] font-mono">
                {data.by_channel.map((ch: any) => (
                  <tr key={ch.channel}>
                    <td className="py-2 pr-3 text-slate-200 font-sans font-medium">{ch.channel}</td>
                    <td className="py-2 pr-3">{formatNumber(ch.tx_count)}</td>
                    <td className="py-2 pr-3">{formatINR(ch.total_value)}</td>
                    <td className="py-2 pr-3 text-emerald-400">{ch.success_rate_pct}%</td>
                    <td className="py-2 text-slate-300">{ch.avg_processing_ms}</td>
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
                <tr className="border-b border-[#1e2f4d] text-[11px] uppercase text-slate-400">
                  <th className="py-2 pr-3">Category</th>
                  <th className="py-2 pr-3">Volume</th>
                  <th className="py-2 pr-3">Avg Ticket</th>
                  <th className="py-2">Failure %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#152238] font-mono">
                {data.by_category.map((cat: any) => (
                  <tr key={cat.category}>
                    <td className="py-2 pr-3 font-sans text-slate-200">{cat.category}</td>
                    <td className="py-2 pr-3">{formatNumber(cat.tx_count)}</td>
                    <td className="py-2 pr-3">{formatINR(cat.avg_ticket)}</td>
                    <td className="py-2 text-amber-300">{cat.failure_rate_pct}%</td>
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
            className="w-full mb-3 px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
          >
            <option value="">Select a documented PostgreSQL query (Q1–Q26)...</option>
            {sqlQueries.map((q) => (
              <option key={q.query_id} value={q.query_id}>
                {q.query_id}: {q.title} ({q.source_file})
              </option>
            ))}
          </select>

          {queryError && (
            <div className="p-2.5 text-xs text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded">
              {queryError}
            </div>
          )}

          {queryResult && (
            <div className="space-y-2">
              <div className="text-[11px] text-slate-300">
                <span className="font-semibold text-blue-300">{queryResult.query_id}:</span>{' '}
                {queryResult.business_question}{' '}
                <span className="font-mono text-slate-400">
                  ({queryResult.row_count} rows in {queryResult.execution_time_ms} ms)
                </span>
              </div>
              <div className="overflow-x-auto max-h-52 overflow-y-auto border border-[#1e2f4d] rounded">
                <table className="w-full text-left text-[11px] font-mono">
                  <thead className="bg-[#070d18] text-slate-400">
                    <tr>
                      {queryResult.rows[0] &&
                        Object.keys(queryResult.rows[0]).map((col) => (
                          <th key={col} className="px-2 py-1.5 border-b border-[#1e2f4d]">
                            {col}
                          </th>
                        ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#152238]">
                    {queryResult.rows.slice(0, 15).map((r: any, idx: number) => (
                      <tr key={idx}>
                        {Object.values(r).map((val: any, cIdx: number) => (
                          <td key={cIdx} className="px-2 py-1 text-slate-200 whitespace-nowrap">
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
