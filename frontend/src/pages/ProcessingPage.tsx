import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Loader2, RefreshCw, XCircle } from 'lucide-react';
import { getErrorMessage, meetingsApi } from '../services/api';
import { useToast } from '../context/ToastContext';
import { usePolling } from '../hooks/usePolling';
import type { Meeting } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { formatDate } from '../utils/format';

const STAGES = [
  { key: 'audio_preprocessing', label: 'Audio Extraction & Normalization' },
  { key: 'transcription', label: 'Whisper Speech-to-Text' },
  { key: 'diarization', label: 'Speaker Diarization' },
  { key: 'nlp_processing', label: 'NLP Insights & Extraction' },
  { key: 'indexing', label: 'FAISS Semantic Indexing' },
];

export const ProcessingPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const focusMeetingId = searchParams.get('meetingId');
  const { showToast } = useToast();

  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);

  const loadMeetings = useCallback(async () => {
    try {
      const res = await meetingsApi.list();
      setMeetings(res.items);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to fetch processing queue'), 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadMeetings();
  }, [loadMeetings]);

  usePolling(loadMeetings, 3000, true);

  const handleRetryOrStart = async (id: string) => {
    try {
      await meetingsApi.startProcess(id);
      showToast('Processing job queued', 'info');
      loadMeetings();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not start processing'), 'error');
    }
  };

  const ordered = [...meetings].sort((a, b) => {
    if (a.id === focusMeetingId) return -1;
    if (b.id === focusMeetingId) return 1;
    return 0;
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Processing Pipeline Status</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Live multi-stage tracking for audio preprocessing, Whisper ASR, diarization, NLP, and FAISS indexing.
          </p>
        </div>
        <button
          onClick={loadMeetings}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh
        </button>
      </div>

      {loading ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">Loading jobs...</div>
      ) : ordered.length === 0 ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">
          No meetings uploaded yet.
        </div>
      ) : (
        <div className="space-y-4">
          {ordered.map((m) => {
            const job = m.latest_job;
            const pct = job?.progress_percent ?? (m.status === 'completed' ? 100 : 0);
            return (
              <div
                key={m.id}
                className={`card-surface p-5 space-y-4 ${
                  m.id === focusMeetingId ? 'ring-2 ring-indigo-500' : ''
                }`}
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <Link
                        to={`/meetings/${m.id}`}
                        className="text-base font-semibold hover:text-indigo-500"
                      >
                        {m.title}
                      </Link>
                      <StatusBadge value={m.status} />
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Uploaded {formatDate(m.created_at)} · Stage:{' '}
                      <span className="font-mono">{job?.current_stage || m.status}</span>
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    {(m.status === 'uploaded' || m.status === 'failed') && (
                      <button
                        onClick={() => handleRetryOrStart(m.id)}
                        className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                      >
                        {m.status === 'failed' ? 'Retry Pipeline' : 'Start Processing'}
                      </button>
                    )}
                    {m.status === 'completed' && (
                      <Link
                        to={`/meetings/${m.id}`}
                        className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        Open Insights
                      </Link>
                    )}
                  </div>
                </div>

                {/* Progress Bar */}
                <div className="space-y-1">
                  <div className="flex justify-between text-xs text-slate-500">
                    <span>Pipeline Progress</span>
                    <span className="font-mono">{pct}%</span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full transition-all duration-500 ${
                        m.status === 'failed'
                          ? 'bg-rose-500'
                          : m.status === 'completed'
                          ? 'bg-emerald-500'
                          : 'bg-indigo-600'
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>

                {/* Stage Breakdown */}
                {job && (
                  <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
                    {STAGES.map((st) => {
                      const detail = job.stage_details?.[st.key];
                      const sStatus = detail?.status || 'pending';
                      return (
                        <div
                          key={st.key}
                          className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 text-xs"
                        >
                          <div className="flex items-center gap-1.5 font-medium">
                            {sStatus === 'completed' && (
                              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                            )}
                            {sStatus === 'running' && (
                              <Loader2 className="w-3.5 h-3.5 text-indigo-500 animate-spin shrink-0" />
                            )}
                            {sStatus === 'failed' && (
                              <XCircle className="w-3.5 h-3.5 text-rose-500 shrink-0" />
                            )}
                            {sStatus === 'pending' && (
                              <span className="w-3 h-3 rounded-full border border-slate-400 shrink-0" />
                            )}
                            <span className="truncate">{st.label}</span>
                          </div>
                          {detail?.note && (
                            <p className="text-[11px] text-slate-500 mt-1 truncate">{detail.note}</p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}

                {m.error_message && (
                  <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-500">
                    {m.error_message}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
