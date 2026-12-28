import React, { useState } from 'react';
import { FileDropzone } from '../../components/FileDropzone';
import { ToolLayout } from '../../components/ToolLayout';

const TARGET_PRESETS = [
  { label: '10 KB', value: '10', unit: 'KB' as const },
  { label: '20 KB', value: '20', unit: 'KB' as const },
  { label: '30 KB', value: '30', unit: 'KB' as const },
  { label: '50 KB', value: '50', unit: 'KB' as const },
  { label: '75 KB', value: '75', unit: 'KB' as const },
  { label: '100 KB', value: '100', unit: 'KB' as const },
  { label: '150 KB', value: '150', unit: 'KB' as const },
  { label: '200 KB', value: '200', unit: 'KB' as const },
  { label: '250 KB', value: '250', unit: 'KB' as const },
  { label: '500 KB', value: '500', unit: 'KB' as const },
  { label: '1 MB', value: '1', unit: 'MB' as const },
  { label: '2 MB', value: '2', unit: 'MB' as const },
  { label: '5 MB', value: '5', unit: 'MB' as const },
];

type CompressMode = 'normal' | 'recommended' | 'extreme' | 'target_size';

export const CompressPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [mode, setMode] = useState<CompressMode>('target_size');
  const [targetValue, setTargetValue] = useState('50');
  const [targetUnit, setTargetUnit] = useState<'KB' | 'MB'>('KB');
  const [allowRasterization, setAllowRasterization] = useState(true);
  const [allowGrayscale, setAllowGrayscale] = useState(true);
  const [allowMonochrome, setAllowMonochrome] = useState(true);
  const [preserveSearchableText, setPreserveSearchableText] = useState(false);
  const [minDpi, setMinDpi] = useState(16);
  const [jpegQuality, setJpegQuality] = useState(65);
  const [imageDpi, setImageDpi] = useState(150);
  const [stripMetadata, setStripMetadata] = useState(true);

  const selectMode = (next: CompressMode) => {
    setMode(next);
    if (next === 'extreme' || next === 'target_size') {
      setAllowRasterization(true);
      setAllowGrayscale(true);
      setAllowMonochrome(true);
      setPreserveSearchableText(false);
    } else {
      setAllowRasterization(false);
      setPreserveSearchableText(true);
    }
  };

  return (
    <ToolLayout toolId="compress">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />

          <div className="space-y-3">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Compression Mode</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {[
                { id: 'normal', title: 'NORMAL', desc: 'Preserve original appearance, fonts, and searchable text.' },
                { id: 'recommended', title: 'RECOMMENDED', desc: 'Balanced size reduction and visual quality.' },
                { id: 'extreme', title: 'EXTREME', desc: 'Max size reduction using rasterization, grayscale & CCITT G4.' },
                { id: 'target_size', title: 'TARGET SIZE', desc: 'Auto-switches engines (1→4) to reach your exact KB/MB target.' },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => selectMode(opt.id as CompressMode)}
                  className={`rounded-xl border p-4 text-left transition ${
                    mode === opt.id
                      ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/40 ring-2 ring-brand-500/20'
                      : 'border-slate-200 dark:border-slate-700 hover:border-brand-300'
                  }`}
                >
                  <span className="block text-xs font-extrabold tracking-wide text-slate-900 dark:text-white">{opt.title}</span>
                  <span className="block mt-1 text-xs text-slate-500 dark:text-slate-400">{opt.desc}</span>
                </button>
              ))}
            </div>
          </div>

          {mode === 'target_size' && (
            <div className="rounded-xl border border-brand-200 dark:border-brand-900/60 bg-brand-50/40 dark:bg-brand-950/20 p-4 space-y-4">
              <div className="flex flex-wrap gap-2">
                {TARGET_PRESETS.map((p) => {
                  const active = targetValue === p.value && targetUnit === p.unit;
                  return (
                    <button
                      key={p.label}
                      type="button"
                      onClick={() => {
                        setTargetValue(p.value);
                        setTargetUnit(p.unit);
                      }}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                        active
                          ? 'border-brand-500 bg-brand-600 text-white'
                          : 'border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 hover:border-brand-400'
                      }`}
                    >
                      {p.label}
                    </button>
                  );
                })}
              </div>
              <div className="flex items-center gap-2 max-w-sm">
                <input
                  type="number"
                  min={1}
                  step="any"
                  value={targetValue}
                  onChange={(e) => setTargetValue(e.target.value)}
                  className="input-field"
                  placeholder="Custom target size"
                  aria-label="Target file size"
                />
                <select
                  value={targetUnit}
                  onChange={(e) => setTargetUnit(e.target.value as 'KB' | 'MB')}
                  className="input-field w-24"
                  aria-label="Target size unit"
                >
                  <option value="KB">KB</option>
                  <option value="MB">MB</option>
                </select>
              </div>
              <p className="text-[11px] text-slate-600 dark:text-slate-400">
                Runs adaptive binary search across Normal → Aggressive Image/Fonts → Grayscale JPEG Rasterization → 1-bit CCITT Group 4 Monochrome → Ultra-Low-Size Fallback. Verifies actual output bytes and page count after every pass.
              </p>
            </div>
          )}

          {(mode === 'extreme' || mode === 'target_size') ? (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 p-4 space-y-4">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Aggressive Compression Options
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-medium">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={allowRasterization} onChange={(e) => setAllowRasterization(e.target.checked)} className="rounded text-brand-600" />
                  Allow page rasterization (recommended for strict targets)
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={allowGrayscale} onChange={(e) => setAllowGrayscale(e.target.checked)} className="rounded text-brand-600" />
                  Allow grayscale conversion
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={allowMonochrome} onChange={(e) => setAllowMonochrome(e.target.checked)} className="rounded text-brand-600" />
                  Allow 1-bit monochrome CCITT Group 4 fallback
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={preserveSearchableText} onChange={(e) => setPreserveSearchableText(e.target.checked)} className="rounded text-brand-600" />
                  Preserve searchable text (disables rasterization)
                </label>
              </div>
              <div className="max-w-xs">
                <label className="block text-xs font-semibold mb-1">Preferred Minimum DPI: {minDpi} DPI (auto-lowers further if strict target requires)</label>
                <input
                  type="range"
                  min={6}
                  max={120}
                  step={2}
                  value={minDpi}
                  onChange={(e) => setMinDpi(Number(e.target.value))}
                  className="w-full accent-brand-600"
                />
              </div>
              {allowRasterization && !preserveSearchableText && (
                <p className="text-[11px] text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 rounded-lg px-3 py-2">
                  Warning: Rasterized PDFs preserve all pages and visible content but may not allow text selection or searching.
                </p>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1">JPEG Image Quality: {jpegQuality}%</label>
                <input type="range" min={20} max={95} value={jpegQuality} onChange={(e) => setJpegQuality(Number(e.target.value))} className="w-full accent-brand-600" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Target Image DPI: {imageDpi} DPI</label>
                <input type="range" min={60} max={300} step={10} value={imageDpi} onChange={(e) => setImageDpi(Number(e.target.value))} className="w-full accent-brand-600" />
              </div>
            </div>
          )}

          <label className="flex items-center gap-2 text-xs font-medium cursor-pointer">
            <input type="checkbox" checked={stripMetadata} onChange={(e) => setStripMetadata(e.target.checked)} className="rounded text-brand-600" />
            Remove unnecessary metadata &amp; optimize PDF object streams
          </label>

          <button
            type="button"
            disabled={!files[0] || isBusy || (mode === 'target_size' && (!targetValue || Number(targetValue) <= 0))}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append(
                'options',
                JSON.stringify({
                  mode,
                  target_size: mode === 'target_size' ? Number(targetValue) : null,
                  target_unit: targetUnit,
                  allow_rasterization: allowRasterization,
                  allow_grayscale: allowGrayscale,
                  allow_monochrome: allowMonochrome,
                  preserve_searchable_text: preserveSearchableText,
                  min_dpi: minDpi,
                  jpeg_quality: mode === 'normal' || mode === 'recommended' ? jpegQuality : undefined,
                  image_dpi: mode === 'normal' || mode === 'recommended' ? imageDpi : undefined,
                  strip_metadata: stripMetadata,
                })
              );
              submit(fd);
            }}
            className="btn-primary"
          >
            {mode === 'target_size' ? `Compress to ${targetValue} ${targetUnit}` : 'Compress PDF'}
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const RepairPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  return (
    <ToolLayout toolId="repair">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Validates the PDF cross-reference table and object streams using qpdf (when installed) and PyMuPDF recovery.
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
            Repair PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const OcrPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [language, setLanguage] = useState('eng');

  return (
    <ToolLayout toolId="ocr">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="max-w-xs">
            <label className="block text-xs font-semibold mb-1.5">OCR Language</label>
            <select value={language} onChange={(e) => setLanguage(e.target.value)} className="input-field">
              <option value="eng">English (eng)</option>
              <option value="spa">Spanish (spa)</option>
              <option value="fra">French (fra)</option>
              <option value="deu">German (deu)</option>
              <option value="ita">Italian (ita)</option>
              <option value="por">Portuguese (por)</option>
              <option value="hin">Hindi (hin)</option>
            </select>
          </div>
          <p className="text-xs text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/30 rounded-xl p-3 border border-amber-200 dark:border-amber-900/50">
            Note: OCR requires Tesseract OCR / OCRmyPDF on the backend server (pre-configured in our Docker deployment).
          </p>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ language }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Run OCR Recognition
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

