/**
 * Reusable placeholder page for modules not yet implemented.
 * Shows module name, description, planned features, and phase target.
 */
import React from 'react';
import { Clock, ArrowRight } from 'lucide-react';

export default function PlaceholderPage({ title, description, Icon, plannedFeatures = [], phase = 'Phase 2' }) {
  return (
    <div className="max-w-2xl mx-auto py-12 px-4">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        {/* Header band */}
        <div className="h-1.5 bg-gradient-to-r from-blue-600 via-indigo-500 to-teal-500" />
        <div className="p-8 text-center">
          {/* Icon */}
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-blue-50 text-blue-600 mb-5">
            {Icon && <Icon size={28} />}
          </div>

          {/* Title + badge */}
          <div className="flex items-center justify-center gap-2 mb-2">
            <h2 className="text-xl font-bold text-slate-900">{title}</h2>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 text-amber-700 text-[10px] font-bold">
              <Clock size={9} />
              {phase}
            </span>
          </div>
          <p className="text-sm text-slate-500 max-w-md mx-auto leading-relaxed">{description}</p>

          {/* Planned features */}
          {plannedFeatures.length > 0 && (
            <div className="mt-8 text-left">
              <p className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-3">Planned Capabilities</p>
              <ul className="space-y-2">
                {plannedFeatures.map((f, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-slate-600">
                    <ArrowRight size={14} className="text-blue-500 mt-0.5 shrink-0" />
                    <span>{f}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p className="mt-8 text-xs text-slate-400">
            This module will be implemented in a future phase. Existing dashboard pages remain fully functional.
          </p>
        </div>
      </div>
    </div>
  );
}
