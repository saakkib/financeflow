import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { KpiCard } from '../components/KpiCard';
import { Panel } from '../components/Panel';
import { StatusBadge } from '../components/StatusBadge';
import { WsConnectionState } from '../hooks/useLiveTransactions';
import { api } from '../services/api';
import { formatNumber, formatTimestamp } from '../utils/formatters';

interface SystemHealthPageProps {
  wsStatus: WsConnectionState;
}

export const SystemHealthPage: React.FC<SystemHealthPageProps> = ({ wsStatus }) => {
  const [health, setHealth] = useState<any | null>(null);

  const load = () => {
    api.getHealth().then(setHealth).catch(() => {});
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 5000);
    return () => window.clearInterval(timer);
  }, []);

  if (!health) {
    return <div className="text-xs font-mono text-slate-500">Loading system telemetry...</div>;
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <KpiCard
          label="Backend API"
          value={health.api_status}
          sublabel="FastAPI REST + Uvicorn"
          accent="emerald"
        />
        <KpiCard
          label="Database Engine"
          value={health.database.connected ? health.database.dialect.toUpperCase() : 'DISCONNECTED'}
          sublabel={health.database.error || 'Connection pool healthy'}
          accent={health.database.connected ? 'emerald' : 'red'}
        />
        <KpiCard
          label="WebSocket Stream"
          value={wsStatus}
          sublabel={`Active clients: ${health.websocket.active_connections}`}
          accent={wsStatus === 'CONNECTED' ? 'emerald' : 'amber'}
        />
        <KpiCard
          label="Transaction Simulator"
          value={health.simulator.status}
          sublabel={`Live processed: ${formatNumber(health.simulator.total_live_processed)}`}
          accent={health.simulator.status === 'RUNNING' ? 'blue' : 'amber'}
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <KpiCard
          label="Total Records Processed"
          value={formatNumber(health.records.total_transactions)}
          accent="blue"
        />
        <KpiCard
          label="Risk-Scored Records"
          value={formatNumber(health.records.total_risk_scored)}
          accent="blue"
        />
        <KpiCard
          label="Generated Risk Alerts"
          value={formatNumber(health.records.total_alerts)}
          accent="amber"
        />
        <KpiCard
          label="Data Validation Failures"
          value={formatNumber(health.records.data_quality_failures)}
          sublabel="Quarantined in data_quality_logs"
          accent={health.records.data_quality_failures > 0 ? 'amber' : 'emerald'}
        />
      </div>

      <Panel
        title="Data Quality Quarantine & Recent System Errors"
        subtitle="Invalid records are logged for audit—never silently discarded"
        actions={
          <button
            onClick={load}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-sm border border-[#d6dce5] bg-white text-[#0a2540] hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        }
      >
        {health.simulator.last_error && (
          <div className="mb-3 p-3 rounded-sm border border-red-200 bg-red-50 text-xs text-red-700">
            Last Simulator Error: {health.simulator.last_error}
          </div>
        )}

        {health.recent_validation_failures.length === 0 ? (
          <div className="text-xs text-slate-500 py-6 text-center">
            No data validation failures logged.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#e2e6ed] bg-[#f8fafc] text-[11px] uppercase text-slate-500">
                  <th className="py-2 px-2">Logged At</th>
                  <th className="py-2 px-2">Batch ID</th>
                  <th className="py-2 px-2">Raw Tx ID</th>
                  <th className="py-2 px-2">Category</th>
                  <th className="py-2 px-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#eef1f6] font-mono">
                {health.recent_validation_failures.map((dq: any) => (
                  <tr key={dq.quality_log_id}>
                    <td className="py-2 px-2 whitespace-nowrap text-slate-600">{formatTimestamp(dq.logged_at)}</td>
                    <td className="py-2 px-2">{dq.batch_id}</td>
                    <td className="py-2 px-2">{dq.raw_transaction_id || 'N/A'}</td>
                    <td className="py-2 px-2">
                      <StatusBadge value={dq.failure_category} />
                    </td>
                    <td className="py-2 px-2 font-sans text-slate-700">{dq.failure_reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
};
