import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Check, Edit2, Play, Search, UserCheck, Volume2, X } from 'lucide-react';
import { meetingsApi, transcriptApi, getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import type { Speaker, TranscriptSegment } from '../types';
import { formatTimestamp } from '../utils/format';
import { StatusBadge } from './StatusBadge';

interface TranscriptViewerProps {
  meetingId: string;
  segments: TranscriptSegment[];
  speakers: Speaker[];
  seekTarget?: number | null;
  onSegmentsChange: (segments: TranscriptSegment[]) => void;
  onSpeakersChange: (speakers: Speaker[]) => void;
}

export const TranscriptViewer: React.FC<TranscriptViewerProps> = ({
  meetingId,
  segments,
  speakers,
  seekTarget,
  onSegmentsChange,
  onSpeakersChange,
}) => {
  const { showToast } = useToast();
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [searchTerm, setSearchTerm] = useState('');
  const [speakerFilter, setSpeakerFilter] = useState<string>('ALL');
  const [editingSegId, setEditingSegId] = useState<string | null>(null);
  const [editText, setEditText] = useState('');
  const [savingSeg, setSavingSeg] = useState(false);

  // Speaker rename state
  const [renamingSpeakerId, setRenamingSpeakerId] = useState<string | null>(null);
  const [speakerAlias, setSpeakerAlias] = useState('');

  const speakerMap = useMemo(() => {
    const map: Record<string, Speaker> = {};
    speakers.forEach((s) => {
      map[s.speaker_label] = s;
    });
    return map;
  }, [speakers]);

  useEffect(() => {
    if (seekTarget !== null && seekTarget !== undefined && audioRef.current) {
      audioRef.current.currentTime = seekTarget;
      audioRef.current.play().catch(() => {});
    }
  }, [seekTarget]);

  const handleSeek = (seconds: number) => {
    if (audioRef.current) {
      audioRef.current.currentTime = seconds;
      audioRef.current.play().catch(() => {});
    }
  };

  const filteredSegments = useMemo(() => {
    return segments.filter((seg) => {
      if (speakerFilter !== 'ALL' && seg.speaker_label !== speakerFilter) return false;
      if (searchTerm.trim()) {
        const q = searchTerm.toLowerCase();
        const displayName =
          speakerMap[seg.speaker_label]?.display_name || seg.speaker_label;
        return (
          seg.text.toLowerCase().includes(q) ||
          displayName.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [segments, speakerFilter, searchTerm, speakerMap]);

  const saveSegmentEdit = async (seg: TranscriptSegment) => {
    if (!editText.trim()) return;
    setSavingSeg(true);
    try {
      const updated = await transcriptApi.updateSegment(seg.id, { text: editText.trim() });
      onSegmentsChange(segments.map((s) => (s.id === seg.id ? updated : s)));
      setEditingSegId(null);
      showToast('Transcript segment updated', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to save transcript edit'), 'error');
    } finally {
      setSavingSeg(false);
    }
  };

  const saveSpeakerName = async (speaker: Speaker) => {
    try {
      const updated = await meetingsApi.renameSpeaker(
        meetingId,
        speaker.id,
        speakerAlias.trim() || null
      );
      onSpeakersChange(speakers.map((s) => (s.id === speaker.id ? updated : s)));
      setRenamingSpeakerId(null);
      showToast(`Updated label for ${speaker.speaker_label}`, 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to rename speaker'), 'error');
    }
  };

  return (
    <div className="space-y-4">
      {/* Audio Player */}
      <div className="card-surface p-4 flex flex-col sm:flex-row sm:items-center gap-4">
        <div className="flex items-center gap-2.5 text-sm font-medium shrink-0">
          <Volume2 className="w-5 h-5 text-indigo-500" />
          <span>Meeting Audio</span>
        </div>
        <audio
          ref={audioRef}
          controls
          src={meetingsApi.audioUrl(meetingId)}
          onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
          className="w-full h-10"
        />
      </div>

      {/* Speaker Label Assignment Bar */}
      {speakers.length > 0 && (
        <div className="card-surface p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <UserCheck className="w-4 h-4 text-indigo-500" />
              <h3 className="text-sm font-semibold">Detected Speakers (Click to assign name)</h3>
            </div>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Labels are acoustic clusters — assign real names manually
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            {speakers.map((sp) => (
              <div key={sp.id} className="flex items-center">
                {renamingSpeakerId === sp.id ? (
                  <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 px-2 py-1 rounded-lg border border-indigo-500">
                    <input
                      type="text"
                      value={speakerAlias}
                      onChange={(e) => setSpeakerAlias(e.target.value)}
                      placeholder={sp.speaker_label}
                      className="text-xs bg-transparent focus:outline-none w-28"
                      autoFocus
                    />
                    <button
                      onClick={() => saveSpeakerName(sp)}
                      className="text-emerald-500 hover:text-emerald-400 p-0.5"
                      title="Save name"
                    >
                      <Check className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => setRenamingSpeakerId(null)}
                      className="text-slate-400 hover:text-slate-200 p-0.5"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ) : (
                  <button
                    onClick={() => {
                      setRenamingSpeakerId(sp.id);
                      setSpeakerAlias(sp.display_name || '');
                    }}
                    className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 hover:border-indigo-500 transition-colors"
                  >
                    <span
                      className="w-2.5 h-2.5 rounded-full"
                      style={{ backgroundColor: sp.color }}
                    />
                    <span>
                      {sp.display_name ? `${sp.display_name} (${sp.speaker_label})` : sp.speaker_label}
                    </span>
                    <span className="text-slate-400">{sp.speaking_percentage.toFixed(0)}%</span>
                    <Edit2 className="w-3 h-3 text-slate-400" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Search & Filter */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search transcript text..."
            className="w-full pl-9 pr-4 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <select
          value={speakerFilter}
          onChange={(e) => setSpeakerFilter(e.target.value)}
          aria-label="Filter by speaker"
          className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <option value="ALL">All Speakers</option>
          {speakers.map((sp) => (
            <option key={sp.id} value={sp.speaker_label}>
              {sp.display_name || sp.speaker_label}
            </option>
          ))}
        </select>
      </div>

      {/* Transcript Segments */}
      {filteredSegments.length === 0 ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500 dark:text-slate-400">
          No transcript segments match your filter.
        </div>
      ) : (
        <div className="space-y-2.5">
          {filteredSegments.map((seg) => {
            const sp = speakerMap[seg.speaker_label];
            const color = sp?.color || '#6366f1';
            const displayName = sp?.display_name || seg.speaker_display_name || seg.speaker_label;
            const isActive = currentTime >= seg.start_time && currentTime <= seg.end_time;
            const isEditing = editingSegId === seg.id;

            return (
              <div
                key={seg.id}
                className={`card-surface p-4 transition-all ${
                  isActive
                    ? 'ring-2 ring-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/25'
                    : 'hover:border-slate-300 dark:hover:border-slate-700'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center flex-wrap gap-2">
                    <span
                      className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold text-white"
                      style={{ backgroundColor: color }}
                    >
                      {displayName}
                    </span>
                    <button
                      onClick={() => handleSeek(seg.start_time)}
                      className="inline-flex items-center gap-1 font-mono text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-indigo-500"
                      title="Jump audio to timestamp"
                    >
                      <Play className="w-3 h-3" />
                      {formatTimestamp(seg.start_time)} – {formatTimestamp(seg.end_time)}
                    </button>
                    {seg.sentiment_label && <StatusBadge value={seg.sentiment_label} />}
                    {seg.is_edited && (
                      <span className="text-[11px] px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-500 border border-amber-500/20">
                        Edited
                      </span>
                    )}
                  </div>

                  {!isEditing && (
                    <button
                      onClick={() => {
                        setEditingSegId(seg.id);
                        setEditText(seg.text);
                      }}
                      className="text-slate-400 hover:text-indigo-500 p-1 rounded"
                      title="Edit transcript text"
                      aria-label={`Edit segment ${seg.segment_index}`}
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>

                {isEditing ? (
                  <div className="mt-3 space-y-2">
                    <textarea
                      value={editText}
                      onChange={(e) => setEditText(e.target.value)}
                      rows={3}
                      className="w-full p-2.5 text-sm rounded-lg border border-indigo-500 bg-white dark:bg-slate-950 focus:outline-none"
                    />
                    <div className="flex items-center gap-2 justify-end">
                      <button
                        onClick={() => setEditingSegId(null)}
                        className="px-3 py-1.5 text-xs rounded-lg border border-slate-300 dark:border-slate-700"
                      >
                        Cancel
                      </button>
                      <button
                        onClick={() => saveSegmentEdit(seg)}
                        disabled={savingSeg}
                        className="px-3 py-1.5 text-xs rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-medium disabled:opacity-50"
                      >
                        {savingSeg ? 'Saving...' : 'Save correction'}
                      </button>
                    </div>
                  </div>
                ) : (
                  <p
                    onClick={() => handleSeek(seg.start_time)}
                    className="mt-2.5 text-sm leading-relaxed text-slate-700 dark:text-slate-200 cursor-pointer"
                  >
                    {seg.text}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
