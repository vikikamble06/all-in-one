import React, { useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { FileDropzone } from '../../components/FileDropzone';
import { ToolLayout } from '../../components/ToolLayout';
import { inspectPdf } from '../../services/api';

export const RotatePdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [angle, setAngle] = useState(90);
  const [pages, setPages] = useState('');

  return (
    <ToolLayout toolId="rotate">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Rotation Angle</label>
              <select value={angle} onChange={(e) => setAngle(Number(e.target.value))} className="input-field">
                <option value={90}>90° Clockwise</option>
                <option value={180}>180° Upside Down</option>
                <option value={270}>270° Counter-Clockwise</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Pages (optional, e.g., 1, 3-5)</label>
              <input value={pages} onChange={(e) => setPages(e.target.value)} className="input-field" placeholder="All pages" />
            </div>
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ angle, pages }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Rotate PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PageNumbersPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [position, setPosition] = useState('bottom-center');
  const [font, setFont] = useState('helvetica');
  const [fontSize, setFontSize] = useState(11);
  const [color, setColor] = useState('#334155');
  const [startNumber, setStartNumber] = useState(1);
  const [format, setFormat] = useState('Page {n} of {total}');

  return (
    <ToolLayout toolId="page-numbers">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Position</label>
              <select value={position} onChange={(e) => setPosition(e.target.value)} className="input-field">
                <option value="bottom-center">Bottom Center</option>
                <option value="bottom-right">Bottom Right</option>
                <option value="bottom-left">Bottom Left</option>
                <option value="top-center">Top Center</option>
                <option value="top-right">Top Right</option>
                <option value="top-left">Top Left</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Font</label>
              <select value={font} onChange={(e) => setFont(e.target.value)} className="input-field">
                <option value="helvetica">Helvetica</option>
                <option value="times">Times Roman</option>
                <option value="courier">Courier</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Format Template</label>
              <input value={format} onChange={(e) => setFormat(e.target.value)} className="input-field" placeholder="{n}" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Starting Number</label>
              <input type="number" min={1} value={startNumber} onChange={(e) => setStartNumber(Number(e.target.value))} className="input-field" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Font Size (pt)</label>
              <input type="number" min={6} max={36} value={fontSize} onChange={(e) => setFontSize(Number(e.target.value))} className="input-field" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Color</label>
              <input type="color" value={color} onChange={(e) => setColor(e.target.value)} className="h-10 w-full rounded-xl border border-slate-300 dark:border-slate-700 p-1 bg-white dark:bg-slate-800" />
            </div>
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ position, font, font_size: fontSize, color, start_number: startNumber, format }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Add Page Numbers
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const WatermarkPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [wmType, setWmType] = useState<'text' | 'image'>('text');
  const [wmImage, setWmImage] = useState<File[]>([]);
  const [text, setText] = useState('CONFIDENTIAL');
  const [opacity, setOpacity] = useState(0.28);
  const [rotation, setRotation] = useState(45);
  const [fontSize, setFontSize] = useState(48);
  const [color, setColor] = useState('#64748b');
  const [position, setPosition] = useState('center');
  const [pages, setPages] = useState('');

  return (
    <ToolLayout toolId="watermark">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="flex gap-2">
            {(['text', 'image'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setWmType(t)}
                className={`rounded-xl border px-4 py-2 text-xs font-semibold capitalize ${
                  wmType === t ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/40 text-brand-700 dark:text-brand-300' : 'border-slate-200 dark:border-slate-700'
                }`}
              >
                {t} Watermark
              </button>
            ))}
          </div>

          {wmType === 'text' ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1.5">Watermark Text</label>
                <input value={text} onChange={(e) => setText(e.target.value)} className="input-field" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1.5">Font Size (pt)</label>
                <input type="number" min={12} max={120} value={fontSize} onChange={(e) => setFontSize(Number(e.target.value))} className="input-field" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1.5">Color</label>
                <input type="color" value={color} onChange={(e) => setColor(e.target.value)} className="h-10 w-full rounded-xl border border-slate-300 p-1" />
              </div>
            </div>
          ) : (
            <FileDropzone accept=".png,.jpg,.jpeg,.webp" files={wmImage} onFilesChange={setWmImage} label="Upload watermark logo/image" />
          )}

          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Opacity ({Math.round(opacity * 100)}%)</label>
              <input type="range" min={0.05} max={1} step={0.05} value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} className="w-full accent-brand-600 mt-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Rotation (°)</label>
              <input type="number" value={rotation} onChange={(e) => setRotation(Number(e.target.value))} className="input-field" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Position</label>
              <select value={position} onChange={(e) => setPosition(e.target.value)} className="input-field">
                <option value="center">Center</option>
                <option value="top-left">Top Left</option>
                <option value="top-right">Top Right</option>
                <option value="bottom-left">Bottom Left</option>
                <option value="bottom-right">Bottom Right</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Pages (optional)</label>
              <input value={pages} onChange={(e) => setPages(e.target.value)} className="input-field" placeholder="All pages" />
            </div>
          </div>

          <button
            type="button"
            disabled={!files[0] || (wmType === 'image' && !wmImage[0]) || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              if (wmType === 'image' && wmImage[0]) fd.append('watermark_image', wmImage[0]);
              fd.append('options', JSON.stringify({ watermark_type: wmType, text, opacity, rotation, font_size: fontSize, color, position, pages }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Apply Watermark
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const CropPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [unit, setUnit] = useState<'mm' | 'pt' | 'percent'>('mm');
  const [top, setTop] = useState(10);
  const [bottom, setBottom] = useState(10);
  const [left, setLeft] = useState(10);
  const [right, setRight] = useState(10);
  const [pages, setPages] = useState('');

  return (
    <ToolLayout toolId="crop">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Unit</label>
              <select value={unit} onChange={(e) => setUnit(e.target.value as any)} className="input-field">
                <option value="mm">mm</option>
                <option value="pt">pt</option>
                <option value="percent">%</option>
              </select>
            </div>
            <div><label className="block text-xs font-semibold mb-1">Top</label><input type="number" min={0} value={top} onChange={(e) => setTop(Number(e.target.value))} className="input-field" /></div>
            <div><label className="block text-xs font-semibold mb-1">Bottom</label><input type="number" min={0} value={bottom} onChange={(e) => setBottom(Number(e.target.value))} className="input-field" /></div>
            <div><label className="block text-xs font-semibold mb-1">Left</label><input type="number" min={0} value={left} onChange={(e) => setLeft(Number(e.target.value))} className="input-field" /></div>
            <div><label className="block text-xs font-semibold mb-1">Right</label><input type="number" min={0} value={right} onChange={(e) => setRight(Number(e.target.value))} className="input-field" /></div>
          </div>
          <div className="max-w-xs">
            <label className="block text-xs font-semibold mb-1">Pages (optional, e.g., 1-2)</label>
            <input value={pages} onChange={(e) => setPages(e.target.value)} className="input-field" placeholder="All pages" />
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ unit, top, bottom, left, right, pages }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Crop PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

interface EditOp {
  id: number;
  type: 'text' | 'highlight' | 'note' | 'rect' | 'circle' | 'replace_text' | 'rotate' | 'delete_page';
  page: number;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  text?: string;
  find?: string;
  replace?: string;
  color?: string;
  font_size?: number;
  angle?: number;
}

export const EditPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [ops, setOps] = useState<EditOp[]>([
    { id: 1, type: 'text', page: 1, x: 72, y: 72, text: 'Approved', color: '#4f46e5', font_size: 16 },
  ]);

  const addOp = () => {
    setOps((prev) => [...prev, { id: Date.now(), type: 'text', page: 1, x: 72, y: 120, text: '', color: '#1e293b', font_size: 14 }]);
  };

  const updateOp = (id: number, patch: Partial<EditOp>) => {
    setOps((prev) => prev.map((o) => (o.id === id ? { ...o, ...patch } : o)));
  };

  return (
    <ToolLayout toolId="edit">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <p className="text-xs text-slate-600 dark:text-slate-400 bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-900/50 rounded-xl p-3">
            Note: Annotations (inserted text, notes, highlights, shapes) are added cleanly on top of the PDF. &ldquo;Replace Exact Text&rdquo; redacts matching strings and writes replacement text in place.
          </p>
          <div className="space-y-3">
            {ops.map((op) => (
              <div key={op.id} className="rounded-xl border border-slate-200 dark:border-slate-700 p-3.5 space-y-3 bg-slate-50/60 dark:bg-slate-800/40">
                <div className="flex flex-wrap items-center gap-2 justify-between">
                  <div className="flex flex-wrap items-center gap-2">
                    <select value={op.type} onChange={(e) => updateOp(op.id, { type: e.target.value as any })} className="input-field w-44 py-1.5 text-xs">
                      <option value="text">Add Text</option>
                      <option value="highlight">Highlight Box</option>
                      <option value="note">Sticky Note</option>
                      <option value="rect">Rectangle</option>
                      <option value="circle">Circle / Oval</option>
                      <option value="replace_text">Replace Exact Text</option>
                      <option value="rotate">Rotate Page</option>
                      <option value="delete_page">Delete Page</option>
                    </select>
                    <input type="number" min={1} value={op.page} onChange={(e) => updateOp(op.id, { page: Number(e.target.value) })} className="input-field w-20 py-1.5 text-xs" placeholder="Page" />
                    <span className="text-[11px] text-slate-500">Page #</span>
                  </div>
                  <button type="button" onClick={() => setOps((p) => p.filter((x) => x.id !== op.id))} className="p-1.5 text-red-500 hover:bg-red-50 rounded-lg">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                {op.type === 'replace_text' ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <input value={op.find || ''} onChange={(e) => updateOp(op.id, { find: e.target.value })} className="input-field py-1.5 text-xs" placeholder="Text to find" />
                    <input value={op.replace || ''} onChange={(e) => updateOp(op.id, { replace: e.target.value })} className="input-field py-1.5 text-xs" placeholder="Replacement text" />
                  </div>
                ) : op.type === 'rotate' ? (
                  <select value={op.angle || 90} onChange={(e) => updateOp(op.id, { angle: Number(e.target.value) })} className="input-field w-40 py-1.5 text-xs">
                    <option value={90}>90°</option><option value={180}>180°</option><option value={270}>270°</option>
                  </select>
                ) : op.type === 'delete_page' ? null : (
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
                    {(op.type === 'text' || op.type === 'note') && (
                      <input value={op.text || ''} onChange={(e) => updateOp(op.id, { text: e.target.value })} className="input-field col-span-2 py-1.5 text-xs" placeholder="Text content" />
                    )}
                    <input type="number" value={op.x ?? 72} onChange={(e) => updateOp(op.id, { x: Number(e.target.value) })} className="input-field py-1.5 text-xs" placeholder="X (pt)" />
                    <input type="number" value={op.y ?? 72} onChange={(e) => updateOp(op.id, { y: Number(e.target.value) })} className="input-field py-1.5 text-xs" placeholder="Y (pt)" />
                    {(op.type === 'rect' || op.type === 'circle' || op.type === 'highlight') && (
                      <>
                        <input type="number" value={op.width ?? 140} onChange={(e) => updateOp(op.id, { width: Number(e.target.value) })} className="input-field py-1.5 text-xs" placeholder="Width" />
                        <input type="number" value={op.height ?? 24} onChange={(e) => updateOp(op.id, { height: Number(e.target.value) })} className="input-field py-1.5 text-xs" placeholder="Height" />
                      </>
                    )}
                    <input type="color" value={op.color || '#1e293b'} onChange={(e) => updateOp(op.id, { color: e.target.value })} className="h-8 w-full rounded-lg border border-slate-300" />
                  </div>
                )}
              </div>
            ))}
            <button type="button" onClick={addOp} className="btn-secondary text-xs">
              <Plus className="w-3.5 h-3.5" /> Add Operation
            </button>
          </div>
          <button
            type="button"
            disabled={!files[0] || ops.length === 0 || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ operations: ops }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Save Edited PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const PdfFormsPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [fields, setFields] = useState<Array<{ name: string; type: string; page: number; value: any }>>([]);
  const [fillValues, setFillValues] = useState<Record<string, any>>({});
  const [newFieldName, setNewFieldName] = useState('');
  const [newFieldType, setNewFieldType] = useState<'text' | 'checkbox' | 'dropdown'>('text');

  const handleFiles = async (next: File[]) => {
    setFiles(next);
    setFields([]);
    setFillValues({});
    if (next[0]) {
      try {
        const info = await inspectPdf(next[0]);
        setFields(info.form_fields || []);
        const init: Record<string, any> = {};
        (info.form_fields || []).forEach((f) => { init[f.name] = f.value ?? ''; });
        setFillValues(init);
      } catch {}
    }
  };

  return (
    <ToolLayout toolId="forms">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={handleFiles} />

          {fields.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold">Detected Form Fields ({fields.length})</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {fields.map((f) => (
                  <div key={`${f.page}-${f.name}`}>
                    <label className="block text-xs font-semibold mb-1">{f.name} ({f.type}, P{f.page})</label>
                    {f.type.toLowerCase().includes('check') ? (
                      <input
                        type="checkbox"
                        checked={!!fillValues[f.name]}
                        onChange={(e) => setFillValues((prev) => ({ ...prev, [f.name]: e.target.checked }))}
                      />
                    ) : (
                      <input
                        value={String(fillValues[f.name] ?? '')}
                        onChange={(e) => setFillValues((prev) => ({ ...prev, [f.name]: e.target.value }))}
                        className="input-field"
                      />
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 dark:border-slate-700 p-4 space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Add a New Form Field (optional)</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input value={newFieldName} onChange={(e) => setNewFieldName(e.target.value)} className="input-field" placeholder="Field name (e.g., FullName)" />
              <select value={newFieldType} onChange={(e) => setNewFieldType(e.target.value as any)} className="input-field">
                <option value="text">Text Field</option>
                <option value="checkbox">Checkbox</option>
                <option value="dropdown">Dropdown</option>
              </select>
            </div>
          </div>

          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              const newFields = newFieldName.trim()
                ? [{ name: newFieldName.trim(), type: newFieldType, page: 1, x: 72, y: 120 }]
                : [];
              fd.append('options', JSON.stringify({ fill_values: fillValues, new_fields: newFields }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Save Completed PDF Form
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

