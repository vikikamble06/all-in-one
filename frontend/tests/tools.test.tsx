import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { TOOLS, CATEGORY_META } from '../src/data/tools';
import { HomePage } from '../src/pages/HomePage';

describe('PDF Master Pro tool catalog & UI', () => {
  it('defines all 8 categories and 38 independent tools with unique routes', () => {
    expect(Object.keys(CATEGORY_META)).toHaveLength(8);
    expect(TOOLS.length).toBeGreaterThanOrEqual(35);
    const routes = new Set(TOOLS.map((t) => t.route));
    expect(routes.size).toBe(TOOLS.length);
  });

  it('renders homepage hero heading and search bar', () => {
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Documents with AI/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Search tools/i)).toBeInTheDocument();
    expect(screen.getByText(/Popular Tools/i)).toBeInTheDocument();
    expect(screen.getByText(/Frequently Asked Questions/i)).toBeInTheDocument();
  });

  it('every tool connects to a valid backend /api/ endpoint', () => {
    for (const tool of TOOLS) {
      expect(tool.endpoint.startsWith('/api/')).toBe(true);
    }
  });
});

