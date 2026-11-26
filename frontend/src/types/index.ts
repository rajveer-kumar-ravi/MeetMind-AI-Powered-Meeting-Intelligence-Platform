export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  role: string;
  preferences?: Record<string, unknown>;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface AudioFile {
  id: string;
  original_filename: string;
  file_format: string;
  mime_type: string;
  file_size_bytes: number;
  sample_rate: number;
  channels: number;
  duration_seconds: number;
  created_at: string;
}

export interface Speaker {
  id: string;
  meeting_id: string;
  speaker_label: string;
  display_name?: string | null;
  color: string;
  total_speaking_time: number;
  speaking_percentage: number;
  segment_count: number;
  word_count: number;
}

export interface ProcessingJob {
  id: string;
  meeting_id: string;
  celery_task_id?: string | null;
  status: 'queued' | 'running' | 'completed' | 'failed';
  current_stage: string;
  progress_percent: number;
  stage_details: Record<string, { status: string; note?: string; error?: string }>;
  retry_count: number;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Meeting {
  id: string;
  user_id: string;
  title: string;
  description?: string | null;
  meeting_date?: string | null;
  status: 'uploaded' | 'queued' | 'processing' | 'completed' | 'failed';
  language?: string | null;
  duration_seconds: number;
  speaker_count: number;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  audio_file?: AudioFile | null;
  speakers: Speaker[];
  latest_job?: ProcessingJob | null;
}

export interface DashboardStats {
  total_meetings: number;
  completed_meetings: number;
  processing_meetings: number;
  failed_meetings: number;
  total_recorded_hours: number;
  total_action_items: number;
  pending_action_items: number;
  completed_action_items: number;
  recent_meetings: Meeting[];
  speaker_participation: Array<{
    speaker: string;
    total_speaking_time: number;
    segments: number;
    color: string;
  }>;
}

export interface TranscriptSegment {
  id: string;
  meeting_id: string;
  speaker_id?: string | null;
  speaker_label: string;
  speaker_display_name?: string | null;
  segment_index: number;
  start_time: number;
  end_time: number;
  text: string;
  original_text: string;
  is_edited: boolean;
  confidence?: number | null;
  sentiment_label?: 'positive' | 'negative' | 'neutral' | null;
  sentiment_score?: number | null;
  created_at: string;
}

export interface TranscriptResponse {
  meeting_id: string;
  language?: string | null;
  duration_seconds: number;
  segments: TranscriptSegment[];
}

export interface MeetingSummary {
  id: string;
  meeting_id: string;
  concise_summary: string;
  detailed_summary: string;
  key_points: string[];
  keywords: Array<{ keyword: string; score: number }>;
  overall_sentiment: string;
  sentiment_breakdown: {
    positive?: number;
    neutral?: number;
    negative?: number;
    positive_pct?: number;
    neutral_pct?: number;
    negative_pct?: number;
    methodology_note?: string;
  };
  model_used: string;
  created_at: string;
}

export interface Decision {
  id: string;
  meeting_id: string;
  decision_text: string;
  context?: string | null;
  timestamp_seconds?: number | null;
  speaker_label?: string | null;
  confidence?: number | null;
  created_at: string;
}

export interface Topic {
  id: string;
  meeting_id: string;
  topic_index: number;
  name: string;
  keywords: string[];
  relevance_score: number;
  segment_count: number;
  start_time?: number | null;
  end_time?: number | null;
}

export interface Entity {
  id: string;
  meeting_id: string;
  text: string;
  label: string;
  mention_count: number;
  first_timestamp?: number | null;
}

export interface SpeakerAnalyticsItem {
  speaker_label: string;
  display_name?: string | null;
  color: string;
  total_speaking_time: number;
  speaking_percentage: number;
  segment_count: number;
  word_count: number;
  avg_segment_duration: number;
}

export interface TimelinePoint {
  bucket_start: number;
  bucket_end: number;
  label: string;
  speakers: Record<string, number>;
}

export interface AnalyticsResponse {
  meeting_id: string;
  duration_seconds: number;
  total_segments: number;
  total_words: number;
  speaker_count: number;
  speakers: SpeakerAnalyticsItem[];
  timeline: TimelinePoint[];
  sentiment_distribution: Record<string, number>;
  entities: Entity[];
}

export interface ActionItem {
  id: string;
  meeting_id: string;
  meeting_title?: string | null;
  user_id: string;
  title: string;
  description: string;
  assigned_to?: string | null;
  deadline?: string | null;
  priority: 'low' | 'medium' | 'high';
  status: 'pending' | 'in_progress' | 'completed';
  related_discussion?: string | null;
  timestamp_seconds?: number | null;
  source_segment_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SearchHit {
  chunk_id: string;
  meeting_id: string;
  meeting_title: string;
  source_type: 'transcript_segment' | 'summary';
  speaker_label?: string | null;
  start_time?: number | null;
  end_time?: number | null;
  text: string;
  similarity_score: number;
}

export interface SearchResponse {
  query: string;
  answer: string;
  evidence_found: boolean;
  answer_mode: string;
  hits: SearchHit[];
}

export interface ModelStatus {
  whisper_model: string;
  whisper_device: string;
  diarization_model: string;
  hf_token_configured: boolean;
  diarization_mode: string;
  summarizer_model: string;
  sentiment_model: string;
  spacy_model: string;
  embedding_model: string;
  ffmpeg_available: boolean;
  processing_mode: string;
  llm_synthesis_enabled: boolean;
}
