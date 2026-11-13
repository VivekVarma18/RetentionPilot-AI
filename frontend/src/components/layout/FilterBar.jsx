import React from 'react';
import { Filter, RotateCcw } from 'lucide-react';

export default function FilterBar({
  filters,
  filterOptions,
  onFilterChange,
  onResetFilters,
  totalMatching
}) {
  const isFiltered = Boolean(
    filters.industry !== 'All' ||
    filters.plan_tier !== 'All' ||
    filters.risk_category !== 'All' ||
    filters.value_tier !== 'All'
  );

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs mb-6 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
      {/* Label and Icon */}
      <div className="flex items-center gap-2 text-slate-800 text-xs font-bold uppercase tracking-wider shrink-0">
        <div className="w-7 h-7 rounded-md bg-blue-50 text-blue-600 flex items-center justify-center">
          <Filter size={15} />
        </div>
        <span>Global Slicers</span>
      </div>

      {/* Select Controls Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 flex-1 max-w-4xl">
        {/* Industry */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Industry</label>
          <select
            value={filters.industry || 'All'}
            onChange={(e) => onFilterChange('industry', e.target.value)}
            className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          >
            <option value="All">All Industries</option>
            {(filterOptions?.industries || []).map((ind) => (
              <option key={ind} value={ind}>
                {ind.charAt(0).toUpperCase() + ind.slice(1)}
              </option>
            ))}
          </select>
        </div>

        {/* Plan Tier */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Plan Tier</label>
          <select
            value={filters.plan_tier || 'All'}
            onChange={(e) => onFilterChange('plan_tier', e.target.value)}
            className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          >
            <option value="All">All Plan Tiers</option>
            {(filterOptions?.plan_tiers || []).map((tier) => (
              <option key={tier} value={tier}>
                {tier.charAt(0).toUpperCase() + tier.slice(1)}
              </option>
            ))}
          </select>
        </div>

        {/* Risk Category */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Risk Category</label>
          <select
            value={filters.risk_category || 'All'}
            onChange={(e) => onFilterChange('risk_category', e.target.value)}
            className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          >
            <option value="All">All Risk Categories</option>
            <option value="High">High Risk (≥60%)</option>
            <option value="Medium">Medium Risk (30-60%)</option>
            <option value="Low">Low Risk (&lt;30%)</option>
          </select>
        </div>

        {/* Value Tier */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Value Tier</label>
          <select
            value={filters.value_tier || 'All'}
            onChange={(e) => onFilterChange('value_tier', e.target.value)}
            className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          >
            <option value="All">All Value Tiers</option>
            <option value="High">High Value (Top 25%)</option>
            <option value="Medium">Medium Value</option>
            <option value="Low">Low Value</option>
          </select>
        </div>
      </div>

      {/* Reset & Status */}
      <div className="flex items-center gap-2 shrink-0">
        {totalMatching !== undefined && (
          <span className="text-xs text-slate-500 font-medium hidden lg:inline">
            Showing <strong className="text-slate-800">{totalMatching.toLocaleString()}</strong> accounts
          </span>
        )}

        {isFiltered && (
          <button
            onClick={onResetFilters}
            className="flex items-center gap-1.5 text-xs text-blue-600 hover:text-blue-800 bg-blue-50 hover:bg-blue-100 font-semibold px-2.5 py-1.5 rounded-lg transition-colors cursor-pointer"
          >
            <RotateCcw size={12} />
            <span>Reset</span>
          </button>
        )}
      </div>
    </div>
  );
}
