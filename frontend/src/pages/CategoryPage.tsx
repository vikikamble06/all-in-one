import React from 'react';
import { useParams, Link } from 'react-router-dom';
import { CATEGORY_META, getToolsByCategory } from '../data/tools';
import type { ToolCategory } from '../types';
import { ToolCard } from '../components/ToolCard';

export const CategoryPage: React.FC = () => {
  const { category } = useParams<{ category: string }>();
  const meta = category ? CATEGORY_META[category as ToolCategory] : undefined;

  if (!meta) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-20 text-center">
        <h1 className="text-2xl font-bold">Category not found</h1>
        <Link to="/" className="btn-primary mt-6">Back Home</Link>
      </div>
    );
  }

  const tools = getToolsByCategory(category as ToolCategory);

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-12 space-y-8">
      <div className="max-w-3xl">
        <span className="inline-block rounded-full bg-brand-50 dark:bg-brand-900/40 px-3 py-1 text-xs font-semibold text-brand-700 dark:text-brand-300 mb-3">
          {tools.length} Tool{tools.length !== 1 ? 's' : ''}
        </span>
        <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          {meta.label}
        </h1>
        <p className="mt-2 text-base text-slate-600 dark:text-slate-400">{meta.description}</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
        {tools.map((t) => (
          <ToolCard key={t.id} tool={t} />
        ))}
      </div>
    </div>
  );
};

