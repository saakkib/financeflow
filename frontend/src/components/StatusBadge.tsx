import React from 'react';
import { riskColorClass, statusColorClass } from '../utils/formatters';

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => (
  <span
    className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium border rounded-sm ${statusColorClass(
      value
    )}`}
  >
    {value}
  </span>
);

export const RiskBadge: React.FC<{ level: string; score?: number }> = ({
  level,
  score,
}) => (
  <span
    className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-mono font-medium border rounded-sm ${riskColorClass(
      level
    )}`}
  >
    {score !== undefined ? `${score} · ${level}` : level}
  </span>
);
