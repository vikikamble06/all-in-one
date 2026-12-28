import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import type { ToolDefinition } from '../types';
import { ToolIcon } from './ToolIcon';

export const ToolCard: React.FC<{ tool: ToolDefinition }> = ({ tool }) => {
  return (
    <Link
      to={tool.route}
      className="group relative flex flex-col rounded-2xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-soft hover:shadow-card hover:border-brand-300 dark:hover:border-brand-700 hover:-translate-y-0.5 transition-all duration-200"
    >
      <div className="flex items-start justify-between gap-3 mb-3">
        <div
          className={`flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br ${tool.accent} text-white shadow-sm group-hover:scale-105 transition-transform`}
        >
          <ToolIcon name={tool.icon} className="w-5 h-5" />
        </div>
        {tool.badge && (
          <span className="rounded-full bg-brand-50 dark:bg-brand-900/40 px-2.5 py-0.5 text-[11px] font-semibold text-brand-700 dark:text-brand-300 border border-brand-200/60 dark:border-brand-800/60">
            {tool.badge}
          </span>
        )}
      </div>
      <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100 group-hover:text-brand-600 dark:group-hover:text-brand-400 transition-colors">
        {tool.title}
      </h3>
      <p className="mt-1.5 text-sm leading-relaxed text-slate-500 dark:text-slate-400 flex-1">
        {tool.description}
      </p>
      <div className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-brand-600 dark:text-brand-400 opacity-85 group-hover:opacity-100">
        Open tool <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
      </div>
    </Link>
  );
};

