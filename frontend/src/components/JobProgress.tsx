import React from 'react';
import { Loader2, RotateCcw, XCircle } from 'lucide-react';
import type { JobResponse } from '../types';
import { ResultWorkspace } from './ResultWorkspace';

interface JobProgressProps {
  uploading: boolean;
  uploadPercent: number;
  job: JobResponse | null;
  error: string | null;
  onCancel?: () => void;
  onRetry?: () => void;
  onReset: () => void;
}

export const JobProgress: React.FC<JobProgressProps> = ({
  uploading,
  uploadPercent,
  job,
  error,
  onCancel,
  onRetry,
  onReset,
}) => {
  if (!uploading && !job && !error) return null;

  const isRunning = uploading || job?.status === 'queued' || job?.status === 'processing';
  const isCompleted = job?.status === 'completed';
  const isFailed = !!error || job?.status === 'failed' || job?.status === 'cancelled' || job?.status === 'expired';
  const pct = uploading ? uploadPercent : job?.progress ?? 0;

  if (isCompleted && job) {
    return <ResultWorkspace job={job} onReset={onReset} />;
  }

  return (
    <div className="card p-6 space-y-4">
      {isRunning && (
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Loader2 className="w-5 h-5 animate-spin text-brand-600" />
              <span className="text-sm font-semibold text-slate-900 dark:text-white">
                {uploading ? 'Uploading files...' : job?.message || 'Processing...'}
              </span>
            </div>
            <span className="text-xs font-bold text-brand-600 dark:text-brand-400">{pct}%</span>
          </div>
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-600 to-accent-600 transition-all duration-300"
              style={{ width: `${Math.max(4, pct)}%` }}
            />
          </div>
          {onCancel && (
            <button type="button" onClick={onCancel} className="btn-secondary text-xs py-1.5 px-3">
              Cancel
            </button>
          )}
        </div>
      )}

      {isFailed && (
        <div className="space-y-3">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-100 dark:bg-red-900/40 text-red-600 dark:text-red-400">
              <XCircle className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Processing Failed</h3>
              <p className="text-xs text-red-600 dark:text-red-400 mt-0.5">
                {error || job?.error_message || job?.message || 'Unable to process file.'}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {onRetry && job?.status === 'failed' && (
              <button type="button" onClick={onRetry} className="btn-primary text-xs px-4 py-2">
                <RotateCcw className="w-3.5 h-3.5" /> Retry
              </button>
            )}
            <button type="button" onClick={onReset} className="btn-secondary text-xs px-4 py-2">
              Try Again
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
