import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  Clock,
  Lock,
  Search,
  Server,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  Zap,
} from 'lucide-react';
import { CATEGORY_META, getToolById, TOOLS } from '../data/tools';
import { useRecentTools } from '../hooks/useRecentTools';
import type { ToolCategory } from '../types';
import { ToolCard } from '../components/ToolCard';

const CATEGORY_ORDER: ToolCategory[] = [
  'organize',
  'optimize',
  'convert-to-pdf',
  'convert-from-pdf',
  'edit',
  'security',
  'intelligence',
  'image',
];

const FAQS = [
  {
    q: 'Are my uploaded documents secure and private?',
    a: 'Yes. Every uploaded file is validated by file signature, MIME type, and extension, stored under randomized server-side filenames, and automatically purged after the retention window (default 60 minutes).',
  },
  {
    q: 'Can every PDF be compressed down to 10 KB or 50 KB?',
    a: 'No honest tool can guarantee every PDF shrinks to an arbitrary target size. Our iterative engine optimizes embedded images, downsampling, and PDF structure while preserving readability, and transparently notifies you with the smallest valid file achieved if the target cannot be met safely.',
  },
  {
    q: 'How accurate is PDF to Word conversion?',
    a: 'Our engine analyzes layout blocks, font sizes, headings, tables, borders, and embedded images to build editable DOCX documents. Complex multi-column designs or scanned pages may need minor manual adjustments; run OCR first on scanned PDFs.',
  },
  {
    q: 'Can you unlock a PDF if I forgot its password?',
    a: 'No. For legal and security compliance, DocuNova only removes encryption when you provide the authorized password.',
  },
  {
    q: 'What is the maximum file upload size?',
    a: 'The default configurable limit is 100 MB per upload (and can be tuned via MAX_UPLOAD_SIZE_MB in the backend environment).',
  },
];

