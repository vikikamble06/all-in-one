import React, { useState } from 'react';
import { FileDropzone } from '../../components/FileDropzone';
import { ToolLayout } from '../../components/ToolLayout';

export const ImageCompressPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [quality, setQuality] = useState(72);
  const [targetKb, setTargetKb] = useState('');
  const [format, setFormat] = useState('jpg');

  return (
    <ToolLayout toolId="image-compress">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Quality: {quality}%</label>
              <input type="range" min={15} max={95} value={quality} onChange={(e) => setQuality(Number(e.target.value))} className="w-full accent-brand-600 mt-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Target Size in KB (optional)</label>
              <input type="number" min={5} value={targetKb} onChange={(e) => setTargetKb(e.target.value)} className="input-field" placeholder="e.g., 100" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Output Format</label>
              <select value={format} onChange={(e) => setFormat(e.target.value)} className="input-field">
                <option value="jpg">JPG</option>
                <option value="webp">WebP (smaller)</option>
                <option value="png">PNG (lossless)</option>
              </select>
            </div>
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ quality, target_size_kb: targetKb || null, format }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Compress Image
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ImageConvertPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [targetFormat, setTargetFormat] = useState('webp');
  const [quality, setQuality] = useState(90);
  const [dpi, setDpi] = useState('');

  return (
    <ToolLayout toolId="image-convert">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff,.gif" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Target Format</label>
              <select value={targetFormat} onChange={(e) => setTargetFormat(e.target.value)} className="input-field">
                <option value="png">PNG (preserves transparency)</option>
                <option value="jpg">JPG / JPEG</option>
                <option value="webp">WebP (preserves transparency)</option>
                <option value="tiff">TIFF</option>
                <option value="bmp">BMP</option>
                <option value="gif">GIF</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Quality: {quality}%</label>
              <input type="range" min={20} max={100} value={quality} onChange={(e) => setQuality(Number(e.target.value))} className="w-full accent-brand-600 mt-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">DPI (optional)</label>
              <input type="number" min={36} max={600} value={dpi} onChange={(e) => setDpi(e.target.value)} className="input-field" placeholder="e.g., 300" />
            </div>
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ target_format: targetFormat, quality, dpi: dpi ? Number(dpi) : null }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Convert Image to {targetFormat.toUpperCase()}
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ImageResizePage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [width, setWidth] = useState('1200');
  const [height, setHeight] = useState('');
  const [maintainAspect, setMaintainAspect] = useState(true);
  const [dpi, setDpi] = useState('');

  return (
    <ToolLayout toolId="image-resize">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div><label className="block text-xs font-semibold mb-1.5">Width (px)</label><input type="number" value={width} onChange={(e) => setWidth(e.target.value)} className="input-field" placeholder="e.g., 1200" /></div>
            <div><label className="block text-xs font-semibold mb-1.5">Height (px)</label><input type="number" value={height} onChange={(e) => setHeight(e.target.value)} className="input-field" placeholder="Auto" /></div>
            <div><label className="block text-xs font-semibold mb-1.5">DPI (optional)</label><input type="number" value={dpi} onChange={(e) => setDpi(e.target.value)} className="input-field" placeholder="e.g., 300" /></div>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={maintainAspect} onChange={(e) => setMaintainAspect(e.target.checked)} />
            Maintain aspect ratio
          </label>
          <button
            type="button"
            disabled={!files[0] || (!width && !height) || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ width: width ? Number(width) : null, height: height ? Number(height) : null, maintain_aspect: maintainAspect, dpi: dpi ? Number(dpi) : null }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Resize Image
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ImageCropPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [x, setX] = useState(0);
  const [y, setY] = useState(0);
  const [width, setWidth] = useState(600);
  const [height, setHeight] = useState(400);
  const [rotate, setRotate] = useState(0);

  return (
    <ToolLayout toolId="image-crop">
      {({ submit, isBusy }) => (
        <div className="space-y-6">
          <FileDropzone accept=".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff" files={files} onFilesChange={setFiles} />
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <div><label className="block text-xs font-semibold mb-1">X (px)</label><input type="number" min={0} value={x} onChange={(e) => setX(Number(e.target.value))} className="input-field" /></div>
            <div><label className="block text-xs font-semibold mb-1">Y (px)</label><input type="number" min={0} value={y} onChange={(e) => setY(Number(e.target.value))} className="input-field" /></div>
            <div><label className="block text-xs font-semibold mb-1">Width (px)</label><input type="number" min={1} value={width} onChange={(e) => setWidth(Number(e.target.value))} className="input-field" /></div>
            <div><label className="block text-xs font-semibold mb-1">Height (px)</label><input type="number" min={1} value={height} onChange={(e) => setHeight(Number(e.target.value))} className="input-field" /></div>
            <div>
              <label className="block text-xs font-semibold mb-1">Rotate</label>
              <select value={rotate} onChange={(e) => setRotate(Number(e.target.value))} className="input-field">
                <option value={0}>0°</option><option value={90}>90°</option><option value={180}>180°</option><option value={270}>270°</option>
              </select>
            </div>
          </div>
          <button
            type="button"
            disabled={!files[0] || isBusy}
            onClick={() => {
              const fd = new FormData();
              fd.append('file', files[0]);
              fd.append('options', JSON.stringify({ x, y, width, height, rotate }));
              submit(fd);
            }}
            className="btn-primary"
          >
            Crop &amp; Rotate Image
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

export const ExtractImagesPage: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  return (
    <ToolLayout toolId="extract-images">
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
            Extract Embedded Images
          </button>
        </div>
      )}
    </ToolLayout>
  );
};

