export function formatINR(amount: number): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatCompactINR(amount: number): string {
  if (amount >= 1e7) return `₹${(amount / 1e7).toFixed(2)} Cr`;
  if (amount >= 1e5) return `₹${(amount / 1e5).toFixed(2)} L`;
  if (amount >= 1e3) return `₹${(amount / 1e3).toFixed(1)}K`;
  return formatINR(amount);
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('en-IN').format(value);
}

export function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

export function riskColorClass(level: string): string {
  switch (level) {
    case 'CRITICAL':
      return 'bg-red-500/15 text-red-400 border-red-500/40';
    case 'HIGH':
      return 'bg-amber-500/15 text-amber-400 border-amber-500/40';
    case 'MEDIUM':
      return 'bg-sky-500/15 text-sky-300 border-sky-500/40';
    default:
      return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
  }
}

export function statusColorClass(status: string): string {
  switch (status) {
    case 'SUCCESS':
    case 'RESOLVED':
      return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
    case 'FAILED':
    case 'ESCALATED':
      return 'bg-red-500/15 text-red-400 border-red-500/40';
    case 'PENDING':
    case 'UNDER_REVIEW':
      return 'bg-amber-500/15 text-amber-300 border-amber-500/40';
    case 'FALSE_POSITIVE':
      return 'bg-slate-500/15 text-slate-300 border-slate-500/40';
    default:
      return 'bg-blue-500/15 text-blue-300 border-blue-500/40';
  }
}
