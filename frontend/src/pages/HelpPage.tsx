import React, { useEffect, useState } from 'react';
import { CheckCircle2, Info, XCircle } from 'lucide-react';
import { fetchPublicConfig } from '../services/api';
import type { PublicConfig } from '../types';

export const HelpPage: React.FC = () => {
  const [config, setConfig] = useState<PublicConfig | null>(null);

  useEffect(() => {
    fetchPublicConfig().then(setConfig).catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-5xl px-4 sm:px-6 py-12 space-y-10">
      <div>
        <h1 className="text-3xl font-extrabold text-slate-900 dark:text-white">Help &amp; Support</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
          Usage guidance, known document conversion limitations, and live backend capability status.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="card p-6 space-y-3">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">Supported Limits &amp; Retention</h2>
          <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-400">
            <li>• Maximum upload size: <strong>{config?.max_upload_size_mb ?? 100} MB</strong> per file</li>
            <li>• Maximum files per batch job: <strong>{config?.max_files_per_job ?? 30}</strong></li>
            <li>• Automatic file deletion after: <strong>{config?.file_retention_minutes ?? 60} minutes</strong></li>
            <li>• AI provider configured: <strong>{config?.ai_configured ? 'Yes (external LLM)' : 'No (local extractive summary mode)'}</strong></li>
          </ul>
        </div>

        <div className="card p-6 space-y-3">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Info className="w-5 h-5 text-brand-600" /> Known Honest Limitations
          </h2>
          <ul className="space-y-2 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            <li>• <strong>PDF Compression Target Size:</strong> Not every PDF can reach extreme targets (e.g., 10 KB) without corrupting content. When unreachable, the smallest valid PDF is returned with a clear warning.</li>
            <li>• <strong>PDF to Word:</strong> Complex multi-column layouts, custom vector typography, or scanned images may require minor adjustments in Word.</li>
            <li>• <strong>OCR &amp; Legacy Office (.doc/.xls/.ppt):</strong> Require Tesseract/OCRmyPDF and LibreOffice installed on the backend (pre-installed in our Docker image).</li>
            <li>• <strong>Digital Signatures:</strong> The built-in signer places a visual signature; legally verifiable PKI signatures require configuring an X.509 certificate on the backend.</li>
            <li>• <strong>Password Unlocking:</strong> Requires the authorized password; unknown encryption is never bypassed.</li>
          </ul>
        </div>
      </div>

      {config && (
        <div className="card p-6 space-y-4">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">Live Server Engine Capabilities</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
            {Object.entries(config.capabilities).map(([key, enabled]) => (
              <div
                key={key}
                className="flex items-center gap-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40 px-3 py-2 text-xs font-medium"
              >
                {enabled ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                ) : (
                  <XCircle className="w-4 h-4 text-slate-400 shrink-0" />
                )}
                <span className="truncate">{key}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

