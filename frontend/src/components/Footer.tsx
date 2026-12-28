import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';

export const Footer: React.FC = () => {
  return (
    <footer className="mt-20 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="md:col-span-1">
            <Link to="/" className="flex items-center gap-2">
              <img src="/docunova-logo.svg" alt="DocuNova logo" className="h-8 w-8 rounded-lg shadow-sm object-contain" />
              <span className="text-base font-extrabold text-slate-900 dark:text-white">
                Docu<span className="bg-gradient-to-r from-cyan-500 via-blue-600 to-brand-600 bg-clip-text text-transparent">Nova</span>
              </span>
            </Link>
            <p className="mt-3 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
              All-in-one PDF, image, and document processing toolkit engineered for speed, privacy, and reliable formatting.
            </p>
            <div className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
              <ShieldCheck className="w-4 h-4" />
              Auto-deleted after processing window
            </div>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900 dark:text-slate-100 mb-3">
              Core Tools
            </h4>
            <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-400">
              <li><Link to="/tools/merge" className="hover:text-brand-600">Merge PDF</Link></li>
              <li><Link to="/tools/split" className="hover:text-brand-600">Split PDF</Link></li>
              <li><Link to="/tools/compress" className="hover:text-brand-600">Compress PDF</Link></li>
              <li><Link to="/tools/pdf-to-word" className="hover:text-brand-600">PDF to Word</Link></li>
              <li><Link to="/tools/pdf-to-excel" className="hover:text-brand-600">PDF to Excel</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900 dark:text-slate-100 mb-3">
              Security &amp; AI
            </h4>
            <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-400">
              <li><Link to="/tools/protect" className="hover:text-brand-600">Protect PDF</Link></li>
              <li><Link to="/tools/redact" className="hover:text-brand-600">Redact PDF</Link></li>
              <li><Link to="/tools/sign" className="hover:text-brand-600">Sign PDF</Link></li>
              <li><Link to="/tools/summarize" className="hover:text-brand-600">AI Summarizer</Link></li>
              <li><Link to="/tools/image-compress" className="hover:text-brand-600">Image Compressor</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900 dark:text-slate-100 mb-3">
              Company &amp; Legal
            </h4>
            <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-400">
              <li><Link to="/help" className="hover:text-brand-600">Help &amp; Support</Link></li>
              <li><Link to="/privacy" className="hover:text-brand-600">Privacy Policy</Link></li>
              <li><Link to="/terms" className="hover:text-brand-600">Terms of Service</Link></li>
              <li><Link to="/contact" className="hover:text-brand-600">Contact Us</Link></li>
              <li><Link to="/my-files" className="hover:text-brand-600">My Files</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-10 pt-6 border-t border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
          <p>© {new Date().getFullYear()} DocuNova. All rights reserved.</p>
          <p>Files are validated server-side and purged automatically.</p>
        </div>
      </div>
    </footer>
  );
};

