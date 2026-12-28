import React, { useRef, useState } from 'react';
import { ArrowDown, ArrowUp, Camera, FileText, Trash2, UploadCloud } from 'lucide-react';
import { formatFileSize } from '../services/api';

interface FileDropzoneProps {
  accept: string;
  multiple?: boolean;
  files: File[];
  onFilesChange: (files: File[]) => void;
  maxSizeMb?: number;
  allowCamera?: boolean;
  reorderable?: boolean;
  label?: string;
}

export const FileDropzone: React.FC<FileDropzoneProps> = ({
  accept,
  multiple = false,
  files,
  onFilesChange,
  maxSizeMb = 100,
  allowCamera = false,
  reorderable = false,
  label,
}) => {
  const inputRef = useRef<HTMLInputElement>(null);
  const cameraRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const allowedExts = accept
    .split(',')
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean);

  const validateAndAdd = (incoming: FileList | File[]) => {
    setValidationError(null);
    const arr = Array.from(incoming);
    if (!arr.length) return;
    const accepted: File[] = [];
    const maxBytes = maxSizeMb * 1024 * 1024;

    for (const f of arr) {
      const ext = '.' + (f.name.split('.').pop() || '').toLowerCase();
      if (allowedExts.length > 0 && !allowedExts.includes(ext)) {
        setValidationError(`Unsupported file '${f.name}'. Allowed: ${allowedExts.join(', ')}`);
        continue;
      }
      if (f.size === 0) {
        setValidationError(`File '${f.name}' is empty.`);
        continue;
      }
      if (f.size > maxBytes) {
        setValidationError(`File '${f.name}' exceeds the ${maxSizeMb} MB upload limit.`);
        continue;
      }
      accepted.push(f);
    }
    if (accepted.length === 0) return;
    onFilesChange(multiple ? [...files, ...accepted] : [accepted[0]]);
  };

  const moveFile = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= files.length) return;
    const next = [...files];
    [next[idx], next[target]] = [next[target], next[idx]];
    onFilesChange(next);
  };

  const removeFile = (idx: number) => {
    onFilesChange(files.filter((_, i) => i !== idx));
  };

  return (
    <div className="space-y-4">
      <div
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          validateAndAdd(e.dataTransfer.files);
        }}
        className={`relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center cursor-pointer transition-all ${
          dragging
            ? 'border-brand-500 bg-brand-50/70 dark:bg-brand-950/30 scale-[1.01]'
            : 'border-slate-300 dark:border-slate-700 bg-slate-50/60 dark:bg-slate-900/40 hover:border-brand-400 hover:bg-brand-50/30 dark:hover:bg-slate-800/50'
        }`}
      >
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-accent-600 text-white shadow-sm mb-3">
          <UploadCloud className="w-7 h-7" />
        </div>
        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">
          {label || (multiple ? 'Drop files here or click to browse' : 'Drop your file here or click to browse')}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Accepted: {accept.toUpperCase()} · Max {maxSizeMb} MB per file
        </p>
        <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
          <span className="btn-primary text-xs px-4 py-2">Choose File{multiple ? 's' : ''}</span>
          {allowCamera && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                cameraRef.current?.click();
              }}
              className="btn-secondary text-xs px-3 py-2"
            >
              <Camera className="w-3.5 h-3.5" /> Capture with Camera
            </button>
          )}
        </div>
        <input
          ref={inputRef}
          type="file"
          className="hidden"
          accept={accept}
          multiple={multiple}
          onChange={(e) => {
            if (e.target.files) validateAndAdd(e.target.files);
            e.target.value = '';
          }}
        />
        {allowCamera && (
          <input
            ref={cameraRef}
            type="file"
            className="hidden"
            accept="image/*"
            capture="environment"
            onChange={(e) => {
              if (e.target.files) validateAndAdd(e.target.files);
              e.target.value = '';
            }}
          />
        )}
      </div>

      {validationError && (
        <div className="rounded-xl border border-red-200 dark:border-red-900/60 bg-red-50 dark:bg-red-950/40 px-4 py-2.5 text-xs font-medium text-red-700 dark:text-red-300">
          {validationError}
        </div>
      )}

      {files.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400 px-1">
            <span>{files.length} file{files.length > 1 ? 's' : ''} selected</span>
            <button
              type="button"
              onClick={() => onFilesChange([])}
              className="text-red-600 dark:text-red-400 hover:underline"
            >
              Clear all
            </button>
          </div>
          <ul className="divide-y divide-slate-100 dark:divide-slate-800 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
            {files.map((f, idx) => (
              <li key={`${f.name}-${idx}-${f.size}`} className="flex items-center justify-between gap-3 px-4 py-3">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-50 dark:bg-brand-900/30 text-brand-600 dark:text-brand-400">
                    <FileText className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{f.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {formatFileSize(f.size)} {reorderable ? `· Position #${idx + 1}` : ''}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  {reorderable && files.length > 1 && (
                    <>
                      <button
                        type="button"
                        onClick={() => moveFile(idx, -1)}
                        disabled={idx === 0}
                        aria-label={`Move ${f.name} up`}
                        className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-30"
                      >
                        <ArrowUp className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => moveFile(idx, 1)}
                        disabled={idx === files.length - 1}
                        aria-label={`Move ${f.name} down`}
                        className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-30"
                      >
                        <ArrowDown className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    onClick={() => removeFile(idx)}
                    aria-label={`Remove ${f.name}`}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};

