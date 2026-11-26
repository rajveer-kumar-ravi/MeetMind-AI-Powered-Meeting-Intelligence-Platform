import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  completed: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30',
  processing: 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 border-indigo-500/30',
  running: 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 border-indigo-500/30',
  queued: 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30',
  uploaded: 'bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30',
  failed: 'bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30',
  pending: 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30',
  in_progress: 'bg-sky-500/15 text-sky-600 dark:text-sky-400 border-sky-500/30',
  high: 'bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30',
  medium: 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30',
  low: 'bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30',
  positive: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30',
  negative: 'bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30',
  neutral: 'bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30',
  mixed: 'bg-violet-500/15 text-violet-600 dark:text-violet-400 border-violet-500/30',
};

export const StatusBadge: React.FC<{ value: string; className?: string }> = ({
  value,
  className = '',
}) => {
  const key = value.toLowerCase();
  const style = STATUS_STYLES[key] || STATUS_STYLES.neutral;
  const label = value.replace(/_/g, ' ');
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border capitalize ${style} ${className}`}
    >
      {label}
    </span>
  );
};
