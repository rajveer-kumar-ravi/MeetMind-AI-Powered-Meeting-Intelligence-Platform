import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Play, Plus, Search, Trash2 } from 'lucide-react';
import { getErrorMessage, meetingsApi } from '../services/api';
import { useToast } from '../context/ToastContext';
import type { Meeting } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { formatDate, formatDuration } from '../utils/format';

export const MeetingsListPage: React.FC = () => {
  const { showToast } = useToast();
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const fetchMeetings = async () => {
    setLoading(true);
    try {
      const res = await meetingsApi.list({
        q: query || undefined,
        status: statusFilter || undefined,
      });
      setMeetings(res.items);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load meetings'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMeetings();
  }, [statusFilter]);

  const handleDelete = async (id: string, title: string) => {
    try {
      await meetingsApi.delete(id);
      setMeetings((prev) => prev.filter((m) => m.id !== id));
      showToast(`Deleted "${title}"`, 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Delete failed'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Meetings</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Browse recordings, launch processing, and inspect transcripts and insights.
          </p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold bg-indigo-600 hover:bg-indigo-700 text-white"
        >
          <Plus className="w-4 h-4" />
          Upload Meeting
        </Link>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            fetchMeetings();
          }}
          className="relative flex-1"
        >
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search meeting titles..."
            className="w-full pl-9 pr-4 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </form>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
        >
          <option value="">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="queued">Queued</option>
          <option value="uploaded">Uploaded</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      {loading ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">Loading meetings...</div>
      ) : meetings.length === 0 ? (
        <div className="card-surface p-10 text-center text-sm text-slate-500">
          No meetings match your filter.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {meetings.map((m) => (
            <div key={m.id} className="card-surface p-5 flex flex-col justify-between gap-4">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <Link
                    to={`/meetings/${m.id}`}
                    className="text-base font-semibold hover:text-indigo-500 line-clamp-1"
                  >
                    {m.title}
                  </Link>
                  <StatusBadge value={m.status} />
                </div>
                {m.description && (
                  <p className="text-xs text-slate-500 dark:text-slate-400 line-clamp-2">
                    {m.description}
                  </p>
                )}
                <div className="flex flex-wrap gap-3 text-xs text-slate-500">
                  <span>{formatDate(m.created_at)}</span>
                  <span>Duration: {formatDuration(m.duration_seconds)}</span>
                  <span>Speakers: {m.speaker_count}</span>
                  {m.language && <span>Lang: {m.language.toUpperCase()}</span>}
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-slate-800">
                <Link
                  to={`/meetings/${m.id}`}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-500 hover:underline"
                >
                  <Play className="w-3.5 h-3.5" />
                  Open Workspace
                </Link>
                <button
                  onClick={() => handleDelete(m.id, m.title)}
                  className="text-slate-400 hover:text-rose-500 p-1 rounded"
                  aria-label={`Delete ${m.title}`}
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
