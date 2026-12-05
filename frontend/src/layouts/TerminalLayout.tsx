import React from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Cpu,
  LayoutDashboard,
  Pause,
  Play,
  Radio,
  ShieldAlert,
  Square,
  Store,
  Users,
} from 'lucide-react';
import { PageKey, SimulationState } from '../types/finance';
import { WsConnectionState } from '../hooks/useLiveTransactions';

interface TerminalLayoutProps {
  activePage: PageKey;
  onSelectPage: (page: PageKey) => void;
  wsStatus: WsConnectionState;
  simulatorState: SimulationState | null;
  onStartSim: () => void;
  onPauseSim: () => void;
  onStopSim: () => void;
  onChangeInterval: (ms: number) => void;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{ key: PageKey; label: string; icon: React.ReactNode }> = [
  { key: 'overview', label: 'Executive Overview', icon: <LayoutDashboard className="w-4 h-4" /> },
  { key: 'live', label: 'Live Transactions', icon: <Radio className="w-4 h-4" /> },
  { key: 'analytics', label: 'Transaction Analytics', icon: <BarChart3 className="w-4 h-4" /> },
  { key: 'risk', label: 'Risk Monitoring', icon: <ShieldAlert className="w-4 h-4" /> },
  { key: 'customers', label: 'Customer Analytics', icon: <Users className="w-4 h-4" /> },
  { key: 'merchants', label: 'Merchant Analytics', icon: <Store className="w-4 h-4" /> },
  { key: 'investigations', label: 'Investigation Center', icon: <AlertTriangle className="w-4 h-4" /> },
  { key: 'health', label: 'System Health', icon: <Cpu className="w-4 h-4" /> },
];

export const TerminalLayout: React.FC<TerminalLayoutProps> = ({
  activePage,
  onSelectPage,
  wsStatus,
  simulatorState,
  onStartSim,
  onPauseSim,
  onStopSim,
  onChangeInterval,
  children,
}) => {
  const simStatus = simulatorState?.status ?? 'STOPPED';

  return (
    <div className="min-h-screen flex bg-[#070d18] text-slate-100">
      {/* Left Navigation Sidebar */}
      <aside className="w-60 shrink-0 bg-[#0a1220] border-r border-[#1e2f4d] flex flex-col">
        <div className="px-4 py-4 border-b border-[#1e2f4d]">
          <div className="flex items-center gap-2">
            <Activity className="w-5 h-5 text-blue-400" />
            <span className="text-sm font-bold tracking-wider uppercase text-slate-100">
              FINANCEFLOW
            </span>
          </div>
          <p className="text-[11px] text-slate-400 mt-1">
            Transaction Intelligence Terminal
          </p>
        </div>

        <nav className="flex-1 py-3 px-2 space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive = activePage === item.key;
            return (
              <button
                key={item.key}
                onClick={() => onSelectPage(item.key)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-medium rounded border transition-colors ${
                  isActive
                    ? 'bg-blue-600/15 text-blue-300 border-blue-500/40'
                    : 'text-slate-400 border-transparent hover:text-slate-200 hover:bg-[#101c30]'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#1e2f4d] text-[10px] text-slate-400 leading-relaxed">
          <div className="font-semibold text-amber-400 uppercase tracking-wider mb-1">
            Simulated Environment
          </div>
          Portfolio system using 100% synthetic INR banking data. Not affiliated with any financial institution.
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Operational Header */}
        <header className="h-14 shrink-0 bg-[#0a1220] border-b border-[#1e2f4d] px-5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              {NAV_ITEMS.find((n) => n.key === activePage)?.label}
            </span>
            <span className="px-2 py-0.5 text-[10px] font-mono uppercase rounded border border-amber-500/30 bg-amber-500/10 text-amber-300">
              SIMULATED STREAM
            </span>
          </div>

          <div className="flex items-center gap-3">
            {/* WebSocket Connection Indicator */}
            <div className="flex items-center gap-1.5 text-[11px] font-mono px-2.5 py-1 rounded border border-[#1e2f4d] bg-[#0d1726]">
              <span
                className={`w-2 h-2 rounded-full ${
                  wsStatus === 'CONNECTED'
                    ? 'bg-emerald-400'
                    : wsStatus === 'RECONNECTING'
                    ? 'bg-amber-400'
                    : 'bg-red-400'
                }`}
              />
              <span className="text-slate-300">WS: {wsStatus}</span>
            </div>

            {/* Stream Simulation Controls */}
            <div className="flex items-center gap-1.5 bg-[#0d1726] border border-[#1e2f4d] rounded px-2 py-1">
              <span className="text-[11px] font-mono text-slate-400 mr-1">
                SIM: <strong className="text-slate-200">{simStatus}</strong>
              </span>
              <button
                onClick={onStartSim}
                disabled={simStatus === 'RUNNING'}
                title="Start live stream simulation"
                className="p-1 rounded text-emerald-400 hover:bg-emerald-500/15 disabled:opacity-40"
              >
                <Play className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={onPauseSim}
                disabled={simStatus !== 'RUNNING'}
                title="Pause live stream simulation"
                className="p-1 rounded text-amber-400 hover:bg-amber-500/15 disabled:opacity-40"
              >
                <Pause className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={onStopSim}
                disabled={simStatus === 'STOPPED'}
                title="Stop live stream simulation"
                className="p-1 rounded text-red-400 hover:bg-red-500/15 disabled:opacity-40"
              >
                <Square className="w-3.5 h-3.5" />
              </button>
              <select
                aria-label="Stream interval"
                value={simulatorState?.interval_ms ?? 1000}
                onChange={(e) => onChangeInterval(Number(e.target.value))}
                className="ml-1 bg-[#070d18] border border-[#1e2f4d] rounded text-[11px] font-mono text-slate-300 px-1.5 py-0.5"
              >
                <option value={500}>0.5s</option>
                <option value={1000}>1.0s</option>
                <option value={2000}>2.0s</option>
                <option value={5000}>5.0s</option>
              </select>
            </div>
          </div>
        </header>

        <main className="flex-1 p-5 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
};
