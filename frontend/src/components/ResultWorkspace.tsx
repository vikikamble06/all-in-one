import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  Loader2,
  Maximize2,
  Minimize2,
  Pencil,
  RotateCcw,
  Trash2,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import {
  deleteJobFile,
  extractErrorMessage,
  fetchPreviewMetadata,
  formatFileSize,
  getDownloadUrl,
  getPreviewPageUrl,
  getPreviewUrl,
  renameJobFile,
} from '../services/api';
import type { JobResponse } from '../types';

function splitFilename(filename: string): { stem: string; ext: string } {
  const dot = filename.lastIndexOf('.');
  if (dot <= 0) return { stem: filename, ext: '' };
  return { stem: filename.slice(0, dot), ext: filename.slice(dot) };
}

interface ResultWorkspaceProps {
  job: JobResponse;
  onReset: () => void;
}

export const ResultWorkspace: React.FC<ResultWorkspaceProps> = ({ job, onReset }) => {
  const originalOutputName = job.output_filename || 'output';
  const origParts = splitFilename(originalOutputName);

  const [savedName, setSavedName] = useState(originalOutputName);
  const [customStem, setCustomStem] = useState(origParts.stem);
  const [renaming, setRenaming] = useState(false);
  const [renameMsg, setRenameMsg] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const [previewMeta, setPreviewMeta] = useState<any>(null);
  const [previewLoading, setPreviewLoading] = useState(true);
  const [activePage, setActivePage] = useState(1);
  const [activeSheetIdx, setActiveSheetIdx] = useState(0);
  const [zoom, setZoom] = useState(100);
  const [fullscreen, setFullscreen] = useState(false);

  useEffect(() => {
    setSavedName(originalOutputName);
    setCustomStem(splitFilename(originalOutputName).stem);
    setActivePage(1);
    setActiveSheetIdx(0);
    setZoom(100);
    setPreviewLoading(true);
    fetchPreviewMetadata(job.id)
      .then((m) => setPreviewMeta(m))
      .catch(() => setPreviewMeta(null))
      .finally(() => setPreviewLoading(false));
  }, [job.id, originalOutputName]);

  const savedParts = splitFilename(savedName);
  const liveCandidateName = `${(customStem.trim() || origParts.stem).replace(/[<>:"/\\|?*]+/g, '_')}${origParts.ext}`;

  const handleSaveRename = async () => {
    setRenaming(true);
    setRenameMsg(null);
    try {
      const res = await renameJobFile(job.id, customStem.trim() || origParts.stem);
      setSavedName(res.output_filename);
      setCustomStem(splitFilename(res.output_filename).stem);
      setRenameMsg(`Renamed to ${res.output_filename}`);
    } catch (err) {
      setRenameMsg(extractErrorMessage(err));
    } finally {
      setRenaming(false);
    }
  };

  const handleCancelRename = () => {
    setCustomStem(savedParts.stem);
    setRenameMsg(null);
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await deleteJobFile(job.id);
      onReset();
    } catch {
      setDeleting(false);
    }
  };

  const m = job.result_metadata || {};
  const totalPages = previewMeta?.page_count || 0;
  const isPdfOrOfficePages = previewMeta?.preview_type === 'pages' && totalPages > 0;
  const isSpreadsheet = previewMeta?.preview_type === 'spreadsheet' && Array.isArray(previewMeta?.sheets);
  const isImage = previewMeta?.preview_type === 'image';
  const isText = previewMeta?.preview_type === 'text';

  return (
    <div className="space-y-5">
      {/* HEADER */}
      <div className="card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-400">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">Processing Completed</h2>
              <span className="rounded-full bg-brand-100 dark:bg-brand-900/50 px-2.5 py-0.5 text-[11px] font-bold uppercase text-brand-700 dark:text-brand-300">
                {job.tool.replace(/-/g, ' ')}
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              {m.original_filename ? (
                <>
                  <strong>{m.original_filename}</strong> ({m.original_format || 'SRC'}) → <strong>{savedName}</strong> ({m.output_format || origParts.ext.replace('.', '').toUpperCase()})
                </>
              ) : (
                <>Output: <strong>{savedName}</strong></>
              )}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <a
            href={getPreviewUrl(job.id)}
            target="_blank"
            rel="noreferrer"
            className="btn-secondary text-xs py-2 px-3"
          >
            Open File <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      </div>

      {/* MAIN GRID: PREVIEW + SIDEBAR */}
      <div className={fullscreen ? 'fixed inset-0 z-50 bg-slate-950/95 p-4 overflow-auto flex flex-col gap-4' : 'grid grid-cols-1 lg:grid-cols-3 gap-5'}>
        {/* LARGE PREVIEW VIEWER */}
        <div className={`card overflow-hidden flex flex-col ${fullscreen ? 'flex-1' : 'lg:col-span-2'}`}>
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900">
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200">Live Output Preview</span>

            <div className="flex items-center gap-1.5">
              {isPdfOrOfficePages && (
                <>
                  <button
                    type="button"
                    disabled={activePage <= 1}
                    onClick={() => setActivePage((p) => Math.max(1, p - 1))}
                    className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-30"
                    aria-label="Previous page"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                  </button>
                  <span className="text-xs font-semibold px-1.5">
                    {activePage} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={activePage >= totalPages}
                    onClick={() => setActivePage((p) => Math.min(totalPages, p + 1))}
                    className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-30"
                    aria-label="Next page"
                  >
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </>
              )}

              <button type="button" onClick={() => setZoom((z) => Math.max(50, z - 15))} className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700" aria-label="Zoom out">
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <button type="button" onClick={() => setZoom(100)} className="text-[11px] font-semibold px-1.5" title="Fit to screen">
                {zoom}%
              </button>
              <button type="button" onClick={() => setZoom((z) => Math.min(200, z + 15))} className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700" aria-label="Zoom in">
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setFullscreen((f) => !f)}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700"
                aria-label="Toggle fullscreen preview"
              >
                {fullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
              </button>
            </div>
          </div>

          <div className={`flex-1 overflow-auto bg-slate-100 dark:bg-slate-950/60 p-4 ${fullscreen ? 'min-h-[75vh]' : 'min-h-[420px] max-h-[600px]'}`}>
            {previewLoading ? (
              <div className="h-full min-h-[340px] flex flex-col items-center justify-center gap-2 text-xs text-slate-500">
                <Loader2 className="w-6 h-6 animate-spin text-brand-600" />
                Rendering real preview from output file...
              </div>
            ) : isPdfOrOfficePages ? (
              <div className="flex justify-center">
                <img
                  src={getPreviewPageUrl(job.id, activePage, 140)}
                  alt={`Preview page ${activePage}`}
                  style={{ width: `${zoom}%`, maxWidth: zoom <= 100 ? '100%' : 'none' }}
                  className="rounded-lg shadow-md bg-white transition-all"
                />
              </div>
            ) : isSpreadsheet ? (
              <div className="space-y-3">
                <div className="flex flex-wrap gap-1.5">
                  {previewMeta.sheets.map((s: any, idx: number) => (
                    <button
                      key={s.name}
                      type="button"
                      onClick={() => setActiveSheetIdx(idx)}
                      className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        activeSheetIdx === idx
                          ? 'bg-brand-600 text-white'
                          : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700'
                      }`}
                    >
                      {s.name}
                    </button>
                  ))}
                </div>
                {previewMeta.sheets[activeSheetIdx] && (
                  <div className="overflow-auto rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900">
                    <table className="w-full text-xs border-collapse">
                      <tbody>
                        {previewMeta.sheets[activeSheetIdx].rows.map((row: any[], ri: number) => (
                          <tr key={ri} className="border-b border-slate-100 dark:border-slate-800">
                            <td className="px-2 py-1.5 bg-slate-50 dark:bg-slate-800 text-slate-400 font-mono text-[10px] border-r border-slate-200 dark:border-slate-700 select-none">
                              {ri + 1}
                            </td>
                            {row.map((cell: any, ci: number) => (
                              <td
                                key={ci}
                                style={cell.bg ? { backgroundColor: cell.bg } : undefined}
                                className={`px-2.5 py-1.5 border-r border-slate-100 dark:border-slate-800 whitespace-nowrap ${cell.b ? 'font-bold text-slate-900' : 'text-slate-700 dark:text-slate-200'}`}
                              >
                                {cell.v}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            ) : isImage ? (
              <div className="flex justify-center items-center min-h-[340px]">
                <img
                  src={getPreviewUrl(job.id)}
                  alt={savedName}
                  style={{ width: `${zoom}%`, maxWidth: zoom <= 100 ? '100%' : 'none' }}
                  className="rounded-lg shadow-sm object-contain"
                />
              </div>
            ) : isText ? (
              <pre className="whitespace-pre-wrap text-xs font-mono text-slate-800 dark:text-slate-100 bg-white dark:bg-slate-900 rounded-xl p-4 border border-slate-200 dark:border-slate-800">
                {previewMeta.content}
              </pre>
            ) : (
              <div className="h-full min-h-[300px] flex flex-col items-center justify-center text-center gap-2 text-xs text-slate-500">
                <p>{previewMeta?.message || 'Ready for download (archive/binary output cannot be rendered inline).'}</p>
              </div>
            )}
          </div>
        </div>

        {/* SIDEBAR: METRICS, QUALITY & WARNINGS */}
        {!fullscreen && (
          <div className="space-y-4">
            <div className="card p-5 space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Output Details &amp; Quality Report
              </h3>
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                  <dt className="text-slate-500">Original Size</dt>
                  <dd className="font-bold text-slate-900 dark:text-white mt-0.5">{formatFileSize(job.input_size_bytes)}</dd>
                </div>
                <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                  <dt className="text-slate-500">Output Size</dt>
                  <dd className="font-bold text-emerald-600 dark:text-emerald-400 mt-0.5">{formatFileSize(job.output_size_bytes)}</dd>
                </div>
                {m.target_size_bytes ? (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Requested Size</dt>
                    <dd className="font-bold text-slate-900 dark:text-white mt-0.5">{formatFileSize(m.target_size_bytes)}</dd>
                  </div>
                ) : null}
                {m.reduction_percent !== undefined && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Reduction</dt>
                    <dd className="font-bold text-brand-600 dark:text-brand-400 mt-0.5">{m.reduction_percent}%</dd>
                  </div>
                )}
                {job.processing_time_ms !== undefined && job.processing_time_ms !== null && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Processing Time</dt>
                    <dd className="font-bold text-slate-900 dark:text-white mt-0.5">{(job.processing_time_ms / 1000).toFixed(2)}s</dd>
                  </div>
                )}
                {m.page_count !== undefined && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Pages / Slides</dt>
                    <dd className="font-bold text-slate-900 dark:text-white mt-0.5">
                      {m.original_page_count ? `${m.original_page_count} → ${m.page_count}` : m.page_count}
                    </dd>
                  </div>
                )}
                {m.tables_detected !== undefined && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Tables Detected</dt>
                    <dd className="font-bold text-slate-900 dark:text-white mt-0.5">{m.tables_detected}</dd>
                  </div>
                )}
                {m.text_coverage_percent !== undefined && m.text_coverage_percent !== null && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Text Retention</dt>
                    <dd className={`font-bold mt-0.5 ${m.text_coverage_percent >= 85 ? 'text-emerald-600' : 'text-amber-600'}`}>
                      {m.text_coverage_percent}%
                    </dd>
                  </div>
                )}
                {m.analysis_confidence !== undefined && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">IR Confidence</dt>
                    <dd className="font-bold text-brand-600 dark:text-brand-400 mt-0.5">{Math.round(m.analysis_confidence * 100)}%</dd>
                  </div>
                )}
                {m.text_searchable !== undefined && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Searchable Text</dt>
                    <dd className={`font-bold mt-0.5 ${m.text_searchable ? 'text-emerald-600' : 'text-amber-600'}`}>
                      {m.text_searchable ? 'Preserved' : 'Not preserved'}
                    </dd>
                  </div>
                )}
                {m.pdf_valid !== undefined && (
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-800/70 p-2.5">
                    <dt className="text-slate-500">Validation</dt>
                    <dd className={`font-bold mt-0.5 ${m.pdf_valid ? 'text-emerald-600' : 'text-red-600'}`}>
                      {m.pdf_valid ? 'Passed' : 'Failed'}
                    </dd>
                  </div>
                )}
              </dl>
              {m.engine && (
                <div className="text-[11px] text-slate-500 dark:text-slate-400 pt-1">
                  Engine: <code className="font-semibold text-slate-700 dark:text-slate-200">{m.engine}</code>
                </div>
              )}
            </div>

            {job.result_metadata?.summary && (
              <div className="card p-4 max-h-56 overflow-y-auto">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Summary</h4>
                <pre className="whitespace-pre-wrap text-xs font-sans text-slate-800 dark:text-slate-200 leading-relaxed">
                  {job.result_metadata.summary}
                </pre>
              </div>
            )}

            {job.warnings && job.warnings.length > 0 && (
              <div className="rounded-2xl border border-amber-200 dark:border-amber-900/60 bg-amber-50 dark:bg-amber-950/30 p-4 space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-amber-800 dark:text-amber-300">
                  Formatting &amp; Quality Warnings
                </h4>
                {job.warnings.map((w, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs text-amber-800 dark:text-amber-200">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                    <span>{w}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* BOTTOM ACTION BAR: RENAME + DOWNLOAD + RESET + DELETE */}
      <div className="card p-5 space-y-4">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div className="flex-1 max-w-lg space-y-1.5">
            <label htmlFor="workspace-rename" className="flex items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-slate-200">
              <Pencil className="w-3.5 h-3.5 text-brand-600" /> Rename File Before Downloading
            </label>
            <div className="flex items-center gap-2">
              <div className="flex flex-1 items-center">
                <input
                  id="workspace-rename"
                  type="text"
                  value={customStem}
                  onChange={(e) => setCustomStem(e.target.value)}
                  placeholder={origParts.stem}
                  className="input-field rounded-r-none border-r-0 py-2 text-sm"
                />
                {origParts.ext && (
                  <span className="inline-flex items-center h-[38px] px-3 rounded-r-xl border border-slate-300 dark:border-slate-700 bg-slate-200/70 dark:bg-slate-800 text-xs font-bold text-slate-700 dark:text-slate-300">
                    {origParts.ext}
                  </span>
                )}
              </div>
              <button type="button" onClick={handleSaveRename} disabled={renaming} className="btn-secondary py-2 px-3 text-xs">
                {renaming ? 'Saving...' : 'Apply'}
              </button>
              {customStem !== savedParts.stem && (
                <button type="button" onClick={handleCancelRename} className="text-xs font-medium text-slate-500 hover:text-slate-800 px-1">
                  Cancel
                </button>
              )}
            </div>
            {renameMsg && <p className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">{renameMsg}</p>}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <a
              href={getDownloadUrl(job.id, liveCandidateName)}
              download={liveCandidateName}
              className="btn-primary"
            >
              <Download className="w-4 h-4" /> Download {liveCandidateName}
            </a>
            <button type="button" onClick={onReset} className="btn-secondary">
              <RotateCcw className="w-4 h-4" /> Process Another
            </button>
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleting}
              className="btn-secondary text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30 border-red-200 dark:border-red-900/50"
              aria-label="Delete temporary file"
            >
              <Trash2 className="w-4 h-4" /> Delete
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

