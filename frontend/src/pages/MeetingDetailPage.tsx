import React, { useCallback, useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  ArrowLeft,
  BarChart3,
  CheckSquare,
  FileText,
  LayoutGrid,
  MessageSquareText,
  Play,
  Send,
  Sparkles,
} from 'lucide-react';
import {
  getErrorMessage,
  insightsApi,
  meetingsApi,
  searchApi,
  transcriptApi,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import type {
  AnalyticsResponse,
  Decision,
  Entity,
  Meeting,
  MeetingSummary,
  SearchResponse,
  Topic,
  TranscriptSegment,
} from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { TranscriptViewer } from '../components/TranscriptViewer';
import { SummaryInsightsView } from '../components/SummaryInsightsView';
import { SpeakerAnalyticsCharts } from '../components/SpeakerAnalyticsCharts';
import { ActionItemsManager } from './ActionItemsPage';
import { formatDate, formatDuration, formatTimestamp } from '../utils/format';

type TabKey = 'overview' | 'transcript' | 'summary' | 'action_items' | 'analytics' | 'ask';

export const MeetingDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { showToast } = useToast();

  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [segments, setSegments] = useState<TranscriptSegment[]>([]);
  const [summary, setSummary] = useState<MeetingSummary | null>(null);
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [topics, setTopics] = useState<Topic[]>([]);
  const [entities, setEntities] = useState<Entity[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [seekTarget, setSeekTarget] = useState<number | null>(null);

  // Scoped Ask Meeting QA state
  const [askQuery, setAskQuery] = useState('');
  const [askLoading, setAskLoading] = useState(false);
  const [askResult, setAskResult] = useState<SearchResponse | null>(null);

  const loadAll = useCallback(async () => {
    if (!id) return;
    try {
      const m = await meetingsApi.get(id);
      setMeeting(m);

      if (m.status === 'completed') {
        const [tr, sum, dec, top, ent, ana] = await Promise.all([
          transcriptApi.get(id),
          insightsApi.summary(id).catch(() => null),
          insightsApi.decisions(id).catch(() => []),
          insightsApi.topics(id).catch(() => []),
          insightsApi.entities(id).catch(() => []),
          insightsApi.analytics(id).catch(() => null),
        ]);
        setSegments(tr.segments);
        setSummary(sum);
        setDecisions(dec);
        setTopics(top);
        setEntities(ent);
        setAnalytics(ana);
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load meeting details'), 'error');
    } finally {
      setLoading(false);
    }
  }, [id, showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleStartProcessing = async () => {
    if (!id) return;
    try {
      await meetingsApi.startProcess(id);
      showToast('Processing started', 'info');
      loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not start processing'), 'error');
    }
  };

  const handleJumpToTimestamp = (seconds: number) => {
    setSeekTarget(seconds);
    setActiveTab('transcript');
  };

  const handleAskMeeting = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id || askQuery.trim().length < 2) return;
    setAskLoading(true);
    try {
      const res = await searchApi.query({
        query: askQuery.trim(),
        meeting_id: id,
        top_k: 5,
      });
      setAskResult(res);
    } catch (err) {
      showToast(getErrorMessage(err, 'Search failed'), 'error');
    } finally {
      setAskLoading(false);
    }
  };

  if (loading) {
    return <div className="card-surface p-8 text-center text-sm text-slate-500">Loading meeting...</div>;
  }

  if (!meeting) {
    return <div className="card-surface p-8 text-center text-sm text-rose-500">Meeting not found.</div>;
  }

  const tabs: Array<{ key: TabKey; label: string; icon: React.ElementType }> = [
    { key: 'overview', label: 'Overview', icon: LayoutGrid },
    { key: 'transcript', label: 'Transcript', icon: MessageSquareText },
    { key: 'summary', label: 'Summary', icon: Sparkles },
    { key: 'action_items', label: 'Action Items', icon: CheckSquare },
    { key: 'analytics', label: 'Analytics', icon: BarChart3 },
    { key: 'ask', label: 'Ask Meeting', icon: FileText },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/meetings"
            className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-indigo-500"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to meetings
          </Link>
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight">{meeting.title}</h1>
            <StatusBadge value={meeting.status} />
          </div>
          <p className="text-xs text-slate-500">
            {formatDate(meeting.created_at)} · Duration: {formatDuration(meeting.duration_seconds)} ·{' '}
            {meeting.speaker_count} speakers{' '}
            {meeting.language ? `· Language: ${meeting.language.toUpperCase()}` : ''}
          </p>
        </div>

        {(meeting.status === 'uploaded' || meeting.status === 'failed') && (
          <button
            onClick={handleStartProcessing}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
          >
            <Play className="w-4 h-4" />
            {meeting.status === 'failed' ? 'Retry Processing' : 'Run AI Pipeline'}
          </button>
        )}
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-200 dark:border-slate-800 flex gap-1 overflow-x-auto">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
                active
                  ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400'
                  : 'border-transparent text-slate-500 hover:text-slate-900 dark:hover:text-slate-200'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {meeting.status !== 'completed' && activeTab !== 'overview' ? (
        <div className="card-surface p-8 text-center space-y-3">
          <p className="text-sm text-slate-500">
            Current status: <strong className="uppercase">{meeting.status}</strong>. Run or wait for
            processing to unlock transcripts, summaries, analytics, and semantic Q&A.
          </p>
          <Link
            to={`/processing?meetingId=${meeting.id}`}
            className="inline-flex px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
          >
            View Processing Status
          </Link>
        </div>
      ) : (
        <>
          {activeTab === 'overview' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="card-surface p-5 lg:col-span-2 space-y-4">
                <h2 className="text-base font-semibold">Executive Overview</h2>
                <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                  {summary?.concise_summary ||
                    meeting.description ||
                    'Meeting uploaded. Start processing to generate summary and insights.'}
                </p>
                {summary && summary.key_points.length > 0 && (
                  <div className="pt-3 border-t border-slate-200 dark:border-slate-800">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                      Highlights
                    </h3>
                    <ul className="space-y-1.5 text-sm">
                      {summary.key_points.slice(0, 4).map((pt, i) => (
                        <li key={i} className="flex gap-2">
                          <span className="text-indigo-500">•</span>
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              <div className="card-surface p-5 space-y-3">
                <h2 className="text-base font-semibold">Recording Metadata</h2>
                <dl className="space-y-2 text-xs">
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Original File</dt>
                    <dd className="font-mono truncate max-w-[180px]">
                      {meeting.audio_file?.original_filename || '—'}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Format</dt>
                    <dd className="uppercase">{meeting.audio_file?.file_format || '—'}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Sample Rate</dt>
                    <dd>{meeting.audio_file?.sample_rate || 16000} Hz</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Decisions</dt>
                    <dd>{decisions.length}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Topics</dt>
                    <dd>{topics.length}</dd>
                  </div>
                </dl>
              </div>
            </div>
          )}

          {activeTab === 'transcript' && (
            <TranscriptViewer
              meetingId={meeting.id}
              segments={segments}
              speakers={meeting.speakers}
              seekTarget={seekTarget}
              onSegmentsChange={setSegments}
              onSpeakersChange={(updatedSpeakers) =>
                setMeeting((prev) => (prev ? { ...prev, speakers: updatedSpeakers } : prev))
              }
            />
          )}

          {activeTab === 'summary' && (
            <SummaryInsightsView
              summary={summary}
              decisions={decisions}
              topics={topics}
              entities={entities}
              onSeekTimestamp={handleJumpToTimestamp}
            />
          )}

          {activeTab === 'action_items' && (
            <ActionItemsManager
              scopedMeetingId={meeting.id}
              onSeekTimestamp={handleJumpToTimestamp}
            />
          )}

          {activeTab === 'analytics' && analytics && (
            <SpeakerAnalyticsCharts analytics={analytics} />
          )}

          {activeTab === 'ask' && (
            <div className="space-y-4">
              <form onSubmit={handleAskMeeting} className="card-surface p-5 space-y-3">
                <h2 className="text-sm font-semibold">Ask Questions About This Meeting</h2>
                <p className="text-xs text-slate-500">
                  Powered by SentenceTransformers + FAISS semantic retrieval. Answers strictly cite
                  transcript passages and never fabricate missing details.
                </p>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={askQuery}
                    onChange={(e) => setAskQuery(e.target.value)}
                    placeholder="e.g., What did Speaker 2 say about the database?"
                    className="flex-1 px-3.5 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                  <button
                    type="submit"
                    disabled={askLoading}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50"
                  >
                    <Send className="w-4 h-4" />
                    {askLoading ? 'Searching...' : 'Ask'}
                  </button>
                </div>
              </form>

              {askResult && (
                <div className="card-surface p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold">Evidence-Grounded Answer</h3>
                    <StatusBadge value={askResult.evidence_found ? 'completed' : 'neutral'} />
                  </div>
                  <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                    {askResult.answer}
                  </pre>
                  {askResult.hits.length > 0 && (
                    <div className="space-y-2 pt-3 border-t border-slate-200 dark:border-slate-800">
                      <h4 className="text-xs font-semibold uppercase text-slate-500">
                        Retrieved Transcript Evidence
                      </h4>
                      {askResult.hits.map((hit) => (
                        <div
                          key={hit.chunk_id}
                          className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-semibold">
                              {hit.speaker_label || 'Summary'} · Match {(hit.similarity_score * 100).toFixed(0)}%
                            </span>
                            {hit.start_time !== null && hit.start_time !== undefined && (
                              <button
                                onClick={() => handleJumpToTimestamp(hit.start_time!)}
                                className="font-mono text-indigo-500 hover:underline"
                              >
                                Jump to {formatTimestamp(hit.start_time)}
                              </button>
                            )}
                          </div>
                          <p className="text-slate-600 dark:text-slate-300">{hit.text}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
};
