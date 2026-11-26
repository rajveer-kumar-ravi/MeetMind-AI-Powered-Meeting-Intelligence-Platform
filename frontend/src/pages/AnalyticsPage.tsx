import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { getErrorMessage, meetingsApi } from '../services/api';
import { useToast } from '../context/ToastContext';
import type { DashboardStats } from '../types';

export const AnalyticsPage: React.FC = () => {
  const { showToast } = useToast();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    meetingsApi
      .dashboardStats()
      .then(setStats)
      .catch((err) => showToast(getErrorMessage(err, 'Failed to load analytics'), 'error'))
      .finally(() => setLoading(false));
  }, [showToast]);

  if (loading || !stats) {
    return (
      <div className="card-surface p-8 text-center text-sm text-slate-500">
        Loading analytics...
      </div>
    );
  }

  const taskData = [
    { name: 'Pending', value: stats.pending_action_items, color: '#f59e0b' },
    { name: 'Completed', value: stats.completed_action_items, color: '#10b981' },
  ].filter((x) => x.value > 0);

  const meetingStatusData = [
    { name: 'Completed', value: stats.completed_meetings, color: '#10b981' },
    { name: 'Processing', value: stats.processing_meetings, color: '#6366f1' },
    { name: 'Failed', value: stats.failed_meetings, color: '#f43f5e' },
  ].filter((x) => x.value > 0);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Organization Analytics</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Aggregate speaking time, task completion, and meeting pipeline metrics computed from
          recorded meetings.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <h2 className="text-sm font-semibold mb-4">Top Speakers Across Meetings (seconds)</h2>
          {stats.speaker_participation.length === 0 ? (
            <p className="text-xs text-slate-500 py-12 text-center">No speaker data available yet.</p>
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.speaker_participation}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                  <XAxis dataKey="speaker" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_speaking_time" name="Speaking Time (s)" radius={[6, 6, 0, 0]}>
                    {stats.speaker_participation.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color || '#6366f1'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          <div className="card-surface p-5">
            <h2 className="text-sm font-semibold mb-4">Action Items Status</h2>
            {taskData.length === 0 ? (
              <p className="text-xs text-slate-500 py-12 text-center">No action items yet.</p>
            ) : (
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={taskData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={70}>
                      {taskData.map((entry, idx) => (
                        <Cell key={idx} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div className="card-surface p-5">
            <h2 className="text-sm font-semibold mb-4">Meeting Pipeline Outcomes</h2>
            {meetingStatusData.length === 0 ? (
              <p className="text-xs text-slate-500 py-12 text-center">No meetings yet.</p>
            ) : (
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={meetingStatusData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={70}
                    >
                      {meetingStatusData.map((entry, idx) => (
                        <Cell key={idx} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
