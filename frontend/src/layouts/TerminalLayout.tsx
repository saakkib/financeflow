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
    <div className="min-h-screen flex bg-[#f7f8fa] text-slate-900">
      {/* Left Navigation Sidebar */}
      <aside className="w-64 shrink-0 bg-white border-r border-[#e2e6ed] flex flex-col">
        <div className="px-5 py-4 border-b border-[#e2e6ed]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-sm bg-[#0a2540] flex items-center justify-center">
              <Activity className="w-4 h-4 text-white" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-wide text-[#0a2540] font-serif">
                FINANCEFLOW
              </div>
              <div className="text-[10px] uppercase tracking-widest text-slate-500">
                Transaction Intelligence
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 py-4 px-3 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const isActive = activePage === item.key;
            return (
              <button
                key={item.key}
                onClick={() => onSelectPage(item.key)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 text-[13px] rounded-sm border-l-2 transition-colors ${
                  isActive
                    ? 'bg-[#f1f5f9] text-[#0a2540] font-semibold border-l-[#0a2540]'
                    : 'text-slate-600 border-l-transparent hover:text-[#0a2540] hover:bg-slate-50'
                }`}
              >
                <span className={isActive ? 'text-[#0a2540]' : 'text-slate-400'}>
                  {item.icon}
                </span>
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[#e2e6ed] bg-[#fafbfd] text-[11px] text-slate-500 leading-relaxed">
          <div className="font-semibold text-[#0a2540] uppercase tracking-wider text-[10px] mb-1">
            Simulated Analytics Mode
          </div>
          Independent portfolio platform using 100% synthetic INR banking data. Not affiliated with any financial institution.
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Institutional Header */}
        <header className="h-16 shrink-0 bg-white border-b border-[#e2e6ed] px-6 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <h1 className="text-base font-semibold text-[#0a2540] tracking-tight">
              {NAV_ITEMS.find((n) => n.key === activePage)?.label}
            </h1>
            <span className="px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider rounded-sm border border-slate-300 bg-slate-100 text-slate-700">
              Simulated Stream
            </span>
          </div>

          <div className="flex items-center gap-3">
            {/* WebSocket Connection Indicator */}
            <div className="flex items-center gap-1.5 text-[11px] font-mono px-2.5 py-1 rounded-sm border border-[#e2e6ed] bg-[#f8fafc] text-slate-700">
              <span
                className={`w-2 h-2 rounded-full ${
                  wsStatus === 'CONNECTED'
                    ? 'bg-emerald-600'
                    : wsStatus === 'RECONNECTING'
                    ? 'bg-amber-500'
                    : 'bg-red-600'
                }`}
              />
              <span>WS: {wsStatus}</span>
            </div>

            {/* Stream Simulation Controls */}
            <div className="flex items-center gap-1.5 bg-[#f8fafc] border border-[#e2e6ed] rounded-sm px-2.5 py-1">
              <span className="text-[11px] font-mono text-slate-500 mr-1">
                SIM: <strong className="text-[#0a2540]">{simStatus}</strong>
              </span>
              <button
                onClick={onStartSim}
                disabled={simStatus === 'RUNNING'}
                title="Start live stream simulation"
                className="p-1 rounded-sm text-emerald-700 hover:bg-emerald-100 disabled:opacity-35"
              >
                <Play className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={onPauseSim}
                disabled={simStatus !== 'RUNNING'}
                title="Pause live stream simulation"
                className="p-1 rounded-sm text-amber-700 hover:bg-amber-100 disabled:opacity-35"
              >
                <Pause className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={onStopSim}
                disabled={simStatus === 'STOPPED'}
                title="Stop live stream simulation"
                className="p-1 rounded-sm text-red-700 hover:bg-red-100 disabled:opacity-35"
              >
                <Square className="w-3.5 h-3.5" />
              </button>
              <select
                aria-label="Stream interval"
                value={simulatorState?.interval_ms ?? 1000}
                onChange={(e) => onChangeInterval(Number(e.target.value))}
                className="ml-1 bg-white border border-[#d6dce5] rounded-sm text-[11px] font-mono text-slate-700 px-1.5 py-0.5"
              >
                <option value={500}>0.5s</option>
                <option value={1000}>1.0s</option>
                <option value={2000}>2.0s</option>
                <option value={5000}>5.0s</option>
              </select>
            </div>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
};
