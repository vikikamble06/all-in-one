import React from 'react';

interface LegalPageProps {
  type: 'privacy' | 'terms' | 'contact';
}

export const LegalPage: React.FC<LegalPageProps> = ({ type }) => {
  if (type === 'privacy') {
    return (
      <div className="mx-auto max-w-4xl px-4 sm:px-6 py-12 space-y-6">
        <h1 className="text-3xl font-extrabold">Privacy Policy</h1>
        <div className="card p-6 sm:p-8 space-y-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
          <p><strong>Temporary File Storage:</strong> Uploaded and processed files are stored only temporarily using randomized server-side filenames and automatically deleted after expiration.</p>
          <p><strong>No Unnecessary Data Collection:</strong> We do not read or permanently archive document contents. Database records store only processing metadata (tool, status, timestamps, file sizes).</p>
          <p><strong>Security Controls:</strong> All uploads undergo extension, MIME type, and file-signature validation before processing. Passwords supplied for PDF protection or authorized unlocking are never persisted in logs or databases.</p>
          <p><strong>AI Features:</strong> When an external AI provider key is configured by the administrator, extracted text is sent strictly to execute the requested summarization or translation job.</p>
        </div>
      </div>
    );
  }
  if (type === 'terms') {
    return (
      <div className="mx-auto max-w-4xl px-4 sm:px-6 py-12 space-y-6">
        <h1 className="text-3xl font-extrabold">Terms of Service</h1>
        <div className="card p-6 sm:p-8 space-y-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
          <p>By using DocuNova, you agree to upload only files you own or are legally authorized to process.</p>
          <p>Password unlocking may only be used on documents for which you hold the valid password and authorization. Unauthorized circumvention of encryption is strictly prohibited.</p>
          <p>Converted documents are provided as-is; always review critical contracts, legal filings, financial spreadsheets, and redacted files before distribution.</p>
        </div>
      </div>
    );
  }
  return (
    <div className="mx-auto max-w-4xl px-4 sm:px-6 py-12 space-y-6">
      <h1 className="text-3xl font-extrabold">Contact &amp; Support</h1>
      <div className="card p-6 sm:p-8 space-y-4 text-sm text-slate-600 dark:text-slate-300">
        <p>For technical support, bug reports, or deployment inquiries, reach out to the platform administrator:</p>
        <p className="font-semibold text-slate-900 dark:text-white">Email: support@docunova.app</p>
        <p>API documentation is available at <a href="/docs" className="text-brand-600 underline">/docs</a> when running the backend server.</p>
      </div>
    </div>
  );
};

