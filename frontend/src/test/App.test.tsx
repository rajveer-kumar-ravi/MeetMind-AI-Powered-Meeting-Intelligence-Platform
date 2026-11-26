import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider } from '../context/ThemeContext';
import { ToastProvider } from '../context/ToastContext';
import { DashboardPage } from '../pages/DashboardPage';
import { UploadPage } from '../pages/UploadPage';
import { TranscriptViewer } from '../components/TranscriptViewer';
import { ActionItemsPage } from '../pages/ActionItemsPage';
import * as apiModule from '../services/api';

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof apiModule>();
  return {
    ...actual,
    meetingsApi: {
      ...actual.meetingsApi,
      dashboardStats: vi.fn(),
      upload: vi.fn(),
      startProcess: vi.fn(),
      list: vi.fn(),
      audioUrl: vi.fn(() => '/api/meetings/m1/audio'),
      renameSpeaker: vi.fn(),
    },
    actionItemsApi: {
      ...actual.actionItemsApi,
      list: vi.fn(),
      create: vi.fn(),
      update: vi.fn(),
      delete: vi.fn(),
    },
    transcriptApi: {
      ...actual.transcriptApi,
      updateSegment: vi.fn(),
    },
  };
});

const Wrapper: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <ThemeProvider>
    <ToastProvider>
      <MemoryRouter>{children}</MemoryRouter>
    </ToastProvider>
  </ThemeProvider>
);

