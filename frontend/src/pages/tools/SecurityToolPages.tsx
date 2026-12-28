import React, { useRef, useState } from 'react';
import { FileDropzone } from '../../components/FileDropzone';
import { ToolLayout } from '../../components/ToolLayout';

export const ProtectPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [userPassword, setUserPassword] = useState('');
  const [allowPrint, setAllowPrint] = useState(true);
  const [allowCopy, setAllowCopy] = useState(false);
  const [allowModify, setAllowModify] = useState(false);

  return (
    <ToolLayout toolId="protect">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="max-w-sm">
            <label className="block text-xs font-semibold mb-1.5">Set Password (AES-256, min 4 chars)</label>
            <input type="password" value={userPassword} onChange={(e) => setUserPassword(e.target.value)} className="input-field" placeholder="Enter strong password" />
          </div>
          <div className="flex flex-wrap gap-4 text-sm">
            <label className="flex items-center gap-2"><input type="checkbox" checked={allowPrint} onChange={(e) => setAllowPrint(e.target.checked)} /> Allow printing</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={allowCopy} onChange={(e) => setAllowCopy(e.target.checked)} /> Allow copying text</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={allowModify} onChange={(e) => setAllowModify(e.target.checked)} /> Allow modifications</label>
          </div>
          <button
            type="button"
            disabled={!files[0] || userPassword.length < 4 || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ user_password: userPassword, allow_print: allowPrint, allow_copy: allowCopy, allow_modify: allowModify }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Encrypt &amp; Protect PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const UnlockPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [password, setPassword] = useState('');

  return (
    <ToolLayout toolId="unlock">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="max-w-sm">
            <label className="block text-xs font-semibold mb-1.5">Current Authorized Password</label>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="input-field" placeholder="Enter PDF password" />
          </div>
          <p className="text-xs text-slate-500">
            For legal and security compliance, password removal requires providing the valid password. Unknown encryption is never bypassed.
          </p>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ password }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Unlock PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const SignPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [sigImage, setSigImage] = useState<File[]>([]);
  const [mode, setMode] = useState<'draw' | 'type' | 'upload'>('draw');
  const [signerName, setSignerName] = useState('');
  const [pageNum, setPageNum] = useState(1);
  const [hasDrawn, setHasDrawn] = useState(false);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);

  const startDraw = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const ctx = canvasRef.current?.getContext('2d');
    if (!ctx || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    drawing.current = true;
    setHasDrawn(true);
    ctx.lineWidth = 2.5;
    ctx.lineCap = 'round';
    ctx.strokeStyle = '#1e293b';
    ctx.beginPath();
    ctx.moveTo(e.clientX - rect.left, e.clientY - rect.top);
  };

  const moveDraw = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawing.current || !canvasRef.current) return;
    const ctx = canvasRef.current.getContext('2d');
    if (!ctx) return;
    const rect = canvasRef.current.getBoundingClientRect();
    ctx.lineTo(e.clientX - rect.left, e.clientY - rect.top);
    ctx.stroke();
  };

  const endDraw = () => {
    drawing.current = false;
  };

  const clearCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.getContext('2d')?.clearRect(0, 0, canvas.width, canvas.height);
    setHasDrawn(false);
  };

  return (
    <ToolLayout toolId="sign">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div className="rounded-xl border border-amber-200 dark:border-amber-900/50 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs text-amber-800 dark:text-amber-200">
            Creates a <strong>visual signature</strong> (not a legally verifiable X.509 cryptographic digital signature unless backend certificates are configured).
          </div>
          <div className="flex gap-2">
            {(['draw', 'type', 'upload'] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`rounded-xl border px-4 py-2 text-xs font-semibold capitalize ${
                  mode === m ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/40 text-brand-700' : 'border-slate-200 dark:border-slate-700'
                }`}
              >
                {m}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Signer Name</label>
              <input value={signerName} onChange={(e) => setSignerName(e.target.value)} className="input-field" placeholder="Jane Doe" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Page Number</label>
              <input type="number" min={1} value={pageNum} onChange={(e) => setPageNum(Number(e.target.value))} className="input-field" />
            </div>
          </div>

          {mode === 'draw' && (
            <div className="space-y-2">
              <canvas
                ref={canvasRef}
                width={460}
                height={140}
                onPointerDown={startDraw}
                onPointerMove={moveDraw}
                onPointerUp={endDraw}
                onPointerLeave={endDraw}
                className="w-full max-w-md rounded-xl border-2 border-slate-300 bg-white touch-none cursor-crosshair"
              />
              <button type="button" onClick={clearCanvas} className="btn-secondary text-xs py-1 px-3">Clear Pad</button>
            </div>
          )}

          {mode === 'upload' && (
            <FileDropzone accept=".png,.jpg,.jpeg,.webp" files={sigImage} onFilesChange={setSigImage} label="Upload transparent signature image" />
          )}

          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              if (mode === 'upload' && sigImage[0]) fd.append('signature_image', sigImage[0]);
              const dataUrl = mode === 'draw' && hasDrawn && canvasRef.current ? canvasRef.current.toDataURL('image/png') : undefined;
              fd.append('options', JSON.stringify({ signer_name: signerName, page: pageNum, signature_data_url: dataUrl }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Sign PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const RedactPdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [terms, setTerms] = useState('');

  return (
    <ToolLayout toolId="redact">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".pdf" files={files} onFilesChange={setFiles} />
          <div>
            <label className="block text-xs font-semibold mb-1.5">Sensitive Terms to Permanently Scrub (comma or newline separated)</label>
            <textarea
              rows={4}
              value={terms}
              onChange={(e) => setTerms(e.target.value)}
              className="input-field"
              placeholder="e.g., 123-45-6789, Confidential Account, john@example.com"
            />
          </div>
          <p className="text-xs text-red-700 dark:text-red-300 bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900/50 rounded-xl p-3">
            Redaction permanently deletes matching text, underlying image pixels, and document metadata — then verifies the redacted strings are no longer extractable.
          </p>
          <button
            type="button"
            disabled={!files[0] || !terms.trim() || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ terms }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Permanently Redact PDF
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ComparePdfPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);

  return (
    <ToolLayout toolId="compare">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone
            accept=".pdf"
            multiple
            reorderable
            files={files}
            onFilesChange={setFiles}
            label="Upload exactly 2 PDFs to compare (Document A first, Document B second)"
          />
          <button
            type="button"
            disabled={files.length !== 2 || isBusy}
            onClick={() => {
              const fd = new FormData();
              files.forEach((f) => fd.append('files', f));
              submit(fd);
            }}
            className="btn-primary"
          >
            Compare Documents
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

