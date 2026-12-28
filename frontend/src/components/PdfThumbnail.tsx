import React, { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import * as pdfjsLib from 'pdfjs-dist';

// Configure PDF.js worker via CDN matching installed version for clean Vite bundling
pdfjsLib.GlobalWorkerOptions.workerSrc = `https://unpkg.com/pdfjs-dist@${pdfjsLib.version}/build/pdf.worker.min.mjs`;

export interface RenderedPageThumb {
  pageNumber: number;
  dataUrl: string;
  width: number;
  height: number;
}

export function usePdfThumbnails(file: File | null, maxPages = 40) {
  const [thumbnails, setThumbnails] = useState<RenderedPageThumb[]>([]);
  const [pageCount, setPageCount] = useState<number>(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) {
      setThumbnails([]);
      setPageCount(0);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    (async () => {
      try {
        const buffer = await file.arrayBuffer();
        const pdf = await pdfjsLib.getDocument({ data: buffer }).promise;
        if (cancelled) return;
        setPageCount(pdf.numPages);
        const count = Math.min(pdf.numPages, maxPages);
        const thumbs: RenderedPageThumb[] = [];

        for (let p = 1; p <= count; p++) {
          if (cancelled) return;
          const page = await pdf.getPage(p);
          const viewport = page.getViewport({ scale: 0.35 });
          const canvas = document.createElement('canvas');
          canvas.width = Math.max(1, Math.floor(viewport.width));
          canvas.height = Math.max(1, Math.floor(viewport.height));
          const ctx = canvas.getContext('2d');
          if (!ctx) continue;
          await page.render({ canvasContext: ctx, viewport }).promise;
          thumbs.push({
            pageNumber: p,
            dataUrl: canvas.toDataURL('image/jpeg', 0.75),
            width: Math.round(page.view[2] - page.view[0]),
            height: Math.round(page.view[3] - page.view[1]),
          });
        }
        if (!cancelled) setThumbnails(thumbs);
      } catch (e: any) {
        if (!cancelled) setError(e?.message || 'Could not render PDF preview (may be password-protected).');
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [file, maxPages]);

  return { thumbnails, pageCount, loading, error };
}

export const PdfThumbnailGrid: React.FC<{
  file: File | null;
  selectedPages?: number[];
  onTogglePage?: (pageNum: number) => void;
  selectionColor?: 'red' | 'brand';
}> = ({ file, selectedPages = [], onTogglePage, selectionColor = 'brand' }) => {
  const { thumbnails, pageCount, loading, error } = usePdfThumbnails(file);

  if (!file) return null;
  if (loading) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 p-4 text-xs text-slate-600 dark:text-slate-400">
        <Loader2 className="w-4 h-4 animate-spin text-brand-600" /> Rendering PDF page previews...
      </div>
    );
  }
  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 dark:border-amber-900/60 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs text-amber-800 dark:text-amber-300">
        Preview unavailable: {error}
      </div>
    );
  }
  if (thumbnails.length === 0) return null;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
        <span>Preview ({pageCount} total page{pageCount !== 1 ? 's' : ''}{pageCount > thumbnails.length ? `, showing first ${thumbnails.length}` : ''})</span>
        {onTogglePage && <span>Click pages to select/deselect</span>}
      </div>
      <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 gap-3 max-h-80 overflow-y-auto p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/40">
        {thumbnails.map((t) => {
          const isSelected = selectedPages.includes(t.pageNumber);
          const ringClass = isSelected
            ? selectionColor === 'red'
              ? 'ring-2 ring-red-500 border-red-500 opacity-75'
              : 'ring-2 ring-brand-500 border-brand-500'
            : 'border-slate-200 dark:border-slate-700 hover:border-brand-300';
          return (
            <button
              key={t.pageNumber}
              type="button"
              onClick={() => onTogglePage?.(t.pageNumber)}
              className={`relative rounded-xl border bg-white dark:bg-slate-900 p-1.5 transition text-center ${ringClass} ${onTogglePage ? 'cursor-pointer' : 'cursor-default'}`}
            >
              <img
                src={t.dataUrl}
                alt={`Page ${t.pageNumber}`}
                className="w-full h-auto rounded-lg object-contain bg-white"
              />
              <span className="mt-1 block text-[11px] font-semibold text-slate-700 dark:text-slate-300">
                Page {t.pageNumber}
              </span>
              {isSelected && (
                <span
                  className={`absolute top-2 right-2 rounded-full px-1.5 py-0.5 text-[10px] font-bold text-white ${
                    selectionColor === 'red' ? 'bg-red-500' : 'bg-brand-600'
                  }`}
                >
                  {selectionColor === 'red' ? 'Remove' : '✓'}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};