describe('MeetMind Frontend Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders Dashboard KPIs and recent meetings from API', async () => {
    vi.mocked(apiModule.meetingsApi.dashboardStats).mockResolvedValue({
      total_meetings: 4,
      completed_meetings: 3,
      processing_meetings: 1,
      failed_meetings: 0,
      total_recorded_hours: 2.5,
      total_action_items: 8,
      pending_action_items: 5,
      completed_action_items: 3,
      recent_meetings: [
        {
          id: 'm1',
          user_id: 'u1',
          title: 'Q4 Backend Architecture Sync',
          status: 'completed',
          duration_seconds: 1800,
          speaker_count: 3,
          created_at: '2026-11-26T10:00:00Z',
          updated_at: '2026-11-26T10:30:00Z',
          speakers: [],
        },
      ],
      speaker_participation: [],
    });

    render(
      <Wrapper>
        <DashboardPage />
      </Wrapper>
    );

    await waitFor(() => {
      expect(screen.getByText('Meeting Intelligence Dashboard')).toBeInTheDocument();
      expect(screen.getByText('Q4 Backend Architecture Sync')).toBeInTheDocument();
      expect(screen.getByText('2.50h')).toBeInTheDocument();
    });
  });

  it('renders API error state gracefully on Dashboard failure', async () => {
    vi.mocked(apiModule.meetingsApi.dashboardStats).mockRejectedValue(
      new Error('Backend unreachable')
    );

    render(
      <Wrapper>
        <DashboardPage />
      </Wrapper>
    );

    await waitFor(() => {
      expect(screen.getByText('Backend unreachable')).toBeInTheDocument();
    });
  });

  it('validates unsupported file extension and uploads valid WAV in UploadPage', async () => {
    vi.mocked(apiModule.meetingsApi.upload).mockResolvedValue({
      id: 'm-new',
      user_id: 'u1',
      title: 'Test Recording',
      status: 'uploaded',
      duration_seconds: 0,
      speaker_count: 0,
      created_at: '2026-11-26T10:00:00Z',
      updated_at: '2026-11-26T10:00:00Z',
      speakers: [],
    });
    vi.mocked(apiModule.meetingsApi.startProcess).mockResolvedValue({
      id: 'job-1',
      meeting_id: 'm-new',
      status: 'queued',
      current_stage: 'queued',
      progress_percent: 0,
      stage_details: {},
      retry_count: 0,
      created_at: '2026-11-26T10:00:00Z',
      updated_at: '2026-11-26T10:00:00Z',
    });

    render(
      <Wrapper>
        <UploadPage />
      </Wrapper>
    );

    const input = screen.getByTestId('meeting-file-input') as HTMLInputElement;
    const badFile = new File(['hello'], 'notes.txt', { type: 'text/plain' });
    fireEvent.change(input, { target: { files: [badFile] } });

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Unsupported file/i);
    });

    const goodFile = new File(['RIFF'], 'standup.wav', { type: 'audio/wav' });
    fireEvent.change(input, { target: { files: [goodFile] } });
    fireEvent.click(screen.getByRole('button', { name: /Upload & Continue/i }));

    await waitFor(() => {
      expect(apiModule.meetingsApi.upload).toHaveBeenCalledTimes(1);
      expect(apiModule.meetingsApi.startProcess).toHaveBeenCalledWith('m-new');
    });
  });

  it('filters transcript segments and seeks audio when clicking timestamp', async () => {
    const playSpy = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(HTMLMediaElement.prototype, 'play', {
      configurable: true,
      value: playSpy,
    });

    render(
      <Wrapper>
        <TranscriptViewer
          meetingId="m1"
          speakers={[
            {
              id: 's1',
              meeting_id: 'm1',
              speaker_label: 'Speaker 1',
              color: '#6366f1',
              total_speaking_time: 10,
              speaking_percentage: 50,
              segment_count: 1,
              word_count: 6,
            },
            {
              id: 's2',
              meeting_id: 'm1',
              speaker_label: 'Speaker 2',
              color: '#10b981',
              total_speaking_time: 10,
              speaking_percentage: 50,
              segment_count: 1,
              word_count: 6,
            },
          ]}
          segments={[
            {
              id: 'seg1',
              meeting_id: 'm1',
              speaker_label: 'Speaker 1',
              segment_index: 0,
              start_time: 2.0,
              end_time: 8.0,
              text: 'Let us use PostgreSQL for persistence.',
              original_text: 'Let us use PostgreSQL for persistence.',
              is_edited: false,
              created_at: '2026-11-26T10:00:00Z',
            },
            {
              id: 'seg2',
              meeting_id: 'm1',
              speaker_label: 'Speaker 2',
              segment_index: 1,
              start_time: 12.0,
              end_time: 18.0,
              text: 'Agreed, Redis will handle background queues.',
              original_text: 'Agreed, Redis will handle background queues.',
              is_edited: false,
              created_at: '2026-11-26T10:00:00Z',
            },
          ]}
          onSegmentsChange={() => {}}
          onSpeakersChange={() => {}}
        />
      </Wrapper>
    );

    const searchInput = screen.getByPlaceholderText(/Search transcript text/i);
    fireEvent.change(searchInput, { target: { value: 'Redis' } });

    expect(screen.queryByText(/PostgreSQL/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Redis will handle background queues/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Redis will handle background queues/i));
    expect(playSpy).toHaveBeenCalled();
  });

  it('lists and updates action item status in ActionItemsPage', async () => {
    vi.mocked(apiModule.meetingsApi.list).mockResolvedValue({ items: [], total: 0 });
    vi.mocked(apiModule.actionItemsApi.list).mockResolvedValue([
      {
        id: 't1',
        meeting_id: 'm1',
        meeting_title: 'Architecture Sync',
        user_id: 'u1',
        title: 'Write API tests',
        description: 'Cover auth and upload endpoints',
        assigned_to: 'Sarah',
        deadline: 'Friday',
        priority: 'high',
        status: 'pending',
        created_at: '2026-11-26T10:00:00Z',
        updated_at: '2026-11-26T10:00:00Z',
      },
    ]);
    vi.mocked(apiModule.actionItemsApi.update).mockResolvedValue({
      id: 't1',
      meeting_id: 'm1',
      meeting_title: 'Architecture Sync',
      user_id: 'u1',
      title: 'Write API tests',
      description: 'Cover auth and upload endpoints',
      assigned_to: 'Sarah',
      deadline: 'Friday',
      priority: 'high',
      status: 'completed',
      created_at: '2026-11-26T10:00:00Z',
      updated_at: '2026-11-26T10:00:00Z',
    });

    render(
      <Wrapper>
        <ActionItemsPage />
      </Wrapper>
    );

    await waitFor(() => {
      expect(screen.getByText('Write API tests')).toBeInTheDocument();
    });

    const select = screen.getByLabelText('Change status for Write API tests');
    fireEvent.change(select, { target: { value: 'completed' } });

    await waitFor(() => {
      expect(apiModule.actionItemsApi.update).toHaveBeenCalledWith('t1', { status: 'completed' });
    });
  });
});
