export type ToolCategory =
  | 'organize'
  | 'optimize'
  | 'convert-to-pdf'
  | 'convert-from-pdf'
  | 'edit'
  | 'security'
  | 'intelligence'
  | 'image';

export interface ToolDefinition {
  id: string;
  title: string;
  description: string;
  category: ToolCategory;
  route: string;
  endpoint: string;
  icon: string;
  accent: string;
  accept: string;
  multiple?: boolean;
  popular?: boolean;
  badge?: string;
}

export interface JobResponse {
  id: string;
  tool: string;
  status: 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled' | 'expired';
  progress: number;
  message: string;
  input_size_bytes: number;
  output_filename?: string | null;
  output_mime_type?: string | null;
  output_size_bytes?: number | null;
  result_metadata: Record<string, any>;
  warnings: string[];
  error_message?: string | null;
  processing_time_ms?: number | null;
  download_url?: string | null;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  expires_at?: string | null;
}

export interface JobCreatedResponse {
  job_id: string;
  status: string;
  tool: string;
  message: string;
  status_url: string;
  download_url: string;
}

export interface PdfInspectResponse {
  filename: string;
  size_bytes: number;
  is_encrypted: boolean;
  locked: boolean;
  page_count: number;
  pages: Array<{ page: number; width: number; height: number; rotation: number }>;
  form_fields: Array<{ name: string; type: string; page: number; value: any; choices: string[] }>;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface PublicConfig {
  max_upload_size_mb: number;
  max_files_per_job: number;
  file_retention_minutes: number;
  ai_configured: boolean;
  capabilities: Record<string, boolean>;
}

