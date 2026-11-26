import React, { useEffect, useState } from 'react';
import { Cpu, Moon, Sun } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { authApi, getErrorMessage, systemApi } from '../services/api';
import type { ModelStatus } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const SettingsPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const { theme, setTheme } = useTheme();
  const { showToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [saving, setSaving] = useState(false);
  const [models, setModels] = useState<ModelStatus | null>(null);

  useEffect(() => {
    systemApi
      .models()
      .then(setModels)
      .catch(() => {});
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await authApi.updateMe({ full_name: fullName, preferences: { theme } });
      await refreshUser();
      showToast('Profile settings saved', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to save settings'), 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage your account preferences, theme, and inspect local AI/ML model configuration.
        </p>
      </div>

      {/* Account & Theme */}
      <form onSubmit={handleSaveProfile} className="card-surface p-6 space-y-4">
        <h2 className="text-base font-semibold">Profile & Appearance</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">Full Name</label>
            <input
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-3.5 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <input
              type="email"
              disabled
              value={user?.email || ''}
              className="w-full px-3.5 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-100 dark:bg-slate-900 text-slate-500"
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-2">
          <div>
            <p className="text-sm font-medium">Theme</p>
            <p className="text-xs text-slate-500">Switch between light and dark interface modes</p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setTheme('light')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border ${
                theme === 'light'
                  ? 'border-indigo-500 bg-indigo-500/10 text-indigo-600'
                  : 'border-slate-200 dark:border-slate-700'
              }`}
            >
              <Sun className="w-3.5 h-3.5" />
              Light
            </button>
            <button
              type="button"
              onClick={() => setTheme('dark')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border ${
                theme === 'dark'
                  ? 'border-indigo-500 bg-indigo-500/10 text-indigo-400'
                  : 'border-slate-200 dark:border-slate-700'
              }`}
            >
              <Moon className="w-3.5 h-3.5" />
              Dark
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50"
        >
          {saving ? 'Saving...' : 'Save Changes'}
        </button>
      </form>

      {/* AI/ML Engine Status */}
      {models && (
        <div className="card-surface p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-indigo-500" />
            <h2 className="text-base font-semibold">AI / ML Inference Pipeline Configuration</h2>
          </div>

          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
              <dt className="text-slate-500">Speech-to-Text (faster-whisper)</dt>
              <dd className="font-mono font-semibold mt-1">
                {models.whisper_model} ({models.whisper_device})
              </dd>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
              <dt className="text-slate-500">Speaker Diarization</dt>
              <dd className="font-mono font-semibold mt-1">{models.diarization_mode}</dd>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
              <dt className="text-slate-500">Summarization Model</dt>
              <dd className="font-mono font-semibold mt-1 truncate">{models.summarizer_model}</dd>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
              <dt className="text-slate-500">Sentiment Classifier</dt>
              <dd className="font-mono font-semibold mt-1 truncate">{models.sentiment_model}</dd>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
              <dt className="text-slate-500">Embeddings & FAISS</dt>
              <dd className="font-mono font-semibold mt-1 truncate">{models.embedding_model}</dd>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 flex items-center justify-between">
              <div>
                <dt className="text-slate-500">FFmpeg Audio Extractor</dt>
                <dd className="font-mono font-semibold mt-1">
                  {models.ffmpeg_available ? 'Ready' : 'Missing'}
                </dd>
              </div>
              <StatusBadge value={models.ffmpeg_available ? 'completed' : 'failed'} />
            </div>
          </dl>

          {!models.hf_token_configured && (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Note: <code>HF_TOKEN</code> is not set, so diarization uses local MFCC + Agglomerative
              Clustering. To enable <code>pyannote/speaker-diarization-3.1</code>, accept the model
              terms on Hugging Face and set <code>HF_TOKEN</code> in <code>.env</code>.
            </p>
          )}
        </div>
      )}
    </div>
  );
};
