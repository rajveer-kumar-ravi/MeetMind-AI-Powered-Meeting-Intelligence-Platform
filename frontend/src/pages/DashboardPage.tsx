import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  CheckSquare,
  Clock,
  FileAudio,
  ListTodo,
  Plus,
  Search,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { getErrorMessage, meetingsApi } from '../services/api';
import type { DashboardStats } from '../types';
import { formatDate, formatDuration } from '../utils/format';
import { StatusBadge } from '../components/StatusBadge';

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    meetingsApi
      .dashboardStats()
      .then((data) => {
        if (mounted) setStats(data);
      })
      .catch((err) => {
        if (mounted) setError(getErrorMessage(err, 'Failed to load dashboard metrics'));
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-8 w-56 bg-slate-200 dark:bg-slate-800 rounded" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 card-surface" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !stats) {
    return (
      <div className="card-surface p-6 text-rose-500 text-sm">
        {error || 'Unable to load dashboard.'}
      </div>
    );
  }

  const kpis = [
    {
      label: 'Total Meetings',
      value: stats.total_meetings,
      sub: `${stats.completed_meetings} processed`,
      icon: FileAudio,
      color: 'text-indigo-500',
    },
    {
      label: 'Recorded Hours',
      value: `${stats.total_recorded_hours.toFixed(2)}h`,
      sub: `${stats.processing_meetings} active in queue`,
      icon: Clock,
      color: 'text-emerald-500',
    },
    {
      label: 'Total Action Items',
      value: stats.total_action_items,
      sub: `${stats.completed_action_items} completed`,
      icon: ListTodo,
      color: 'text-cyan-500',
    },
    {
      label: 'Pending Tasks',
      value: stats.pending_action_items,
      sub: 'Across all meetings',
      icon: CheckSquare,
      color: 'text-amber-500',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Meeting Intelligence Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Overview of processed recordings, speaker participation, and extracted action items.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link
            to="/search"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Search className="w-4 h-4" />
            Ask Meetings
          </Link>
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold bg-indigo-600 hover:bg-indigo-700 text-white"
          >
            <Plus className="w-4 h-4" />
            Upload Recording
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="card-surface p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {k.label}
                </span>
                <Icon className={`w-4 h-4 ${k.color}`} />
              </div>
              <p className="text-2xl font-bold mt-2">{k.value}</p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{k.sub}</p>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Meetings */}
        <div className="card-surface p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold">Recent Meetings</h2>
            <Link to="/meetings" className="text-xs font-medium text-indigo-500 hover:underline">
              View all
            </Link>
          </div>

          {stats.recent_meetings.length === 0 ? (
            <div className="py-10 text-center space-y-3">
              <p className="text-sm text-slate-500">No meetings uploaded yet.</p>
              <Link
                to="/upload"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-indigo-600 text-white"
              >
                Upload your first meeting
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-slate-800">
              {stats.recent_meetings.map((m) => (
                <Link
                  key={m.id}
                  to={`/meetings/${m.id}`}
                  className="py-3 flex items-center justify-between gap-4 hover:bg-slate-50 dark:hover:bg-slate-800/40 px-2 rounded-lg transition-colors"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">{m.title}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {formatDate(m.created_at)} · {formatDuration(m.duration_seconds)} ·{' '}
                      {m.speaker_count} speakers
                    </p>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    {m.latest_job && (m.status === 'processing' || m.status === 'queued') && (
                      <span className="text-xs font-mono text-indigo-500 flex items-center gap-1">
                        <Activity className="w-3.5 h-3.5 animate-pulse" />
                        {m.latest_job.progress_percent}%
                      </span>
                    )}
                    <StatusBadge value={m.status} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        {/* Speaker Participation Stats */}
        <div className="card-surface p-5">
          <h2 className="text-base font-semibold mb-4">Speaker Participation (sec)</h2>
          {stats.speaker_participation.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-xs text-slate-500">
              Process a meeting to view speaker metrics.
            </div>
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.speaker_participation} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="speaker" type="category" width={85} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_speaking_time" name="Seconds" radius={[0, 4, 4, 0]}>
                    {stats.speaker_participation.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color || '#6366f1'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
