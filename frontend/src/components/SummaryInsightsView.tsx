import React from 'react';
import { CheckCircle2, Info, Layers, Lightbulb, Tag, Users } from 'lucide-react';
import type { Decision, Entity, MeetingSummary, Topic } from '../types';
import { formatTimestamp } from '../utils/format';
import { StatusBadge } from './StatusBadge';

interface SummaryInsightsViewProps {
  summary: MeetingSummary | null;
  decisions: Decision[];
  topics: Topic[];
  entities: Entity[];
  onSeekTimestamp?: (seconds: number) => void;
}

export const SummaryInsightsView: React.FC<SummaryInsightsViewProps> = ({
  summary,
  decisions,
  topics,
  entities,
  onSeekTimestamp,
}) => {
  if (!summary) {
    return (
      <div className="card-surface p-8 text-center text-sm text-slate-500">
        Summary and NLP insights will appear here once processing completes.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Executive & Detailed Summaries */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card-surface p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold flex items-center gap-2">
              <Lightbulb className="w-4 h-4 text-amber-500" />
              Concise Summary
            </h3>
            <span className="text-xs font-mono text-slate-400">{summary.model_used}</span>
          </div>
          <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-200">
            {summary.concise_summary}
          </p>

          <div className="pt-3 border-t border-slate-200 dark:border-slate-800">
            <h4 className="text-sm font-semibold mb-2">Detailed Summary</h4>
            <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              {summary.detailed_summary}
            </p>
          </div>
        </div>

        {/* Sentiment & Keywords */}
        <div className="card-surface p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Linguistic Sentiment</h3>
            <StatusBadge value={summary.overall_sentiment} />
          </div>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-emerald-500">Positive segments</span>
              <span>{summary.sentiment_breakdown.positive_pct ?? 0}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Neutral segments</span>
              <span>{summary.sentiment_breakdown.neutral_pct ?? 0}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-rose-500">Negative segments</span>
              <span>{summary.sentiment_breakdown.negative_pct ?? 0}%</span>
            </div>
          </div>
          <div className="p-2.5 rounded-lg bg-slate-100 dark:bg-slate-800/70 text-[11px] text-slate-500 dark:text-slate-400 flex gap-2">
            <Info className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span>
              {summary.sentiment_breakdown.methodology_note ||
                'Sentiment reflects text tone polarity, not speakers’ internal emotional states.'}
            </span>
          </div>

          <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
            <h4 className="text-sm font-semibold mb-2 flex items-center gap-1.5">
              <Tag className="w-3.5 h-3.5 text-indigo-500" />
              Top Keywords
            </h4>
            <div className="flex flex-wrap gap-1.5">
              {summary.keywords.map((kw, i) => (
                <span
                  key={i}
                  className="px-2.5 py-1 rounded-md text-xs bg-indigo-500/10 text-indigo-600 dark:text-indigo-300 border border-indigo-500/20"
                >
                  {kw.keyword}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Key Discussion Points & Decisions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-3">Key Discussion Points</h3>
          {summary.key_points.length === 0 ? (
            <p className="text-sm text-slate-500">No key discussion points extracted.</p>
          ) : (
            <ul className="space-y-2.5">
              {summary.key_points.map((pt, idx) => (
                <li key={idx} className="text-sm flex gap-2.5 text-slate-700 dark:text-slate-200">
                  <span className="w-5 h-5 rounded-full bg-indigo-600/15 text-indigo-500 text-xs flex items-center justify-center shrink-0 mt-0.5 font-semibold">
                    {idx + 1}
                  </span>
                  <span>{pt}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
            Important Decisions ({decisions.length})
          </h3>
          {decisions.length === 0 ? (
            <p className="text-sm text-slate-500">No explicit decisions detected in transcript.</p>
          ) : (
            <ul className="space-y-3">
              {decisions.map((dec) => (
                <li
                  key={dec.id}
                  className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-800"
                >
                  <p className="text-sm font-medium">{dec.decision_text}</p>
                  <div className="mt-1.5 flex items-center gap-3 text-xs text-slate-500">
                    {dec.speaker_label && <span>{dec.speaker_label}</span>}
                    {dec.timestamp_seconds !== null && dec.timestamp_seconds !== undefined && (
                      <button
                        onClick={() => onSeekTimestamp?.(dec.timestamp_seconds!)}
                        className="font-mono text-indigo-500 hover:underline"
                      >
                        @ {formatTimestamp(dec.timestamp_seconds)}
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Topics & NER Entities */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <Layers className="w-4 h-4 text-indigo-500" />
            Discussion Topics (BERTopic)
          </h3>
          {topics.length === 0 ? (
            <p className="text-sm text-slate-500">Insufficient segment volume for topic modeling.</p>
          ) : (
            <div className="space-y-3">
              {topics.map((topic) => (
                <div
                  key={topic.id}
                  className="p-3 rounded-lg border border-slate-200 dark:border-slate-800"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">{topic.name}</span>
                    <span className="text-xs text-slate-500">{topic.segment_count} segments</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {topic.keywords.map((k, idx) => (
                      <span
                        key={idx}
                        className="text-[11px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300"
                      >
                        {k}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <Users className="w-4 h-4 text-cyan-500" />
            Extracted Entities (NER)
          </h3>
          {entities.length === 0 ? (
            <p className="text-sm text-slate-500">No named entities extracted.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {entities.map((ent) => (
                <span
                  key={ent.id}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50"
                >
                  <span className="font-medium">{ent.text}</span>
                  <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-cyan-500/15 text-cyan-600 dark:text-cyan-400">
                    {ent.label}
                  </span>
                  <span className="text-slate-400">×{ent.mention_count}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
