import React, { useState } from 'react';
import { FileDropzone } from '../../components/FileDropzone';
import { ToolLayout } from '../../components/ToolLayout';

export const JpgToPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [pageSize, setPageSize] = useState('a4');
  const [orientation, setOrientation] = useState('auto');
  const [marginMm, setMarginMm] = useState(10);
  const [quality, setQuality] = useState(88);

  return (
    <ToolLayout toolId="jpg-to-pdf">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone
            accept=".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff,.gif"
            multiple
            reorderable
            files={files}
            onFilesChange={setFiles}
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Page Size</label>
              <select value={pageSize} onChange={(e) => setPageSize(e.target.value)} className="input-field">
                <option value="a4">A4</option>
                <option value="letter">US Letter</option>
                <option value="legal">Legal</option>
                <option value="fit">Fit to Image</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Orientation</label>
              <select value={orientation} onChange={(e) => setOrientation(e.target.value)} className="input-field">
                <option value="auto">Auto</option>
                <option value="portrait">Portrait</option>
                <option value="landscape">Landscape</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Margin (mm)</label>
              <input type="number" min={0} max={40} value={marginMm} onChange={(e) => setMarginMm(Number(e.target.value))} className="input-field" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Quality ({quality}%)</label>
              <input type="range" min={30} max={100} value={quality} onChange={(e) => setQuality(Number(e.target.value))} className="w-full accent-brand-600 mt-2" />
            </div>
          </div>
          <button
            type="button"
            disabled={files.length === 0 || isBusy}
            onClick={() => {
              const fd = new FormData();
              files.forEach((f) => fd.append('files', f));
              fd.append('options', JSON.stringify({ page_size: pageSize, orientation, margin_mm: marginMm, quality }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert {files.length} Image{files.length !== 1 ? 's' : ''} to PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const WordToPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  return (
    <ToolLayout toolId="word-to-pdf">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".doc,.docx" files={files} onFilesChange={setFiles} />
          <p className="text-xs text-slate-600 dark:text-slate-400 bg-slate-50 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-200 dark:border-slate-700">
            Uses the <strong>native Office rendering engine</strong> (Microsoft Word on Windows or isolated LibreOffice headless in Linux/Docker) — never reconstructs documents with text extraction. Runs font checks and post-conversion validation automatically.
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
            Convert Word to PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PptToPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  return (
    <ToolLayout toolId="ppt-to-pdf">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".ppt,.pptx" files={files} onFilesChange={setFiles} />
          <p className="text-xs text-slate-600 dark:text-slate-400 bg-slate-50 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-200 dark:border-slate-700">
            Uses the <strong>native presentation renderer</strong> (Microsoft PowerPoint or isolated LibreOffice headless) to preserve exact slide size, aspect ratio, backgrounds, fonts, shapes, tables, and charts.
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
            Convert PowerPoint to PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ExcelToPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [orientation, setOrientation] = useState('auto');
  const [sheets, setSheets] = useState('');

  return (
    <ToolLayout toolId="excel-to-pdf">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".xls,.xlsx" files={files} onFilesChange={setFiles} />
          <p className="text-xs text-slate-600 dark:text-slate-400 bg-slate-50 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-200 dark:border-slate-700">
            Respects your workbook&apos;s original print areas, column widths, merged cells, borders, charts, colors, and formulas using the <strong>native spreadsheet renderer</strong>.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Page Orientation</label>
              <select value={orientation} onChange={(e) => setOrientation(e.target.value)} className="input-field">
                <option value="auto">Keep Original Workbook Print Setup</option>
                <option value="landscape">Override: Landscape</option>
                <option value="portrait">Override: Portrait</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Specific Worksheets (optional, comma-separated)</label>
              <input value={sheets} onChange={(e) => setSheets(e.target.value)} className="input-field" placeholder="Leave blank for all worksheets" />
            </div>
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              const opts: Record<string, any> = { sheets };
              if (orientation !== 'auto') opts.orientation = orientation;
              fd.append('options', JSON.stringify(opts));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert Excel to PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const HtmlToPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [html, setHtml] = useState('<h1>Quarterly Report</h1>\n<p>Generated cleanly with DocuNova.</p>\n<table border="1" cellpadding="6"><tr><th>Metric</th><th>Value</th></tr><tr><td>Revenue</td><td>$124,000</td></tr></table>');
  const [pageSize, setPageSize] = useState('a4');
  const [orientation, setOrientation] = useState('portrait');

  return (
    <ToolLayout toolId="html-to-pdf">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".html,.htm" files={files} onFilesChange={setFiles} label="Upload an HTML file (or paste HTML below)" />
          {files.length === 0 && (
            <div>
              <label className="block text-xs font-semibold mb-1.5">Paste HTML Markup</label>
              <textarea
                rows={7}
                value={html}
                onChange={(e) => setHtml(e.target.value)}
                className="input-field font-mono text-xs"
              />
              <p className="mt-1 text-[11px] text-slate-500">External scripts, iframes, and remote HTTP resources are automatically blocked for security.</p>
            </div>
          )}
          <div className="grid grid-cols-2 gap-4 max-w-md">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Page Size</label>
              <select value={pageSize} onChange={(e) => setPageSize(e.target.value)} className="input-field">
                <option value="a4">A4</option>
                <option value="letter">Letter</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Orientation</label>
              <select value={orientation} onChange={(e) => setOrientation(e.target.value)} className="input-field">
                <option value="portrait">Portrait</option>
                <option value="landscape">Landscape</option>
              </select>
            </div>
          </div>
          <button
            type="button"
            disabled={(!files[0] && !html.trim()) || isBusy}
            onClick={() => {
              const fd = new FormData();
              if (files[0]) fd.append('file', files[0]);
              else fd.append('html', html);
              fd.append('options', JSON.stringify({ page_size: pageSize, orientation }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert HTML to PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

