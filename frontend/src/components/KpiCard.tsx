import React from 'react';

interface KpiCardProps {
  label: string;
  value: string;
  sublabel?: string;
  accent?: 'default' | 'emerald' | 'red' | 'amber' | 'blue';
  icon?: React.ReactNode;
}

const ACCENT_BAR: Record<string, string> = {
  default: 'border-l-blue-500',
  blue: 'border-l-blue-500',
  emerald: 'border-l-emerald-500',
  red: 'border-l-red-500',
  amber: 'border-l-amber-500',
};

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  sublabel,
  accent = 'default',
  icon,
}) => {
  return (
    <div
      className={`bg-[#0d1726] border border-[#1e2f4d] border-l-2 ${ACCENT_BAR[accent]} rounded-md px-4 py-3`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
          {label}
        </span>
        {icon && <span className="text-slate-400">{icon}</span>}
      </div>
      <div className="mt-1.5 text-xl font-semibold text-slate-100 tabular-nums font-mono tracking-tight">
        {value}
      </div>
      {sublabel && (
        <div className="mt-1 text-[11px] text-slate-400 truncate">{sublabel}</div>
      )}
    </div>
  );
};
