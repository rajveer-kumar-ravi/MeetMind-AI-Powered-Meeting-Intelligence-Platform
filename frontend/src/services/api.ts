import axios from 'axios';
import type {
  ActionItem,
  AnalyticsResponse,
  DashboardStats,
  Decision,
  Entity,
  Meeting,
  MeetingSummary,
  ModelStatus,
  ProcessingJob,
  SearchResponse,
  Speaker,
  TokenResponse,
  Topic,
  TranscriptResponse,
  TranscriptSegment,
  User,
} from '../types';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || '/api';

export const api = axios.create({
  baseURL: API_BASE_URL,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('meetmind_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !error.config?.url?.includes('/auth/')) {
      localStorage.removeItem('meetmind_token');
      window.dispatchEvent(new Event('meetmind:unauthorized'));
    }
    return Promise.reject(error);
  }
);

export function getErrorMessage(err: unknown, fallback = 'An unexpected error occurred.'): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return fallback;
}

export const authApi = {
  register: (data: { email: string; full_name: string; password: string }) =>
    api.post<TokenResponse>('/auth/register', data).then((r) => r.data),
  login: (data: { email: string; password: string }) =>
    api.post<TokenResponse>('/auth/login', data).then((r) => r.data),
  me: () => api.get<User>('/auth/me').then((r) => r.data),
  updateMe: (data: { full_name?: string; preferences?: Record<string, unknown> }) =>
    api.put<User>('/auth/me', data).then((r) => r.data),
};

export const meetingsApi = {
  dashboardStats: () =>
    api.get<DashboardStats>('/meetings/dashboard/stats').then((r) => r.data),
  list: (params?: { status?: string; q?: string }) =>
    api.get<{ items: Meeting[]; total: number }>('/meetings', { params }).then((r) => r.data),
  get: (id: string) => api.get<Meeting>(`/meetings/${id}`).then((r) => r.data),
  upload: (
    formData: FormData,
    onProgress?: (pct: number) => void
  ) =>
    api
      .post<Meeting>('/meetings/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (evt) => {
          if (evt.total && onProgress) {
            onProgress(Math.round((evt.loaded / evt.total) * 100));
          }
        },
      })
      .then((r) => r.data),
  delete: (id: string) => api.delete(`/meetings/${id}`),
  startProcess: (id: string) =>
    api.post<ProcessingJob>(`/meetings/${id}/process`).then((r) => r.data),
  getStatus: (id: string) =>
    api.get<ProcessingJob>(`/meetings/${id}/status`).then((r) => r.data),
  audioUrl: (id: string) => {
    const token = localStorage.getItem('meetmind_token') || '';
    return `${API_BASE_URL}/meetings/${id}/audio?token=${encodeURIComponent(token)}`;
  },
  renameSpeaker: (meetingId: string, speakerId: string, displayName: string | null) =>
    api
      .put<Speaker>(`/meetings/${meetingId}/speakers/${speakerId}`, { display_name: displayName })
      .then((r) => r.data),
};

export const transcriptApi = {
  get: (meetingId: string, params?: { q?: string; speaker?: string }) =>
    api
      .get<TranscriptResponse>(`/meetings/${meetingId}/transcript`, { params })
      .then((r) => r.data),
  updateSegment: (segmentId: string, data: { text?: string; speaker_label?: string }) =>
    api.put<TranscriptSegment>(`/transcript/${segmentId}`, data).then((r) => r.data),
};

export const insightsApi = {
  summary: (meetingId: string) =>
    api.get<MeetingSummary>(`/meetings/${meetingId}/summary`).then((r) => r.data),
  decisions: (meetingId: string) =>
    api.get<Decision[]>(`/meetings/${meetingId}/decisions`).then((r) => r.data),
  topics: (meetingId: string) =>
    api.get<Topic[]>(`/meetings/${meetingId}/topics`).then((r) => r.data),
  entities: (meetingId: string) =>
    api.get<Entity[]>(`/meetings/${meetingId}/entities`).then((r) => r.data),
  analytics: (meetingId: string) =>
    api.get<AnalyticsResponse>(`/meetings/${meetingId}/analytics`).then((r) => r.data),
};

export const actionItemsApi = {
  list: (params?: { meeting_id?: string; status?: string; priority?: string; q?: string }) =>
    api.get<ActionItem[]>('/action-items', { params }).then((r) => r.data),
  create: (data: {
    meeting_id: string;
    title: string;
    description: string;
    assigned_to?: string | null;
    deadline?: string | null;
    priority?: 'low' | 'medium' | 'high';
    status?: 'pending' | 'in_progress' | 'completed';
  }) => api.post<ActionItem>('/action-items', data).then((r) => r.data),
  update: (
    taskId: string,
    data: Partial<Pick<ActionItem, 'title' | 'description' | 'assigned_to' | 'deadline' | 'priority' | 'status'>>
  ) => api.put<ActionItem>(`/action-items/${taskId}`, data).then((r) => r.data),
  delete: (taskId: string) => api.delete(`/action-items/${taskId}`),
};

export const searchApi = {
  query: (data: { query: string; meeting_id?: string; top_k?: number }) =>
    api.post<SearchResponse>('/search', data).then((r) => r.data),
};

export const systemApi = {
  health: () => api.get<{ status: string; database: string; processing_mode: string }>('/health').then((r) => r.data),
  models: () => api.get<ModelStatus>('/system/models').then((r) => r.data),
};
