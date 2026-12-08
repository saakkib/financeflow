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
      return 'bg-red-50 text-red-700 border-red-200';
    case 'HIGH':
      return 'bg-amber-50 text-amber-800 border-amber-200';
    case 'MEDIUM':
      return 'bg-sky-50 text-sky-800 border-sky-200';
    default:
      return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  }
}

export function statusColorClass(status: string): string {
  switch (status) {
    case 'SUCCESS':
    case 'RESOLVED':
      return 'bg-emerald-50 text-emerald-700 border-emerald-200';
    case 'FAILED':
    case 'ESCALATED':
      return 'bg-red-50 text-red-700 border-red-200';
    case 'PENDING':
    case 'UNDER_REVIEW':
      return 'bg-amber-50 text-amber-800 border-amber-200';
    case 'FALSE_POSITIVE':
      return 'bg-slate-100 text-slate-600 border-slate-200';
    default:
      return 'bg-blue-50 text-blue-800 border-blue-200';
  }
}