export const HomePage: React.FC = () => {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const { recentIds } = useRecentTools();

  const filteredTools = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return [];
    return TOOLS.filter(
      (t) =>
        t.title.toLowerCase().includes(q) ||
        t.description.toLowerCase().includes(q) ||
        t.category.toLowerCase().includes(q)
    );
  }, [search]);

  const popularTools = useMemo(() => TOOLS.filter((t) => t.popular), []);
  const recentTools = useMemo(
    () => recentIds.map((id) => getToolById(id)).filter((t): t is NonNullable<typeof t> => !!t),
    [recentIds]
  );

  const handleQuickDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (!file) return;
    const ext = file.name.toLowerCase();
    if (ext.endsWith('.pdf')) navigate('/tools/compress');
    else if (ext.endsWith('.docx') || ext.endsWith('.doc')) navigate('/tools/word-to-pdf');
    else if (ext.endsWith('.xlsx') || ext.endsWith('.xls')) navigate('/tools/excel-to-pdf');
    else if (ext.endsWith('.pptx') || ext.endsWith('.ppt')) navigate('/tools/ppt-to-pdf');
    else navigate('/tools/jpg-to-pdf');
  };

  return (
    <div className="space-y-20 pb-10">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200/80 dark:border-slate-800 bg-gradient-to-b from-white via-brand-50/40 to-slate-50 dark:from-slate-950 dark:via-brand-950/20 dark:to-slate-950 pt-14 pb-16">
        <div className="pointer-events-none absolute -top-32 left-1/2 -translate-x-1/2 h-96 w-[800px] rounded-full bg-gradient-to-r from-brand-400/15 via-accent-500/15 to-purple-400/15 blur-3xl" />
        <div className="relative mx-auto max-w-6xl px-4 sm:px-6 text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-brand-200 dark:border-brand-800 bg-white/80 dark:bg-slate-900/80 px-3.5 py-1.5 text-xs font-semibold text-brand-700 dark:text-brand-300 shadow-sm mb-6">
            <Sparkles className="w-3.5 h-3.5" /> 38 Real Backend-Powered PDF &amp; Image Tools
          </div>

          <h1 className="mx-auto max-w-4xl text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-[1.1]">
            Convert, Compress and Manage{' '}
            <span className="bg-gradient-to-r from-brand-600 to-accent-600 bg-clip-text text-transparent">
              Documents with AI.
            </span>
          </h1>

          <p className="mx-auto mt-5 max-w-2xl text-base sm:text-lg text-slate-600 dark:text-slate-400 leading-relaxed">
            An intelligent document workspace for PDF, Word, Excel, PowerPoint and images.
          </p>

          {/* Search tools */}
          <div className="mx-auto mt-8 max-w-xl relative">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-400" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tools (e.g., compress, word, merge, redact, image...)"
              aria-label="Search tools"
              className="w-full rounded-2xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 py-3.5 pl-12 pr-4 text-sm shadow-soft focus:border-brand-500 focus:ring-4 focus:ring-brand-500/15 outline-none transition"
            />
            {search.trim() && (
              <div className="absolute left-0 right-0 top-full mt-2 z-30 rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl p-2 text-left max-h-80 overflow-y-auto">
                {filteredTools.length === 0 ? (
                  <p className="px-4 py-3 text-sm text-slate-500">No tools matching “{search}”.</p>
                ) : (
                  filteredTools.map((t) => (
                    <Link
                      key={t.id}
                      to={t.route}
                      className="flex items-center justify-between gap-3 rounded-xl px-3.5 py-2.5 hover:bg-brand-50 dark:hover:bg-slate-800 transition"
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-900 dark:text-white">{t.title}</p>
                        <p className="text-xs text-slate-500 dark:text-slate-400 line-clamp-1">{t.description}</p>
                      </div>
                      <ArrowRight className="w-4 h-4 text-brand-500 shrink-0" />
                    </Link>
                  ))
                )}
              </div>
            )}
          </div>

          {/* Quick drag-and-drop dropzone */}
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={handleQuickDrop}
            className="mx-auto mt-8 max-w-2xl rounded-2xl border-2 border-dashed border-brand-300/80 dark:border-brand-800/80 bg-white/80 dark:bg-slate-900/60 px-6 py-7 backdrop-blur transition hover:border-brand-500"
          >
            <div className="flex flex-col sm:flex-row items-center justify-center gap-4 text-left">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-600 to-accent-600 text-white shadow">
                <UploadCloud className="w-6 h-6" />
              </div>
              <div className="text-center sm:text-left">
                <p className="text-sm font-semibold text-slate-900 dark:text-white">
                  Drag &amp; drop a PDF, Office file, or image here to jump straight in
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Or pick any popular tool below · Up to 100 MB per file · Auto-deleted after processing
                </p>
              </div>
              <Link to="/tools/compress" className="btn-primary text-xs whitespace-nowrap shrink-0">
                Start Now <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Recently Used Tools */}
      {recentTools.length > 0 && (
        <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 mb-5">
            <Clock className="w-5 h-5 text-brand-600" />
            <h2 className="text-xl font-bold text-slate-900 dark:text-white">Recently Used Tools</h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {recentTools.map((tool) => (
              <ToolCard key={tool.id} tool={tool} />
            ))}
          </div>
        </section>
      )}

      {/* Popular Tools */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 mb-6">
          <div>
            <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
              Popular Tools
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
              Most-used document utilities ready for instant processing.
            </p>
          </div>
          <Link to="/category/organize" className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600 dark:text-brand-400 hover:underline">
            Explore all tools <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {popularTools.map((tool) => (
            <ToolCard key={tool.id} tool={tool} />
          ))}
        </div>
      </section>

      {/* Categories Overview */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-6">
          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Browse by Category
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Independent tools organized cleanly by workflow.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {CATEGORY_ORDER.map((catKey) => {
            const meta = CATEGORY_META[catKey];
            const count = TOOLS.filter((t) => t.category === catKey).length;
            return (
              <Link
                key={catKey}
                to={meta.route}
                className="group card p-5 hover:border-brand-400 dark:hover:border-brand-700 hover:shadow-card transition-all"
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-base font-bold text-slate-900 dark:text-white group-hover:text-brand-600 dark:group-hover:text-brand-400">
                    {meta.label}
                  </h3>
                  <span className="rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                    {count}
                  </span>
                </div>
                <p className="mt-2 text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
                  {meta.description}
                </p>
              </Link>
            );
          })}
        </div>
      </section>

      {/* How It Works */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="card p-8 sm:p-12 bg-gradient-to-br from-white via-slate-50 to-brand-50/40 dark:from-slate-900 dark:via-slate-900 dark:to-brand-950/20">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">How It Works</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
              Consistent, transparent background processing for every single file.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
            {[
              { step: '01', title: 'Select & Upload', desc: 'Drag and drop PDFs, Office files, or images with client & server validation.' },
              { step: '02', title: 'Configure Options', desc: 'Pick target size, page ranges, DPI, encryption, or layout options.' },
              { step: '03', title: 'Backend Processing', desc: 'Files run through real Python/PDF workers with live job status polling.' },
              { step: '04', title: 'Verify & Download', desc: 'Outputs are integrity-checked before download and auto-purged later.' },
            ].map((item) => (
              <div key={item.step} className="space-y-2">
                <span className="inline-block rounded-lg bg-brand-100 dark:bg-brand-900/50 px-2.5 py-1 text-xs font-extrabold text-brand-700 dark:text-brand-300">
                  {item.step}
                </span>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">{item.title}</h3>
                <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Security & Privacy Section */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-center">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 dark:bg-emerald-950/40 px-3 py-1 text-xs font-semibold text-emerald-700 dark:text-emerald-300 mb-3">
              <ShieldCheck className="w-4 h-4" /> Security &amp; Privacy First
            </div>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">
              Built to protect sensitive documents from upload to deletion.
            </h2>
            <p className="mt-3 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">
              Every upload is validated by magic byte signature, MIME type, and extension before touching a processing engine. Files are stored under randomized UUID names with automatic expiration cleanup and zero public path exposure.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {[
              { icon: Lock, title: 'AES-256 Encryption', desc: 'Strong PDF protection & authorized-only unlocking.' },
              { icon: Trash2, title: 'Auto-Purge Storage', desc: 'Temporary files expire and delete automatically.' },
              { icon: Server, title: 'Isolated Processing', desc: 'HTML resources stripped; no path traversal.' },
              { icon: Zap, title: 'Verified Outputs', desc: 'Every generated PDF is re-opened & verified before serving.' },
            ].map((item) => (
              <div key={item.title} className="card p-5 space-y-2">
                <item.icon className="w-5 h-5 text-brand-600 dark:text-brand-400" />
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">{item.title}</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="mx-auto max-w-4xl px-4 sm:px-6">
        <div className="text-center mb-8">
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">
            Frequently Asked Questions
          </h2>
        </div>
        <div className="space-y-3">
          {FAQS.map((faq, idx) => (
            <div key={idx} className="card overflow-hidden">
              <button
                type="button"
                onClick={() => setOpenFaq(openFaq === idx ? null : idx)}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-semibold text-slate-900 dark:text-white"
              >
                <span>{faq.q}</span>
                <ChevronDown
                  className={`w-4 h-4 shrink-0 text-slate-500 transition-transform ${openFaq === idx ? 'rotate-180' : ''}`}
                />
              </button>
              {openFaq === idx && (
                <div className="px-5 pb-4 text-sm leading-relaxed text-slate-600 dark:text-slate-400 border-t border-slate-100 dark:border-slate-800 pt-3">
                  {faq.a}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};

