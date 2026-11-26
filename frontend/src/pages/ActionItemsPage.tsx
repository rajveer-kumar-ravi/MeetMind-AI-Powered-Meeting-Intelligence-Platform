import React, { useCallback, useEffect, useState } from 'react';
import { Calendar, CheckCircle2, Edit2, Plus, Search, Trash2, User } from 'lucide-react';
import { actionItemsApi, getErrorMessage, meetingsApi } from '../services/api';
import { useToast } from '../context/ToastContext';
import type { ActionItem, Meeting } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { formatTimestamp } from '../utils/format';

interface ActionItemsManagerProps {
  scopedMeetingId?: string;
  onSeekTimestamp?: (seconds: number) => void;
}

export const ActionItemsManager: React.FC<ActionItemsManagerProps> = ({
  scopedMeetingId,
  onSeekTimestamp,
}) => {
  const { showToast } = useToast();
  const [items, setItems] = useState<ActionItem[]>([]);
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);

  const [statusFilter, setStatusFilter] = useState('');
  const [meetingFilter, setMeetingFilter] = useState(scopedMeetingId || '');
  const [searchQuery, setSearchQuery] = useState('');

  // Modal / form state
  const [showForm, setShowForm] = useState(false);
  const [editingItem, setEditingItem] = useState<ActionItem | null>(null);
  const [formMeetingId, setFormMeetingId] = useState(scopedMeetingId || '');
  const [formTitle, setFormTitle] = useState('');
  const [formDesc, setFormDesc] = useState('');
  const [formOwner, setFormOwner] = useState('');
  const [formDeadline, setFormDeadline] = useState('');
  const [formPriority, setFormPriority] = useState<'low' | 'medium' | 'high'>('medium');
  const [formStatus, setFormStatus] = useState<'pending' | 'in_progress' | 'completed'>('pending');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [tasksRes, meetingsRes] = await Promise.all([
        actionItemsApi.list({
          meeting_id: scopedMeetingId || meetingFilter || undefined,
          status: statusFilter || undefined,
          q: searchQuery || undefined,
        }),
        scopedMeetingId ? Promise.resolve({ items: [], total: 0 }) : meetingsApi.list(),
      ]);
      setItems(tasksRes);
      if (!scopedMeetingId) {
        setMeetings(meetingsRes.items);
        if (!formMeetingId && meetingsRes.items[0]) {
          setFormMeetingId(meetingsRes.items[0].id);
        }
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load action items'), 'error');
    } finally {
      setLoading(false);
    }
  }, [scopedMeetingId, meetingFilter, statusFilter, searchQuery, showToast, formMeetingId]);

  useEffect(() => {
    loadData();
  }, [statusFilter, meetingFilter, scopedMeetingId]);

  const openCreate = () => {
    setEditingItem(null);
    setFormMeetingId(scopedMeetingId || meetings[0]?.id || '');
    setFormTitle('');
    setFormDesc('');
    setFormOwner('');
    setFormDeadline('');
    setFormPriority('medium');
    setFormStatus('pending');
    setShowForm(true);
  };

  const openEdit = (item: ActionItem) => {
    setEditingItem(item);
    setFormMeetingId(item.meeting_id);
    setFormTitle(item.title);
    setFormDesc(item.description);
    setFormOwner(item.assigned_to || '');
    setFormDeadline(item.deadline || '');
    setFormPriority(item.priority);
    setFormStatus(item.status);
    setShowForm(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingItem) {
        const updated = await actionItemsApi.update(editingItem.id, {
          title: formTitle,
          description: formDesc,
          assigned_to: formOwner || null,
          deadline: formDeadline || null,
          priority: formPriority,
          status: formStatus,
        });
        setItems((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
        showToast('Action item updated', 'success');
      } else {
        const created = await actionItemsApi.create({
          meeting_id: formMeetingId,
          title: formTitle,
          description: formDesc || formTitle,
          assigned_to: formOwner || null,
          deadline: formDeadline || null,
          priority: formPriority,
          status: formStatus,
        });
        setItems((prev) => [created, ...prev]);
        showToast('Action item created', 'success');
      }
      setShowForm(false);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not save action item'), 'error');
    }
  };

  const handleStatusChange = async (
    item: ActionItem,
    nextStatus: 'pending' | 'in_progress' | 'completed'
  ) => {
    try {
      const updated = await actionItemsApi.update(item.id, { status: nextStatus });
      setItems((prev) => prev.map((x) => (x.id === item.id ? updated : x)));
      showToast('Task status updated', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to update status'), 'error');
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await actionItemsApi.delete(id);
      setItems((prev) => prev.filter((x) => x.id !== id));
      showToast('Action item deleted', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to delete task'), 'error');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row gap-3 justify-between">
        <div className="flex flex-col sm:flex-row gap-2.5 flex-1">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadData();
            }}
            className="relative flex-1"
          >
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search tasks or assignees..."
              className="w-full pl-9 pr-4 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
            />
          </form>

          {!scopedMeetingId && (
            <select
              value={meetingFilter}
              onChange={(e) => setMeetingFilter(e.target.value)}
              aria-label="Filter by meeting"
              className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
            >
              <option value="">All Meetings</option>
              {meetings.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.title}
                </option>
              ))}
            </select>
          )}

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
            className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
          </select>
        </div>

        <button
          onClick={openCreate}
          disabled={!scopedMeetingId && meetings.length === 0}
          className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
        >
          <Plus className="w-4 h-4" />
          New Action Item
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSave} className="card-surface p-5 space-y-4 border-indigo-500/50">
          <h3 className="text-sm font-semibold">
            {editingItem ? 'Edit Action Item' : 'Create Action Item'}
          </h3>
          {!scopedMeetingId && !editingItem && (
            <div>
              <label className="block text-xs font-medium mb-1">Meeting</label>
              <select
                value={formMeetingId}
                onChange={(e) => setFormMeetingId(e.target.value)}
                required
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
              >
                {meetings.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.title}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium mb-1">Task Title *</label>
              <input
                type="text"
                required
                minLength={2}
                value={formTitle}
                onChange={(e) => setFormTitle(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium mb-1">Description *</label>
              <textarea
                rows={2}
                required
                minLength={2}
                value={formDesc}
                onChange={(e) => setFormDesc(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Assigned Owner</label>
              <input
                type="text"
                value={formOwner}
                onChange={(e) => setFormOwner(e.target.value)}
                placeholder="Unassigned"
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Deadline</label>
              <input
                type="text"
                value={formDeadline}
                onChange={(e) => setFormDeadline(e.target.value)}
                placeholder="e.g., Friday EOD"
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Priority</label>
              <select
                value={formPriority}
                onChange={(e) => setFormPriority(e.target.value as 'low' | 'medium' | 'high')}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Status</label>
              <select
                value={formStatus}
                onChange={(e) =>
                  setFormStatus(e.target.value as 'pending' | 'in_progress' | 'completed')
                }
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
              >
                <option value="pending">Pending</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="px-3 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 text-white"
            >
              Save Task
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">
          Loading action items...
        </div>
      ) : items.length === 0 ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">
          No action items found.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.id}
              className="card-surface p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
            >
              <div className="space-y-1.5 min-w-0">
                <div className="flex items-center flex-wrap gap-2">
                  <CheckCircle2
                    className={`w-4 h-4 shrink-0 ${
                      item.status === 'completed' ? 'text-emerald-500' : 'text-slate-400'
                    }`}
                  />
                  <span
                    className={`text-sm font-semibold ${
                      item.status === 'completed' ? 'line-through text-slate-400' : ''
                    }`}
                  >
                    {item.title}
                  </span>
                  <StatusBadge value={item.priority} />
                  <StatusBadge value={item.status} />
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">{item.description}</p>
                <div className="flex items-center flex-wrap gap-3 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <User className="w-3 h-3" />
                    {item.assigned_to || 'Unassigned'}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="w-3 h-3" />
                    {item.deadline || 'No deadline specified'}
                  </span>
                  {item.meeting_title && !scopedMeetingId && (
                    <span className="text-indigo-500">{item.meeting_title}</span>
                  )}
                  {item.timestamp_seconds !== null && item.timestamp_seconds !== undefined && (
                    <button
                      onClick={() => onSeekTimestamp?.(item.timestamp_seconds!)}
                      className="font-mono text-indigo-500 hover:underline"
                    >
                      @ {formatTimestamp(item.timestamp_seconds)}
                    </button>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <select
                  value={item.status}
                  onChange={(e) =>
                    handleStatusChange(
                      item,
                      e.target.value as 'pending' | 'in_progress' | 'completed'
                    )
                  }
                  aria-label={`Change status for ${item.title}`}
                  className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
                >
                  <option value="pending">Pending</option>
                  <option value="in_progress">In Progress</option>
                  <option value="completed">Completed</option>
                </select>
                <button
                  onClick={() => openEdit(item)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-500"
                  aria-label={`Edit ${item.title}`}
                >
                  <Edit2 className="w-4 h-4" />
                </button>
                <button
                  onClick={() => handleDelete(item.id)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500"
                  aria-label={`Delete ${item.title}`}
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

export const ActionItemsPage: React.FC = () => (
  <div className="space-y-6">
    <div>
      <h1 className="text-2xl font-bold tracking-tight">Action Item Management</h1>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Track commitments, owners, and deadlines extracted from your meetings.
      </p>
    </div>
    <ActionItemsManager />
  </div>
);
