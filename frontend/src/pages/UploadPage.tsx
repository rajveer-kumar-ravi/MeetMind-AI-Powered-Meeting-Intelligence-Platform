import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileAudio, UploadCloud, X } from 'lucide-react';
import { getErrorMessage, meetingsApi } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatBytes } from '../utils/format';

const ALLOWED_EXTS = ['.mp3', '.wav', '.m4a', '.mp4', '.webm'];

export const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [meetingDate, setMeetingDate] = useState('');
  const [autoProcess, setAutoProcess] = useState(true);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const validateAndSetFile = (selected: File) => {
    const ext = '.' + (selected.name.split('.').pop()?.toLowerCase() || '');
    if (!ALLOWED_EXTS.includes(ext)) {
      setError(`Unsupported file '${ext}'. Allowed formats: MP3, WAV, M4A, MP4, WEBM.`);
      return;
    }
    if (selected.size > 500 * 1024 * 1024) {
      setError('File exceeds maximum allowed size of 500 MB.');
      return;
    }
    setError(null);
    setFile(selected);
    if (!title.trim()) {
      setTitle(selected.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' '));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError('Please select a recording file to upload.');
      return;
    }
    if (title.trim().length < 2) {
      setError('Meeting title must be at least 2 characters.');
      return;
    }

    setUploading(true);
    setError(null);
    setUploadPct(0);

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('title', title.trim());
      if (description.trim()) formData.append('description', description.trim());
      if (meetingDate) formData.append('meeting_date', new Date(meetingDate).toISOString());

      const meeting = await meetingsApi.upload(formData, setUploadPct);
      showToast('Recording uploaded securely', 'success');

      if (autoProcess) {
        await meetingsApi.startProcess(meeting.id);
        showToast('AI pipeline started in background', 'info');
        navigate(`/processing?meetingId=${meeting.id}`);
      } else {
        navigate(`/meetings/${meeting.id}`);
      }
    } catch (err) {
      const msg = getErrorMessage(err, 'Upload failed');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Upload Meeting Recording</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Supports MP3, WAV, M4A, MP4, and WEBM up to 500 MB. Audio is extracted, normalized,
          transcribed, diarized, and analyzed locally.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="card-surface p-6 space-y-5">
        {error && (
          <div
            role="alert"
            className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-500 text-xs font-medium"
          >
            {error}
          </div>
        )}

        {/* Dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            if (e.dataTransfer.files[0]) validateAndSetFile(e.dataTransfer.files[0]);
          }}
          className={`border-2 border-dashed rounded-xl p-8 text-center transition-colors ${
            dragOver
              ? 'border-indigo-500 bg-indigo-500/5'
              : 'border-slate-300 dark:border-slate-700 hover:border-indigo-500/60'
          }`}
        >
          {file ? (
            <div className="flex items-center justify-between gap-3 bg-slate-100 dark:bg-slate-800 px-4 py-3 rounded-lg">
              <div className="flex items-center gap-3 min-w-0">
                <FileAudio className="w-5 h-5 text-indigo-500 shrink-0" />
                <div className="text-left min-w-0">
                  <p className="text-sm font-medium truncate">{file.name}</p>
                  <p className="text-xs text-slate-500">{formatBytes(file.size)}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setFile(null)}
                className="text-slate-400 hover:text-rose-500 p-1"
                aria-label="Remove selected file"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <label className="cursor-pointer block space-y-2">
              <UploadCloud className="w-10 h-10 text-indigo-500 mx-auto" />
              <p className="text-sm font-medium">
                Drag and drop recording here, or <span className="text-indigo-500">browse files</span>
              </p>
              <p className="text-xs text-slate-500">MP3, WAV, M4A, MP4, WEBM</p>
              <input
                type="file"
                accept=".mp3,.wav,.m4a,.mp4,.webm,audio/*,video/*"
                onChange={(e) => {
                  if (e.target.files?.[0]) validateAndSetFile(e.target.files[0]);
                }}
                className="hidden"
                data-testid="meeting-file-input"
              />
            </label>
          )}
        </div>

        <div>
          <label className="block text-xs font-medium mb-1.5">Meeting Title *</label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Q4 Backend Architecture Review"
            className="w-full px-3.5 py-2.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1.5">Meeting Date (Optional)</label>
            <input
              type="date"
              value={meetingDate}
              onChange={(e) => setMeetingDate(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
          <div className="flex items-end pb-2">
            <label className="inline-flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="checkbox"
                checked={autoProcess}
                onChange={(e) => setAutoProcess(e.target.checked)}
                className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              <span>Start AI analysis automatically</span>
            </label>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium mb-1.5">Description / Agenda</label>
          <textarea
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Optional context or participants..."
            className="w-full px-3.5 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        {uploading && (
          <div className="space-y-1.5">
            <div className="flex justify-between text-xs">
              <span>Uploading recording...</span>
              <span>{uploadPct}%</span>
            </div>
            <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-indigo-600 transition-all"
                style={{ width: `${uploadPct}%` }}
              />
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={uploading}
          className="w-full py-2.5 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50"
        >
          {uploading ? 'Uploading...' : 'Upload & Continue'}
        </button>
      </form>
    </div>
  );
};
