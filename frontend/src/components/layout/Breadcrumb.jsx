/**
 * Breadcrumb component — shows current location in the app.
 */
import React from 'react';
import { ChevronRight } from 'lucide-react';

export default function Breadcrumb({ items = [] }) {
  if (!items.length) return null;
  return (
    <nav className="flex items-center gap-1 text-xs text-slate-500 mb-4" aria-label="Breadcrumb">
      {items.map((item, i) => (
        <React.Fragment key={i}>
          {i > 0 && <ChevronRight size={12} className="text-slate-300 shrink-0" />}
          <span className={i === items.length - 1 ? 'text-slate-800 font-semibold' : 'text-slate-400'}>
            {item}
          </span>
        </React.Fragment>
      ))}
    </nav>
  );
}
