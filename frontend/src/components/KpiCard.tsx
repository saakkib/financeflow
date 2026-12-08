import React from 'react';

interface KpiCardProps {
  label: string;
  value: string;
  sublabel?: string;
  accent?: 'default' | 'emerald' | 'red' | 'amber' | 'blue';
  icon?: React.ReactNode;
}

const ACCENT_TOP: Record<string, string> = {
  default: 'border-t-[#0a2540]',
  blue: 'border-t-[#0a2540]',
  emerald: 'border-t-emerald-600',
  red: 'border-t-red-600',
  amber: 'border-t-amber-600',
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
      className={`bg-white border border-[#e2e6ed] border-t-2 ${ACCENT_TOP[accent]} rounded px-4 py-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
          {label}
        </span>
        {icon && <span className="text-slate-400">{icon}</span>}
      </div>
      <div className="mt-1.5 text-[22px] font-semibold text-[#0a2540] tabular-nums tracking-tight">
        {value}
      </div>
      {sublabel && (
        <div className="mt-1 text-[11px] text-slate-500 truncate">{sublabel}</div>
      )}
    </div>
  );
};
