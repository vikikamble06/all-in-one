import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, Loader2, LogOut, RefreshCw, Trash2, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { deleteJob, extractErrorMessage, formatFileSize, getDownloadUrl, listJobs } from '../services/api';
import type { JobResponse } from '../types';

export const MyFilesPage: React.FC = () => {
  const { user, login, register, logout } = useAuth();
  const [jobs, setJobs] = useState<JobResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [authErr, setAuthErr] = useState<string | null>(null);

  const loadJobs = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listJobs();
      setJobs(data.jobs);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
  }, [user]);

  const handleDelete = async (id: string) => {
    try {
      await deleteJob(id);
      setJobs((prev) => prev.filter((j) => j.id !== id));
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthErr(null);
    try {
      if (authMode === 'login') await login(email, password);
      else await register(email, password, fullName);
      setEmail('');
      setPassword('');
      setFullName('');
    } catch (err) {
      setAuthErr(extractErrorMessage(err));
    }
  };

  const statusBadge = (status: JobResponse['status']) => {
    const map: Record<string, string> = {
      completed: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
      processing: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
      queued: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
      failed: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
      cancelled: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
      expired: 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
    };
    return map[status] || map.queued;
  };

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-12 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 dark:text-white">My Files &amp; Job History</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Recent jobs processed in this session{user ? ` or account (${user.email})` : ''}. Files expire automatically for privacy.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={loadJobs} className="btn-secondary text-xs">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {user && (
            <button type="button" onClick={logout} className="btn-secondary text-xs text-red-600">
              <LogOut className="w-3.5 h-3.5" /> Sign Out
            </button>
          )}
        </div>
      </div>

      {!user && (
        <div className="card p-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div>
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                <User className="w-4 h-4 text-brand-600" /> Optional Account Sync
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-md">
                Sign in or create a free account to sync processing job history and preferences across devices. Anonymous processing always works too.
              </p>
            </div>
            <form onSubmit={handleAuth} className="flex flex-wrap items-center gap-2">
              {authMode === 'register' && (
                <input
                  type="text"
                  placeholder="Full name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="input-field w-40 py-2 text-xs"
                />
              )}
              <input
                type="email"
                required
                placeholder="Email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-field w-48 py-2 text-xs"
              />
              <input
                type="password"
                required
                minLength={8}
                placeholder="Password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input-field w-36 py-2 text-xs"
              />
              <button type="submit" className="btn-primary text-xs py-2 px-4">
                {authMode === 'login' ? 'Sign In' : 'Register'}
              </button>
              <button
                type="button"
                onClick={() => setAuthMode((m) => (m === 'login' ? 'register' : 'login'))}
                className="text-xs font-medium text-brand-600 hover:underline px-2"
              >
                {authMode === 'login' ? 'Need an account?' : 'Have an account?'}
              </button>
            </form>
          </div>
          {authErr && <p className="mt-3 text-xs text-red-600">{authErr}</p>}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">{error}</div>
      )}

      <div className="card overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-sm text-slate-500 flex items-center justify-center gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-brand-600" /> Loading recent files...
          </div>
        ) : jobs.length === 0 ? (
          <div className="p-14 text-center space-y-3">
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">No processed files yet.</p>
            <Link to="/tools/compress" className="btn-primary text-xs">Process Your First Document</Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
                <tr>
                  <th className="px-5 py-3">Tool</th>
                  <th className="px-5 py-3">Output File</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Sizes</th>
                  <th className="px-5 py-3">Created</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {jobs.map((j) => (
                  <tr key={j.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-5 py-3.5 font-semibold capitalize">{j.tool.replace('-', ' ')}</td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 dark:text-slate-300">{j.output_filename || '—'}</td>
                    <td className="px-5 py-3.5">
                      <span className={`inline-block rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ${statusBadge(j.status)}`}>
                        {j.status}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">
                      {formatFileSize(j.input_size_bytes)} → {formatFileSize(j.output_size_bytes)}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">
                      {new Date(j.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap space-x-2">
                      {j.status === 'completed' && (
                        <a
                          href={getDownloadUrl(j.id)}
                          download={j.output_filename || undefined}
                          className="inline-flex items-center gap-1 rounded-lg bg-brand-50 dark:bg-brand-900/40 px-2.5 py-1.5 text-xs font-semibold text-brand-700 dark:text-brand-300 hover:bg-brand-100"
                        >
                          <Download className="w-3.5 h-3.5" /> Download
                        </a>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDelete(j.id)}
                        className="inline-flex items-center rounded-lg p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40"
                        aria-label="Delete job"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

