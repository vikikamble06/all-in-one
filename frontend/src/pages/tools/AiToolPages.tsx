import React, { useState } from 'react';
import { FileDropzone } from '../../components/FileDropzone';
import { ToolLayout } from '../../components/ToolLayout';

export const SummarizePdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [detail, setDetail] = useState<'short' | 'detailed' | 'chapters'>('short');
  const [question, setQuestion] = useState('');

  return (
    <ToolLayout toolId="summarize">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {[
              { id: 'short', label: 'Short Summary' },
              { id: 'detailed', label: 'Detailed Summary' },
              { id: 'chapters', label: 'Page-by-Page' },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setDetail(m.id as any)}
                className={`rounded-xl border py-2.5 px-4 text-xs font-semibold ${
                  detail === m.id ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/40 text-brand-700' : 'border-slate-200 dark:border-slate-700'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1.5">Ask a Specific Question About This Document (optional)</label>
            <input value={question} onChange={(e) => setQuestion(e.target.value)} className="input-field" placeholder="e.g., What are the payment terms or key deadlines?" />
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ detail, question }));
              submit(fd);
            }}
            className="btn-primary"
          >
            {question.trim() ? 'Ask Document' : 'Summarize PDF'}
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const TranslatePdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [targetLanguage, setTargetLanguage] = useState('Spanish');

  return (
    <ToolLayout toolId="translate">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="max-w-xs">
            <label className="block text-xs font-semibold mb-1.5">Target Language</label>
            <select value={targetLanguage} onChange={(e) => setTargetLanguage(e.target.value)} className="input-field">
              <option>Spanish</option>
              <option>French</option>
              <option>German</option>
              <option>Hindi</option>
              <option>Portuguese</option>
              <option>Italian</option>
              <option>Japanese</option>
              <option>Chinese</option>
            </select>
          </div>
          <p className="text-xs text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 rounded-xl p-3">
            Requires `AI_API_KEY` configured on the backend server. API keys are never exposed to the browser.
          </p>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ target_language: targetLanguage }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Translate PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PdfToMarkdownPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);

  return (
    <ToolLayout toolId="to-markdown">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Converts headings, paragraphs, bullet lists, tables, and hyperlinks into clean Markdown (`.md`) with live preview.
          </p>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert PDF to Markdown
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

