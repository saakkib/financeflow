import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowUpDown, RefreshCw, Search, X } from 'lucide-react';
import { Panel } from '../components/Panel';
import { RiskBadge, StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { TransactionRow } from '../types/finance';
import { formatINR, formatNumber, formatTimestamp } from '../utils/formatters';

interface LiveTransactionsPageProps {
  liveTransactions: TransactionRow[];
  lastBatchTimestamp: string | null;
}

export const LiveTransactionsPage: React.FC<LiveTransactionsPageProps> = ({
  liveTransactions,
  lastBatchTimestamp,
}) => {
  const [rows, setRows] = useState<TransactionRow[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [method, setMethod] = useState('');
  const [minRisk, setMinRisk] = useState('');
  const [sortBy, setSortBy] = useState('tx_timestamp');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [selectedDetail, setSelectedDetail] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);

  const fetchTransactions = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getTransactions({
        search: search || undefined,
        status: status || undefined,
        payment_method: method || undefined,
        min_risk: minRisk ? Number(minRisk) : undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: 25,
      });
      setRows(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } finally {
      setLoading(false);
    }
  }, [search, status, method, minRisk, sortBy, sortOrder, page]);

  useEffect(() => {
    fetchTransactions();
  }, [fetchTransactions]);

  // Merge WebSocket live transactions cleanly onto page 1 when unfiltered
  const displayedRows = useMemo(() => {
    if (page !== 1 || search || status || method || minRisk || sortBy !== 'tx_timestamp' || sortOrder !== 'desc') {
      return rows;
    }
    const existingIds = new Set(rows.map((r) => r.transaction_id));
    const fresh = liveTransactions.filter((t) => !existingIds.has(t.transaction_id));
    return [...fresh, ...rows].slice(0, 25);
  }, [rows, liveTransactions, page, search, status, method, minRisk, sortBy, sortOrder]);

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortOrder((prev) => (prev === 'desc' ? 'asc' : 'desc'));
    } else {
      setSortBy(col);
      setSortOrder('desc');
    }
    setPage(1);
  };

  const openDetail = async (txId: string) => {
    const detail = await api.getTransactionDetail(txId);
    setSelectedDetail(detail);
  };

  return (
    <div className="space-y-4">
      <Panel
        title="Real-Time Transaction Feed"
        subtitle={`Showing database records + live WebSocket stream (${formatNumber(total)} total records${
          lastBatchTimestamp ? ` · Last live push: ${formatTimestamp(lastBatchTimestamp)}` : ''
        })`}
        actions={
          <button
            onClick={fetchTransactions}
            className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded border border-[#1e2f4d] bg-[#132036] hover:bg-[#1a2b47]"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        }
      >
        {/* Filter Controls */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 mb-4">
          <div className="relative lg:col-span-2">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search Tx ID, Customer, Merchant, City..."
              className="w-full pl-8 pr-3 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200 focus:outline-none focus:border-blue-500"
            />
          </div>

          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
          >
            <option value="">All Statuses</option>
            <option value="SUCCESS">SUCCESS</option>
            <option value="FAILED">FAILED</option>
            <option value="PENDING">PENDING</option>
          </select>

          <select
            value={method}
            onChange={(e) => {
              setMethod(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
          >
            <option value="">All Payment Methods</option>
            <option value="UPI">UPI</option>
            <option value="DEBIT_CARD">DEBIT_CARD</option>
            <option value="CREDIT_CARD">CREDIT_CARD</option>
            <option value="NET_BANKING">NET_BANKING</option>
            <option value="IMPS">IMPS</option>
            <option value="NEFT">NEFT</option>
            <option value="WALLET">WALLET</option>
          </select>

          <select
            value={minRisk}
            onChange={(e) => {
              setMinRisk(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs bg-[#070d18] border border-[#1e2f4d] rounded text-slate-200"
          >
            <option value="">All Risk Levels</option>
            <option value="30">Medium+ (&gt;= 30)</option>
            <option value="60">High+ (&gt;= 60)</option>
            <option value="80">Critical (&gt;= 80)</option>
          </select>
        </div>

        {/* Transaction Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-[#1e2f4d] text-[11px] uppercase tracking-wider text-slate-400">
                <th className="py-2 pr-3">Transaction ID</th>
                <th className="py-2 pr-3 cursor-pointer" onClick={() => toggleSort('tx_timestamp')}>
                  <span className="inline-flex items-center gap-1">
                    Timestamp <ArrowUpDown className="w-3 h-3" />
                  </span>
                </th>
                <th className="py-2 pr-3">Customer</th>
                <th className="py-2 pr-3 cursor-pointer" onClick={() => toggleSort('amount')}>
                  <span className="inline-flex items-center gap-1">
                    Amount <ArrowUpDown className="w-3 h-3" />
                  </span>
                </th>
                <th className="py-2 pr-3">Merchant</th>
                <th className="py-2 pr-3">Method</th>
                <th className="py-2 pr-3">Location</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 cursor-pointer" onClick={() => toggleSort('risk_score')}>
                  <span className="inline-flex items-center gap-1">
                    Risk <ArrowUpDown className="w-3 h-3" />
                  </span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#152238]">
              {displayedRows.map((tx) => (
                <tr
                  key={tx.transaction_id}
                  onClick={() => openDetail(tx.transaction_id)}
                  className="hover:bg-[#132036] cursor-pointer transition-colors"
                >
                  <td className="py-2 pr-3 font-mono text-blue-300">{tx.transaction_id}</td>
                  <td className="py-2 pr-3 font-mono text-slate-300 whitespace-nowrap">
                    {formatTimestamp(tx.tx_timestamp)}
                  </td>
                  <td className="py-2 pr-3">
                    <div className="text-slate-200">{tx.customer_name}</div>
                    <div className="text-[10px] font-mono text-slate-500">{tx.customer_id}</div>
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums text-slate-100 whitespace-nowrap">
                    {formatINR(tx.amount)}
                  </td>
                  <td className="py-2 pr-3">
                    <div className="text-slate-200">{tx.merchant_name}</div>
                    <div className="text-[10px] text-slate-500">{tx.merchant_category}</div>
                  </td>
                  <td className="py-2 pr-3 font-mono text-slate-300">{tx.payment_method}</td>
                  <td className="py-2 pr-3 text-slate-300">{tx.location_city}</td>
                  <td className="py-2 pr-3">
                    <StatusBadge value={tx.transaction_status} />
                  </td>
                  <td className="py-2">
                    <RiskBadge level={tx.risk_level} score={tx.risk_score} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="px-2.5 py-1 rounded border border-[#1e2f4d] bg-[#070d18] disabled:opacity-40"
            >
              Previous
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="px-2.5 py-1 rounded border border-[#1e2f4d] bg-[#070d18] disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </Panel>

      {/* Transaction Detail Drawer/Modal */}
      {selectedDetail && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <div className="bg-[#0d1726] border border-[#1e2f4d] rounded-md max-w-2xl w-full p-5 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-[#1e2f4d] pb-3">
              <div>
                <h4 className="text-sm font-mono font-semibold text-blue-300">
                  {selectedDetail.transaction.transaction_id}
                </h4>
                <p className="text-[11px] text-slate-400">
                  {formatTimestamp(selectedDetail.transaction.tx_timestamp)} · Channel:{' '}
                  {selectedDetail.transaction.channel} · Device: {selectedDetail.transaction.device_id}
                </p>
              </div>
              <button
                onClick={() => setSelectedDetail(null)}
                className="p-1 text-slate-400 hover:text-slate-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div className="p-2.5 rounded bg-[#070d18] border border-[#1e2f4d]">
                <div className="text-slate-400 text-[10px] uppercase">Amount</div>
                <div className="font-mono font-semibold text-slate-100 mt-0.5">
                  {formatINR(selectedDetail.transaction.amount)}
                </div>
              </div>
              <div className="p-2.5 rounded bg-[#070d18] border border-[#1e2f4d]">
                <div className="text-slate-400 text-[10px] uppercase">Customer</div>
                <div className="text-slate-200 mt-0.5">{selectedDetail.customer.full_name}</div>
                <div className="text-[10px] text-slate-400">{selectedDetail.customer.customer_segment}</div>
              </div>
              <div className="p-2.5 rounded bg-[#070d18] border border-[#1e2f4d]">
                <div className="text-slate-400 text-[10px] uppercase">Merchant</div>
                <div className="text-slate-200 mt-0.5">{selectedDetail.merchant.merchant_name}</div>
                <div className="text-[10px] text-slate-400">{selectedDetail.merchant.merchant_category}</div>
              </div>
            </div>

            {selectedDetail.risk && (
              <div className="p-3 rounded bg-[#070d18] border border-[#1e2f4d] space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-slate-300">
                    Explainable Risk Breakdown
                  </span>
                  <RiskBadge
                    level={selectedDetail.risk.risk_level}
                    score={selectedDetail.risk.risk_score}
                  />
                </div>
                <p className="text-xs text-slate-300">{selectedDetail.risk.explanation}</p>
                <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-[11px] font-mono pt-1">
                  <div>Amt: {selectedDetail.risk.amount_anomaly_score}</div>
                  <div>Vel: {selectedDetail.risk.velocity_score}</div>
                  <div>Loc: {selectedDetail.risk.location_anomaly_score}</div>
                  <div>Dev: {selectedDetail.risk.new_device_score}</div>
                  <div>Merch: {selectedDetail.risk.merchant_risk_score}</div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
