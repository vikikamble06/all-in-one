import axios from 'axios';
import type { JobCreatedResponse, JobResponse, PdfInspectResponse, PublicConfig, UserProfile } from '../types';

const API_BASE = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');

function getOrCreateSessionToken(): string {
  const key = 'pdfmp_session_token';
  let tok = localStorage.getItem(key);
  if (!tok) {
    tok = (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36)).replace(/[^A-Za-z0-9\-_]/g, '');
    localStorage.setItem(key, tok);
  }
  return tok;
}

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('pdfmp_auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  config.headers['X-Session-Token'] = getOrCreateSessionToken();
  return config;
});

export function extractErrorMessage(err: any): string {
  if (err?.response?.data?.error) return String(err.response.data.error);
  if (err?.response?.data?.detail) {
    const d = err.response.data.detail;
    return typeof d === 'string' ? d : JSON.stringify(d);
  }
  if (err?.response?.status === 405 && !API_BASE && typeof window !== 'undefined' && window.location.hostname !== 'localhost') {
    return 'Backend API URL (VITE_API_URL) is not configured in Vercel Environment Variables. Set VITE_API_URL to your Render/Railway backend URL and redeploy.';
  }
  if (err?.code === 'ERR_NETWORK' || err?.message === 'Network Error') {
    const target = API_BASE || 'http://127.0.0.1:8000';
    if (API_BASE) {
      return `Cannot reach the backend API at ${target}. Check that the Render/Railway server is awake, the URL is correct, and CORS_ORIGINS includes ${window.location.origin}.`;
    }
    return `Cannot reach the backend API server. Make sure the FastAPI backend is running on ${target}.`;
  }
  if (err?.message) return String(err.message);
  return 'An unexpected error occurred. Please try again.';
}

export async function submitToolJob(
  endpoint: string,
  formData: FormData,
  onUploadProgress?: (pct: number) => void,
  signal?: AbortSignal
): Promise<JobCreatedResponse> {
  const { data } = await api.post<JobCreatedResponse>(endpoint, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    signal,
    onUploadProgress: (evt) => {
      if (evt.total && onUploadProgress) {
        onUploadProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    },
  });
  return data;
}

export async function getJobStatus(jobId: string): Promise<JobResponse> {
  const { data } = await api.get<JobResponse>(`/api/jobs/${jobId}`);
  return data;
}

export async function listJobs(): Promise<{ jobs: JobResponse[]; total: number }> {
  const { data } = await api.get<{ jobs: JobResponse[]; total: number }>('/api/jobs');
  return data;
}

export async function cancelJob(jobId: string): Promise<JobResponse> {
  const { data } = await api.post<JobResponse>(`/api/jobs/${jobId}/cancel`);
  return data;
}

export async function retryJob(jobId: string): Promise<JobCreatedResponse> {
  const { data } = await api.post<JobCreatedResponse>(`/api/jobs/${jobId}/retry`);
  return data;
}

export async function deleteJob(jobId: string): Promise<void> {
  await api.delete(`/api/jobs/${jobId}`);
}

export function getPreviewUrl(jobId: string): string {
  return `${API_BASE}/api/jobs/${jobId}/preview`;
}

export function getPreviewPageUrl(jobId: string, pageNum: number, dpi = 130): string {
  return `${API_BASE}/api/preview/${jobId}/page/${pageNum}?dpi=${dpi}`;
}

export async function fetchPreviewMetadata(jobId: string): Promise<any> {
  const { data } = await api.get(`/api/preview/${jobId}/metadata`);
  return data;
}

export async function renameJobFile(jobId: string, newName: string): Promise<{ job_id: string; output_filename: string; download_url: string }> {
  const { data } = await api.post(`/api/files/${jobId}/rename`, { new_name: newName });
  return data;
}

export async function deleteJobFile(jobId: string): Promise<void> {
  await api.delete(`/api/files/${jobId}`);
}

export function getDownloadUrl(jobId: string, customFilename?: string): string {
  const base = `${API_BASE}/api/files/${jobId}/download`;
  if (customFilename && customFilename.trim()) {
    return `${base}?filename=${encodeURIComponent(customFilename.trim())}`;
  }
  return base;
}

export async function inspectPdf(file: File, password?: string): Promise<PdfInspectResponse> {
  const fd = new FormData();
  fd.append('file', file);
  if (password) fd.append('password', password);
  const { data } = await api.post<PdfInspectResponse>('/api/pdf/inspect', fd);
  return data;
}

export async function fetchPublicConfig(): Promise<PublicConfig> {
  const { data } = await api.get<PublicConfig>('/api/config/public');
  return data;
}

export async function loginUser(email: string, password: string): Promise<{ access_token: string; user: UserProfile }> {
  const { data } = await api.post('/api/auth/login', { email, password });
  return data;
}

export async function registerUser(email: string, password: string, full_name: string): Promise<{ access_token: string; user: UserProfile }> {
  const { data } = await api.post('/api/auth/register', { email, password, full_name });
  return data;
}

export async function fetchProfile(): Promise<UserProfile> {
  const { data } = await api.get<UserProfile>('/api/auth/me');
  return data;
}

export function formatFileSize(bytes?: number | null): string {
  if (bytes === undefined || bytes === null || Number.isNaN(bytes)) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

