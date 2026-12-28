import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ShieldCheck } from 'lucide-react';
import { CATEGORY_META, getToolById } from '../data/tools';
import { useRecentTools } from '../hooks/useRecentTools';
import {
  cancelJob,
  extractErrorMessage,
  getJobStatus,
  retryJob,
  submitToolJob,
} from '../services/api';
import type { JobResponse } from '../types';
import { JobProgress } from './JobProgress';
import { ToolIcon } from './ToolIcon';

interface ToolLayoutProps {
  toolId: string;
  children: (ctx: {
    submit: (formData: FormData, endpointOverride?: string) => Promise<void>;
    isBusy: boolean;
    reset: () => void;
    job: JobResponse | null;
  }) => React.ReactNode;
}

export const ToolLayout: React.FC<ToolLayoutProps> = ({ toolId, children }) => {
  const tool = getToolById(toolId);
  const { recordToolUse } = useRecentTools();

  const [uploading, setUploading] = useState(false);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [job, setJob] = useState<JobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const pollRef = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (tool) recordToolUse(tool.id);
    return () => {
      if (pollRef.current) window.clearTimeout(pollRef.current);
      abortRef.current?.abort();
    };
  }, [tool, recordToolUse]);

  const pollStatus = useCallback(async (jobId: string) => {
    try {
      const status = await getJobStatus(jobId);
      setJob(status);
      if (status.status === 'queued' || status.status === 'processing') {
        pollRef.current = window.setTimeout(() => pollStatus(jobId), 700);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, []);

  const submit = useCallback(
    async (formData: FormData, endpointOverride?: string) => {
      if (!tool) return;
      if (pollRef.current) window.clearTimeout(pollRef.current);
      setError(null);
      setJob(null);
      setUploading(true);
      setUploadPercent(0);
      abortRef.current = new AbortController();

      try {
        const created = await submitToolJob(
          endpointOverride || tool.endpoint,
          formData,
          (pct) => setUploadPercent(pct),
          abortRef.current.signal
        );
        setUploading(false);
        await pollStatus(created.job_id);
      } catch (err: any) {
        setUploading(false);
        if (err?.code !== 'ERR_CANCELED') {
          setError(extractErrorMessage(err));
        }
      }
    },
    [tool, pollStatus]
  );

  const handleCancel = useCallback(async () => {
    if (uploading) {
      abortRef.current?.abort();
      setUploading(false);
      setError('Upload cancelled by user.');
      return;
    }
    if (job) {
      if (pollRef.current) window.clearTimeout(pollRef.current);
      try {
        const updated = await cancelJob(job.id);
        setJob(updated);
      } catch (err) {
        setError(extractErrorMessage(err));
      }
    }
  }, [uploading, job]);

  const handleRetry = useCallback(async () => {
    if (!job) return;
    setError(null);
    try {
      const created = await retryJob(job.id);
      await pollStatus(created.job_id);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [job, pollStatus]);

  const reset = useCallback(() => {
    if (pollRef.current) window.clearTimeout(pollRef.current);
    abortRef.current?.abort();
    setUploading(false);
    setUploadPercent(0);
    setJob(null);
    setError(null);
  }, []);

  if (!tool) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-20 text-center">
        <h1 className="text-2xl font-bold">Tool not found</h1>
        <Link to="/" className="btn-primary mt-6">Back Home</Link>
      </div>
    );
  }

  const cat = CATEGORY_META[tool.category];
  const isBusy = uploading || job?.status === 'queued' || job?.status === 'processing';

  return (
    <div className="mx-auto max-w-4xl px-4 sm:px-6 py-10 space-y-6">
      <div>
        <Link
          to={cat.route}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 dark:text-slate-400 hover:text-brand-600 mb-4"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to {cat.label}
        </Link>
        <div className="flex flex-col sm:flex-row sm:items-center gap-4">
          <div className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br ${tool.accent} text-white shadow-sm`}>
            <ToolIcon name={tool.icon} className="w-7 h-7" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
                {tool.title}
              </h1>
              {tool.badge && (
                <span className="rounded-full bg-brand-100 dark:bg-brand-900/50 px-2.5 py-0.5 text-[11px] font-bold text-brand-700 dark:text-brand-300">
                  {tool.badge}
                </span>
              )}
            </div>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{tool.description}</p>
          </div>
        </div>
      </div>

      {!uploading && !job && !error && (
        <div className="card p-6 sm:p-8">
          {children({ submit, isBusy, reset, job })}
        </div>
      )}

      <JobProgress
        uploading={uploading}
        uploadPercent={uploadPercent}
        job={job}
        error={error}
        onCancel={handleCancel}
        onRetry={handleRetry}
        onReset={reset}
      />

      <div className="flex items-center justify-center gap-2 text-xs text-slate-500 dark:text-slate-400 pt-2">
        <ShieldCheck className="w-4 h-4 text-emerald-500" />
        <span>Files are validated by signature &amp; MIME type and deleted automatically after expiration.</span>
      </div>
    </div>
  );
};

