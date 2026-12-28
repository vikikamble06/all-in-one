import React, { useState } from 'react';
import { FileDropzone } from '../../components/FileDropzone';
import { ToolLayout } from '../../components/ToolLayout';

export const PdfToJpgPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [dpi, setDpi] = useState(150);
  const [quality, setQuality] = useState(88);
  const [pages, setPages] = useState('');

  return (
    <ToolLayout toolId="pdf-to-jpg">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">DPI Resolution</label>
              <select value={dpi} onChange={(e) => setDpi(Number(e.target.value))} className="input-field">
                <option value={72}>72 DPI (Screen)</option>
                <option value={150}>150 DPI (Standard)</option>
                <option value={200}>200 DPI (High)</option>
                <option value={300}>300 DPI (Print)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">JPEG Quality ({quality}%)</label>
              <input type="range" min={40} max={100} value={quality} onChange={(e) => setQuality(Number(e.target.value))} className="w-full accent-brand-600 mt-2.5" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Page Range (optional)</label>
              <input value={pages} onChange={(e) => setPages(e.target.value)} className="input-field" placeholder="All pages (e.g., 1-3)" />
            </div>
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ dpi, quality, pages }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert PDF to JPG
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PdfToWordPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [mode, setMode] = useState<'editable' | 'visual_fidelity'>('editable');
  const [password, setPassword] = useState('');

  return (
    <ToolLayout toolId="pdf-to-word">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-xl">
            {[
              { id: 'editable', label: 'Fully Editable (AI Layout-IR)', desc: 'Reconstructs fonts, colors, headings, tables, borders, images & headers/footers.' },
              { id: 'visual_fidelity', label: 'Visual Fidelity Mode', desc: 'Exact high-res page renders inside Word (image-backed).' },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setMode(m.id as any)}
                className={`rounded-xl border p-3.5 text-left transition ${
                  mode === m.id ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/40 ring-2 ring-brand-500/20' : 'border-slate-200 dark:border-slate-700'
                }`}
              >
                <span className="block text-sm font-bold">{m.label}</span>
                <span className="block text-xs text-slate-500 mt-0.5">{m.desc}</span>
              </button>
            ))}
          </div>
          <div className="max-w-xs">
            <label className="block text-xs font-semibold mb-1.5">Password (if PDF is locked)</label>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="input-field" placeholder="Optional" />
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ mode, password: password || undefined }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert PDF to Word (.docx)
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PdfToPptPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [mode, setMode] = useState<'editable' | 'visual_fidelity'>('editable');

  return (
    <ToolLayout toolId="pdf-to-ppt">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-xl">
            {[
              { id: 'editable', label: 'Fully Editable Slides', desc: 'Reconstructs background colors, shapes, tables, images & styled text boxes.' },
              { id: 'visual_fidelity', label: 'Visual Fidelity Slides', desc: 'High-DPI exact page renders with zero cropping or distortion.' },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setMode(m.id as any)}
                className={`rounded-xl border p-3.5 text-left transition ${
                  mode === m.id ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/40 ring-2 ring-brand-500/20' : 'border-slate-200 dark:border-slate-700'
                }`}
              >
                <span className="block text-sm font-bold">{m.label}</span>
                <span className="block text-xs text-slate-500 mt-0.5">{m.desc}</span>
              </button>
            ))}
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ mode }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert PDF to PowerPoint (.pptx)
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PdfToExcelPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [sheetMode, setSheetMode] = useState<'auto' | 'single' | 'per_page' | 'per_table'>('auto');

  return (
    <ToolLayout toolId="pdf-to-excel">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="max-w-sm">
            <label className="block text-xs font-semibold mb-1.5">Worksheet Organization</label>
            <select value={sheetMode} onChange={(e) => setSheetMode(e.target.value as any)} className="input-field">
              <option value="auto">Automatic (Tables + Document Text sheet)</option>
              <option value="single">One worksheet for complete PDF</option>
              <option value="per_page">One worksheet per PDF page</option>
              <option value="per_table">One worksheet per detected table</option>
            </select>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Reconstructs rows, columns, widths, heights, cell colors, borders, alignments, fonts, and numeric formats into styled <strong>.xlsx</strong> worksheets.
          </p>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ sheet_mode: sheetMode }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert PDF to Excel (.xlsx)
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PdfToPdfaPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  return (
    <ToolLayout toolId="pdf-to-pdfa">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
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
            Convert to Archival PDF/A-2b
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

