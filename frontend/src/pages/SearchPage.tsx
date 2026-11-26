import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Sparkles } from 'lucide-react';
import { getErrorMessage, searchApi } from '../services/api';
import { useToast } from '../context/ToastContext';
import type { SearchResponse } from '../types';
import { formatTimestamp } from '../utils/format';
import { StatusBadge } from '../components/StatusBadge';

const SAMPLE_QUESTIONS = [
  'What did we decide about the backend architecture?',
  'Who was responsible for API testing?',
  'What deadlines were mentioned?',
  'What did Speaker 2 say about the database?',
];

export const SearchPage: React.FC = () => {
  const { showToast } = useToast();
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<SearchResponse | null>(null);

  const runSearch = async (q: string) => {
    if (q.trim().length < 2) return;
    setLoading(true);
    try {
      const res = await searchApi.query({ query: q.trim(), top_k: 6 });
      setResult(res);
    } catch (err) {
      showToast(getErrorMessage(err, 'Semantic search failed'), 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Conversational Meeting Search</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Semantic vector search across all transcripts and summaries using SentenceTransformers +
          FAISS. Answers are strictly grounded in recorded evidence.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          runSearch(query);
        }}
        className="card-surface p-5 space-y-4"
      >
        <div className="flex gap-2.5">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a question across your meeting history..."
              className="w-full pl-10 pr-4 py-2.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50"
          >
            {loading ? 'Searching...' : 'Search'}
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_QUESTIONS.map((sq) => (
            <button
              key={sq}
              type="button"
              onClick={() => {
                setQuery(sq);
                runSearch(sq);
              }}
              className="text-xs px-3 py-1.5 rounded-full border border-slate-200 dark:border-slate-700 hover:border-indigo-500 text-slate-600 dark:text-slate-300"
            >
              {sq}
            </button>
          ))}
        </div>
      </form>

      {result && (
        <div className="space-y-4">
          <div className="card-surface p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-indigo-500" />
                Evidence-Based Answer
              </h2>
              <StatusBadge value={result.evidence_found ? 'completed' : 'neutral'} />
            </div>
            <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700 dark:text-slate-200">
              {result.answer}
            </pre>
          </div>

          {result.hits.length > 0 && (
            <div className="card-surface p-5 space-y-3">
              <h3 className="text-sm font-semibold">Matched Passages ({result.hits.length})</h3>
              <div className="space-y-2.5">
                {result.hits.map((hit) => (
                  <div
                    key={hit.chunk_id}
                    className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 space-y-1.5"
                  >
                    <div className="flex items-center justify-between flex-wrap gap-2 text-xs">
                      <div className="flex items-center gap-2">
                        <Link
                          to={`/meetings/${hit.meeting_id}`}
                          className="font-semibold text-indigo-500 hover:underline"
                        >
                          {hit.meeting_title}
                        </Link>
                        {hit.speaker_label && (
                          <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                            {hit.speaker_label}
                          </span>
                        )}
                        <span className="font-mono text-slate-500">
                          {hit.start_time !== null && hit.start_time !== undefined
                            ? `@ ${formatTimestamp(hit.start_time)}`
                            : 'Summary'}
                        </span>
                      </div>
                      <span className="font-mono text-emerald-500">
                        {(hit.similarity_score * 100).toFixed(1)}% similarity
                      </span>
                    </div>
                    <p className="text-sm text-slate-700 dark:text-slate-200">{hit.text}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
