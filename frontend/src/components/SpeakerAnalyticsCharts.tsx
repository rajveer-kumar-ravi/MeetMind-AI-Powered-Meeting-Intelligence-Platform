import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { AnalyticsResponse } from '../types';
import { formatDuration } from '../utils/format';

export const SpeakerAnalyticsCharts: React.FC<{ analytics: AnalyticsResponse }> = ({
  analytics,
}) => {
  const speakerChartData = analytics.speakers.map((s) => ({
    name: s.display_name || s.speaker_label,
    speakingTime: Number(s.total_speaking_time.toFixed(1)),
    percentage: Number(s.speaking_percentage.toFixed(1)),
    segments: s.segment_count,
    words: s.word_count,
    color: s.color,
  }));

  const timelineData = analytics.timeline.map((bucket) => ({
    time: bucket.label,
    ...bucket.speakers,
  }));

  const sentimentData = [
    { name: 'Positive', value: analytics.sentiment_distribution.positive || 0, color: '#10b981' },
    { name: 'Neutral', value: analytics.sentiment_distribution.neutral || 0, color: '#64748b' },
    { name: 'Negative', value: analytics.sentiment_distribution.negative || 0, color: '#f43f5e' },
  ].filter((d) => d.value > 0);

  return (
    <div className="space-y-6">
      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card-surface p-4">
          <p className="text-xs text-slate-500 dark:text-slate-400">Meeting Duration</p>
          <p className="text-2xl font-bold mt-1">{formatDuration(analytics.duration_seconds)}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs text-slate-500 dark:text-slate-400">Speakers Detected</p>
          <p className="text-2xl font-bold mt-1">{analytics.speaker_count}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs text-slate-500 dark:text-slate-400">Utterance Segments</p>
          <p className="text-2xl font-bold mt-1">{analytics.total_segments}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs text-slate-500 dark:text-slate-400">Total Words Spoken</p>
          <p className="text-2xl font-bold mt-1">{analytics.total_words.toLocaleString()}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Speaking Time per Speaker */}
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-4">Total Speaking Time (seconds)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={speakerChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="speakingTime" name="Seconds" radius={[6, 6, 0, 0]}>
                  {speakerChartData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Participation Percentage */}
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-4">Meeting Participation Share (%)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={speakerChartData}
                  dataKey="percentage"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={88}
                  paddingAngle={3}
                  label={({ name, percentage }) => `${name}: ${percentage}%`}
                >
                  {speakerChartData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Participation Timeline */}
      {timelineData.length > 0 && (
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-4">Speaker Participation Timeline (seconds per window)</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={timelineData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                {analytics.speakers.map((sp) => {
                  const key = sp.display_name || sp.speaker_label;
                  return <Bar key={sp.speaker_label} dataKey={key} stackId="a" fill={sp.color} />;
                })}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Speaker Breakdown Table + Sentiment */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card-surface p-5 lg:col-span-2 overflow-x-auto">
          <h3 className="text-sm font-semibold mb-3">Speaker Breakdown</h3>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <th className="pb-2">Speaker</th>
                <th className="pb-2">Speaking Time</th>
                <th className="pb-2">Share</th>
                <th className="pb-2">Segments</th>
                <th className="pb-2">Words</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {analytics.speakers.map((sp) => (
                <tr key={sp.speaker_label}>
                  <td className="py-2.5 font-medium flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: sp.color }} />
                    {sp.display_name || sp.speaker_label}
                  </td>
                  <td className="py-2.5">{formatDuration(sp.total_speaking_time)}</td>
                  <td className="py-2.5">{sp.speaking_percentage.toFixed(1)}%</td>
                  <td className="py-2.5">{sp.segment_count}</td>
                  <td className="py-2.5">{sp.word_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-3">Text Sentiment Distribution</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={sentimentData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={68}>
                  {sentimentData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
