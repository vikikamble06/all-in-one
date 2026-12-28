import React, { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, Copy, RotateCw, Trash2 } from 'lucide-react';
import { FileDropzone } from '../../components/FileDropzone';
import { PdfThumbnailGrid, usePdfThumbnails } from '../../components/PdfThumbnail';
import { ToolLayout } from '../../components/ToolLayout';

export const MergePdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  return (
    <ToolLayout toolId="merge">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone
            accept=".pdf"
            multiple
            reorderable
            files={files}
            onFilesChange={setFiles}
            label="Drop 2 or more PDF files to merge (reorder using arrows)"
          />
          <button
            type="button"
            disabled={files.length < 2 || isBusy}
            onClick={() => {
              const fd = new FormData();
              files.forEach((f) => fd.append('files', f));
              fd.append('options', JSON.stringify({}));
              submit(fd);
            }}
            className="btn-primary w-full sm:w-auto"
          >
            Merge {files.length} PDF{files.length !== 1 ? 's' : ''}
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const SplitPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [mode, setMode] = useState<'all' | 'ranges' | 'equal_groups' | 'extract'>('all');
  const [ranges, setRanges] = useState('1-2, 3-4');
  const [groupSize, setGroupSize] = useState(2);

  return (
    <ToolLayout toolId="split">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          {files[0] && <PdfThumbnailGrid file={files[0]} />}

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {[
              { id: 'all', label: 'Every Page' },
              { id: 'ranges', label: 'Page Ranges' },
              { id: 'equal_groups', label: 'Equal Groups' },
              { id: 'extract', label: 'Extract Single PDF' },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setMode(m.id as any)}
                className={`rounded-xl border px-3 py-2.5 text-xs font-semibold transition ${
                  mode === m.id
                    ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/40 text-brand-700 dark:text-brand-300'
                    : 'border-slate-200 dark:border-slate-700 hover:border-brand-300'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          {(mode === 'ranges' || mode === 'extract') && (
            <div>
              <label className="block text-xs font-semibold mb-1.5">
                {mode === 'ranges' ? 'Page Range Groups (comma separated, e.g., 1-2, 3-5)' : 'Pages to Extract (e.g., 1, 3, 5-6)'}
              </label>
              <input value={ranges} onChange={(e) => setRanges(e.target.value)} className="input-field" placeholder="1-2, 3-4" />
            </div>
          )}

          {mode === 'equal_groups' && (
            <div>
              <label className="block text-xs font-semibold mb-1.5">Pages per Output File</label>
              <input
                type="number"
                min={1}
                value={groupSize}
                onChange={(e) => setGroupSize(Math.max(1, Number(e.target.value)))}
                className="input-field max-w-xs"
              />
            </div>
          )}

          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ mode, ranges, group_size: groupSize }));
              submit(fd);
            }}
            className="btn-primary w-full sm:w-auto"
          >
            Split PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const RemovePagesPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [manual, setManual] = useState('');

  const togglePage = (p: number) => {
    setSelected((prev) => {
      const next = prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p].sort((a, b) => a - b);
      setManual(next.join(', '));
      return next;
    });
  };

  return (
    <ToolLayout toolId="remove-pages">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={(f) => { setFiles(f); setSelected([]); setManual(''); }} />
          {files[0] && (
            <PdfThumbnailGrid file={files[0]} selectedPages={selected} onTogglePage={togglePage} selectionColor="red" />
          )}
          <div>
            <label className="block text-xs font-semibold mb-1.5">Pages to Remove (e.g., 2, 4-5)</label>
            <input value={manual} onChange={(e) => setManual(e.target.value)} className="input-field" placeholder="Select thumbnails above or type pages" />
          </div>
          <button
            type="button"
            disabled={!files[0] || !manual.trim() || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ pages: manual }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Remove Selected Pages
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ExtractPagesPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [manual, setManual] = useState('');

  const togglePage = (p: number) => {
    setSelected((prev) => {
      const next = prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p].sort((a, b) => a - b);
      setManual(next.join(', '));
      return next;
    });
  };

  return (
    <ToolLayout toolId="extract-pages">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={(f) => { setFiles(f); setSelected([]); setManual(''); }} />
          {files[0] && (
            <PdfThumbnailGrid file={files[0]} selectedPages={selected} onTogglePage={togglePage} selectionColor="brand" />
          )}
          <div>
            <label className="block text-xs font-semibold mb-1.5">Pages to Extract (e.g., 1, 3-5)</label>
            <input value={manual} onChange={(e) => setManual(e.target.value)} className="input-field" placeholder="Select thumbnails above or enter ranges" />
          </div>
          <button
            type="button"
            disabled={!files[0] || !manual.trim() || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ pages: manual }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Extract Selected Pages
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

interface OrgPageItem {
  uid: string;
  page: number;
  rotation: number;
  dataUrl?: string;
}

export const OrganizePdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const { thumbnails } = usePdfThumbnails(files[0] || null);
  const [items, setItems] = useState<OrgPageItem[]>([]);

  useEffect(() => {
    if (thumbnails.length > 0) {
      setItems(thumbnails.map((t, i) => ({ uid: `${t.pageNumber}-${i}`, page: t.pageNumber, rotation: 0, dataUrl: t.dataUrl })));
    } else if (!files[0]) {
      setItems([]);
    }
  }, [thumbnails, files]);

  const move = (idx: number, dir: -1 | 1) => {
    const tgt = idx + dir;
    if (tgt < 0 || tgt >= items.length) return;
    const next = [...items];
    [next[idx], next[tgt]] = [next[tgt], next[idx]];
    setItems(next);
  };

  const rotate = (idx: number) => {
    setItems((prev) => prev.map((it, i) => (i === idx ? { ...it, rotation: (it.rotation + 90) % 360 } : it)));
  };

  const duplicate = (idx: number) => {
    const copy = { ...items[idx], uid: `${items[idx].page}-dup-${Date.now()}` };
    const next = [...items];
    next.splice(idx + 1, 0, copy);
    setItems(next);
  };

  const remove = (idx: number) => {
    if (items.length <= 1) return;
    setItems((prev) => prev.filter((_, i) => i !== idx));
  };

  return (
    <ToolLayout toolId="organize">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          {items.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
              {items.map((item, idx) => (
                <div key={item.uid} className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/40 p-2 space-y-2">
                  <div className="flex items-center justify-center bg-white rounded-lg p-1 overflow-hidden h-36">
                    {item.dataUrl && (
                      <img
                        src={item.dataUrl}
                        alt={`Page ${item.page}`}
                        className="max-h-full max-w-full object-contain transition-transform"
                        style={{ transform: `rotate(${item.rotation}deg)` }}
                      />
                    )}
                  </div>
                  <p className="text-center text-xs font-semibold">#{idx + 1} (Orig P{item.page})</p>
                  <div className="flex items-center justify-center gap-1">
                    <button type="button" onClick={() => move(idx, -1)} disabled={idx === 0} title="Move left" className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700 disabled:opacity-30"><ArrowLeft className="w-3.5 h-3.5" /></button>
                    <button type="button" onClick={() => move(idx, 1)} disabled={idx === items.length - 1} title="Move right" className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700 disabled:opacity-30"><ArrowRight className="w-3.5 h-3.5" /></button>
                    <button type="button" onClick={() => rotate(idx)} title="Rotate 90°" className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700"><RotateCw className="w-3.5 h-3.5" /></button>
                    <button type="button" onClick={() => duplicate(idx)} title="Duplicate" className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700"><Copy className="w-3.5 h-3.5" /></button>
                    <button type="button" onClick={() => remove(idx)} disabled={items.length <= 1} title="Delete" className="p-1.5 rounded-lg text-red-500 hover:bg-red-100 dark:hover:bg-red-950/40 disabled:opacity-30"><Trash2 className="w-3.5 h-3.5" /></button>
                  </div>
                </div>
              ))}
            </div>
          )}
          <button
            type="button"
            disabled={!files[0] || items.length === 0 || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ pages_order: items.map((i) => ({ page: i.page, rotation: i.rotation })) }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Save Organized PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ScanToPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [autoCrop, setAutoCrop] = useState(true);
  const [autoEnhance, setAutoEnhance] = useState(true);
  const [applyOcr, setApplyOcr] = useState(false);

  return (
    <ToolLayout toolId="scan-to-pdf">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone
            accept=".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff"
            multiple
            reorderable
            allowCamera
            files={files}
            onFilesChange={setFiles}
            label="Upload scanned document images or capture with your camera"
          />
          <div className="flex flex-wrap gap-4 text-sm">
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={autoCrop} onChange={(e) => setAutoCrop(e.target.checked)} className="rounded text-brand-600" />
              Auto-crop white borders
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={autoEnhance} onChange={(e) => setAutoEnhance(e.target.checked)} className="rounded text-brand-600" />
              Enhance scan contrast
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={applyOcr} onChange={(e) => setApplyOcr(e.target.checked)} className="rounded text-brand-600" />
              Apply OCR (when Tesseract is available)
            </label>
          </div>
          <button
            type="button"
            disabled={files.length === 0 || isBusy}
            onClick={() => {
              const fd = new FormData();
              files.forEach((f) => fd.append('files', f));
              fd.append('options', JSON.stringify({ auto_crop: autoCrop, auto_enhance: autoEnhance, apply_ocr: applyOcr }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Create Scanned PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

