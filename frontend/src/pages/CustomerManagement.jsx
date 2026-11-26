import React, { useState, useEffect, useCallback } from 'react';
import {
  Users,
  AlertTriangle,
  Crown,
  Activity,
  Search,
  Filter,
  RotateCcw,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ChevronLeft,
  ChevronRight,
  Eye,
  X,
  AlertCircle,
  Loader2,
  Building2,
} from 'lucide-react';
import KPICard from '../components/common/KPICard';
import CustomerProfileDrawer from '../components/customers/CustomerProfileDrawer';
import api from '../services/api';

const PALETTE = {
  navy: '#0F172A',
  royal: '#1E3A8A',
  blue: '#3B82F6',
  teal: '#10B981',
  amber: '#F59E0B',
  red: '#EF4444',
};

function RiskBadge({ risk }) {
  const cls =
    risk === 'High'
      ? 'bg-red-50 text-red-700 border-red-200'
      : risk === 'Medium'
        ? 'bg-amber-50 text-amber-700 border-amber-200'
        : 'bg-emerald-50 text-emerald-700 border-emerald-200';
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold border ${cls}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${risk === 'High' ? 'bg-red-500' : risk === 'Medium' ? 'bg-amber-500' : 'bg-emerald-500'}`} />
      {risk}
    </span>
  );
}

function ValueBadge({ tier }) {
  const cls =
    tier === 'High'
      ? 'bg-blue-50 text-blue-700 border-blue-200'
      : tier === 'Medium'
        ? 'bg-slate-100 text-slate-700 border-slate-200'
        : 'bg-slate-50 text-slate-500 border-slate-200';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border ${cls}`}>
      {tier}
    </span>
  );
}

function PriorityBadge({ group }) {
  const short = group?.split(' - ')[0] || group;
  const isP1 = short === 'Priority 1';
  const isP2 = short === 'Priority 2';
  const cls = isP1
    ? 'bg-red-100 text-red-800 border-red-200'
    : isP2
      ? 'bg-amber-50 text-amber-800 border-amber-200'
      : 'bg-emerald-50 text-emerald-800 border-emerald-200';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold border whitespace-nowrap ${cls}`}>
      {short}
    </span>
  );
}

function SortHeader({ label, field, sortBy, sortOrder, onSort, align = 'left' }) {
  const active = sortBy === field;
  return (
    <th
      onClick={() => onSort(field)}
      className={`px-2 py-3 text-[10px] font-bold uppercase tracking-wider text-slate-300 cursor-pointer select-none hover:text-white transition-colors whitespace-nowrap ${
        align === 'right' ? 'text-right' : 'text-left'
      }`}
    >
      <span className={`inline-flex items-center gap-1 ${align === 'right' ? 'justify-end' : ''}`}>
        <span>{label}</span>
        {active ? (
          sortOrder === 'asc' ? <ArrowUp size={12} className="text-blue-400" /> : <ArrowDown size={12} className="text-blue-400" />
        ) : (
          <ArrowUpDown size={11} className="text-slate-500" />
        )}
      </span>
    </th>
  );
}

export default function CustomerManagement({ filterOptions: globalFilterOptions, onCreateTask }) {
  // Filter + search + sort + pagination state
  const [filters, setFilters] = useState({
    industry: 'All',
    plan_tier: 'All',
    risk_category: 'All',
    value_tier: 'All',
    priority_group: 'All',
  });
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [sortBy, setSortBy] = useState('organization_id');
  const [sortOrder, setSortOrder] = useState('asc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  // Server data state
  const [directoryData, setDirectoryData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Selected customer profile drawer state
  const [selectedOrgId, setSelectedOrgId] = useState(null);
  const [profileData, setProfileData] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState(null);

  // Debounce search input (250ms)
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const fetchCustomers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getCustomers({
        industry: filters.industry,
        plan_tier: filters.plan_tier,
        risk_category: filters.risk_category,
        value_tier: filters.value_tier,
        priority_group: filters.priority_group,
        search: debouncedSearch,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: pageSize,
      });
      setDirectoryData(res);
    } catch (err) {
      setError(err.message || 'Failed to load customer directory from backend.');
    } finally {
      setLoading(false);
    }
  }, [filters, debouncedSearch, sortBy, sortOrder, page, pageSize]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) fetchCustomers();
    });
    return () => { active = false; };
  }, [fetchCustomers]);

  const loadCustomerProfile = useCallback(async (orgId) => {
    setSelectedOrgId(orgId);
    setProfileData(null);
    setProfileError(null);
    setProfileLoading(true);
    try {
      const detail = await api.getCustomerDetail(orgId);
      setProfileData(detail);
    } catch (err) {
      setProfileError(err.message || `Failed to load profile for Organization #${orgId}.`);
    } finally {
      setProfileLoading(false);
    }
  }, []);

  const handleFilterChange = (key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPage(1);
  };

  const handleReset = () => {
    setFilters({
      industry: 'All',
      plan_tier: 'All',
      risk_category: 'All',
      value_tier: 'All',
      priority_group: 'All',
    });
    setSearchInput('');
    setDebouncedSearch('');
    setSortBy('organization_id');
    setSortOrder('asc');
    setPage(1);
  };

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortOrder(
        field === 'predicted_churn_probability' || field === 'historical_paid_revenue' ? 'desc' : 'asc'
      );
    }
    setPage(1);
  };

  const isFiltered = Boolean(
    filters.industry !== 'All' ||
    filters.plan_tier !== 'All' ||
    filters.risk_category !== 'All' ||
    filters.value_tier !== 'All' ||
    filters.priority_group !== 'All' ||
    debouncedSearch !== ''
  );

  const opts = directoryData?.filter_options || globalFilterOptions || {};
  const kpis = directoryData?.kpis;
  const items = directoryData?.items || [];
  const total = directoryData?.total ?? 0;
  const totalPages = directoryData?.total_pages ?? 0;

  const startIdx = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const endIdx = Math.min(total, page * pageSize);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200">
              Customer Intelligence Directory
            </span>
            <span className="text-xs text-slate-400">· Snapshot: 30 September 2025</span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">Customer Management</h1>
          <p className="text-sm text-slate-500 mt-1">
            Browse, search, filter, sort, and inspect all SaaS customer organizations with historical billing and model risk telemetry.
          </p>
        </div>

        <div className="flex items-center gap-2 self-start sm:self-center">
          <div className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 shadow-xs text-xs font-semibold text-slate-700 flex items-center gap-2">
            <Building2 size={15} className="text-blue-600" />
            <span>{(total || 0).toLocaleString()} Matching Accounts</span>
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          title="Total Customers"
          value={kpis ? kpis.total_customers.toLocaleString() : '—'}
          subtext={isFiltered ? 'Matching active filters' : 'Canonical monitored cohort'}
          color={PALETTE.royal}
          icon={Users}
        />
        <KPICard
          title="High-Risk Customers"
          value={kpis ? kpis.high_risk_customers.toLocaleString() : '—'}
          badgeText={kpis ? kpis.high_risk_pct : undefined}
          badgeColor={PALETTE.red}
          subtext="Predicted churn probability ≥ 60%"
          color={PALETTE.red}
          icon={AlertTriangle}
        />
        <KPICard
          title="Priority 1 Customers"
          value={kpis ? kpis.priority1_customers.toLocaleString() : '—'}
          badgeText={kpis ? kpis.priority1_pct : undefined}
          badgeColor={PALETTE.amber}
          subtext="High Risk + High Value (≥ $13,196)"
          color={PALETTE.amber}
          icon={Crown}
        />
        <KPICard
          title="Avg Predicted Churn Prob"
          value={kpis ? kpis.average_churn_probability_pct : '—'}
          subtext={kpis ? `Historical paid rev: ${kpis.historical_paid_revenue_formatted}` : 'Gradient Boosting estimate'}
          color={PALETTE.blue}
          icon={Activity}
        />
      </div>

      {/* Search & Multi-Filter Control Panel */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-slate-800 text-xs font-bold uppercase tracking-wider">
            <div className="w-7 h-7 rounded-md bg-blue-50 text-blue-600 flex items-center justify-center">
              <Filter size={15} />
            </div>
            <span>Directory Search & Filters</span>
          </div>

          <div className="flex items-center gap-2 flex-1 max-w-md">
            <div className="relative flex-1">
              <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search Org ID (e.g. 409), industry, plan, country..."
                aria-label="Search organizations"
                className="w-full pl-9 pr-8 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-800 placeholder-slate-400 focus:outline-hidden focus:ring-2 focus:ring-blue-500/30 focus:border-blue-500"
              />
              {searchInput && (
                <button
                  onClick={() => { setSearchInput(''); setDebouncedSearch(''); setPage(1); }}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label="Clear search"
                >
                  <X size={14} />
                </button>
              )}
            </div>

            {isFiltered && (
              <button
                onClick={handleReset}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 transition-colors shrink-0"
              >
                <RotateCcw size={13} />
                <span>Reset</span>
              </button>
            )}
          </div>
        </div>

        {/* 5 Filter Dropdowns */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 pt-1 border-t border-slate-100">
          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Industry</label>
            <select
              value={filters.industry}
              onChange={(e) => handleFilterChange('industry', e.target.value)}
              aria-label="Filter by Industry"
              className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="All">All Industries</option>
              {(opts.industries || []).map((ind) => (
                <option key={ind} value={ind}>
                  {ind.charAt(0).toUpperCase() + ind.slice(1)}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Subscription Plan</label>
            <select
              value={filters.plan_tier}
              onChange={(e) => handleFilterChange('plan_tier', e.target.value)}
              aria-label="Filter by Subscription Plan"
              className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="All">All Plans</option>
              {(opts.plan_tiers || []).map((tier) => (
                <option key={tier} value={tier}>
                  {tier.charAt(0).toUpperCase() + tier.slice(1)}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Churn Risk</label>
            <select
              value={filters.risk_category}
              onChange={(e) => handleFilterChange('risk_category', e.target.value)}
              aria-label="Filter by Churn Risk"
              className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="All">All Risk Categories</option>
              <option value="High">High Risk (≥60%)</option>
              <option value="Medium">Medium Risk (30–60%)</option>
              <option value="Low">Low Risk (&lt;30%)</option>
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Value Tier</label>
            <select
              value={filters.value_tier}
              onChange={(e) => handleFilterChange('value_tier', e.target.value)}
              aria-label="Filter by Value Tier"
              className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="All">All Value Tiers</option>
              <option value="High">High Value (≥$13,196)</option>
              <option value="Medium">Medium Value</option>
              <option value="Low">Low Value</option>
            </select>
          </div>

          <div className="col-span-2 sm:col-span-1">
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Priority Group</label>
            <select
              value={filters.priority_group}
              onChange={(e) => handleFilterChange('priority_group', e.target.value)}
              aria-label="Filter by Priority Group"
              className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="All">All Priority Groups</option>
              <option value="Priority 1">Priority 1 (High Risk, High Value)</option>
              <option value="Priority 2">Priority 2 (Review)</option>
              <option value="Priority 3">Priority 3 (Standard)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Customer Directory Table Card */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        {/* Table Toolbar */}
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-slate-900">SaaS Customer Organizations</h2>
            <p className="text-xs text-slate-500">
              Click any row to open the full customer profile drawer. Historical paid revenue is strictly separated from future CLV.
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-600 shrink-0">
            <span>Rows per page:</span>
            <select
              value={pageSize}
              onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
              aria-label="Rows per page"
              className="bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-xs font-semibold text-slate-800"
            >
              <option value={10}>10</option>
              <option value={25}>25</option>
              <option value={50}>50</option>
            </select>
          </div>
        </div>

        {/* Error State */}
        {error && (
          <div className="p-6">
            <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                <AlertCircle size={20} className="text-red-600 shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-sm font-bold text-red-900">Unable to load customer directory</h3>
                  <p className="text-xs text-red-700 mt-0.5">{error}</p>
                </div>
              </div>
              <button
                onClick={fetchCustomers}
                className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold shrink-0"
              >
                Retry
              </button>
            </div>
          </div>
        )}

        {/* Loading State (initial or refreshing) */}
        {!error && loading && items.length === 0 && (
          <div className="py-20 flex flex-col items-center justify-center text-slate-500">
            <Loader2 size={28} className="animate-spin text-blue-600 mb-3" />
            <p className="text-sm font-medium">Loading canonical customer cohort...</p>
          </div>
        )}

        {/* Empty State */}
        {!error && !loading && items.length === 0 && (
          <div className="py-16 px-6 text-center">
            <div className="w-12 h-12 rounded-xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
              <Users size={22} />
            </div>
            <h3 className="text-sm font-bold text-slate-800">No matching customer organizations</h3>
            <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
              No accounts matched your current search query or filter combination. Try broadening or resetting your filters.
            </p>
            {isFiltered && (
              <button
                onClick={handleReset}
                className="mt-4 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold transition-colors"
              >
                <RotateCcw size={13} />
                <span>Reset All Filters</span>
              </button>
            )}
          </div>
        )}

        {/* Data Table */}
        {!error && items.length > 0 && (
          <div className={`relative overflow-x-auto ${loading ? 'opacity-60 pointer-events-none' : ''}`}>
            <table className="w-full text-left border-collapse">
              <thead className="bg-[#0F172A]">
                <tr>
                  <SortHeader label="Org ID" field="organization_id" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Industry" field="industry" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Plan" field="plan_tier" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Tenure" field="customer_tenure_days" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} align="right" />
                  <SortHeader label="Sub Age" field="subscription_age_days" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} align="right" />
                  <SortHeader label="Users" field="total_users" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} align="right" />
                  <SortHeader label="Engagement" field="active_user_ratio" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} align="right" />
                  <SortHeader label="Hist. Paid Rev" field="historical_paid_revenue" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} align="right" />
                  <SortHeader label="Churn Prob" field="predicted_churn_probability" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} align="right" />
                  <SortHeader label="Risk" field="risk_category" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Value" field="value_tier" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Priority" field="priority_group" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <th className="px-2 py-3 text-[10px] font-bold uppercase tracking-wider text-slate-300 text-center">Profile</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {items.map((row) => {
                  const probColor =
                    row.risk_category === 'High'
                      ? 'text-red-600'
                      : row.risk_category === 'Medium'
                        ? 'text-amber-600'
                        : 'text-emerald-600';
                  return (
                    <tr
                      key={row.organization_id}
                      onClick={() => loadCustomerProfile(row.organization_id)}
                      className="hover:bg-blue-50/50 cursor-pointer transition-colors"
                    >
                      <td className="px-2 py-2.5 font-mono font-bold text-slate-900 whitespace-nowrap">
                        #{row.organization_id}
                      </td>
                      <td className="px-2 py-2.5 whitespace-nowrap">
                        <div className="font-semibold text-slate-800">{row.industry}</div>
                        <div className="text-[10px] text-slate-400">{row.country} · {row.employee_band}</div>
                      </td>
                      <td className="px-2 py-2.5 whitespace-nowrap">
                        <span className="inline-block px-1.5 py-0.5 rounded-md bg-slate-100 text-slate-700 font-semibold text-[11px]">
                          {row.plan_tier}
                        </span>
                        {row.plan_name && (
                          <div className="text-[10px] text-slate-400 mt-0.5 truncate max-w-[95px]" title={row.plan_name}>
                            {row.plan_name}
                          </div>
                        )}
                      </td>
                      <td className="px-2 py-2.5 text-right font-medium text-slate-700 whitespace-nowrap">
                        {row.customer_tenure_days}d
                      </td>
                      <td className="px-2 py-2.5 text-right font-medium text-slate-700 whitespace-nowrap">
                        {row.subscription_age_days}d
                      </td>
                      <td className="px-2 py-2.5 text-right whitespace-nowrap">
                        <div className="font-semibold text-slate-800">{row.total_users ?? '—'}</div>
                        {row.active_users !== null && (
                          <div className="text-[10px] text-slate-400">{row.active_users} act</div>
                        )}
                      </td>
                      <td className="px-2 py-2.5 text-right whitespace-nowrap">
                        <div className="font-semibold text-slate-800">{row.active_user_ratio_pct}</div>
                        {row.usage_events_90d !== null && (
                          <div className="text-[10px] text-slate-400">{row.usage_events_90d} ev</div>
                        )}
                      </td>
                      <td className="px-2 py-2.5 text-right font-bold text-slate-900 whitespace-nowrap">
                        {row.historical_paid_revenue_formatted}
                      </td>
                      <td className={`px-2 py-2.5 text-right font-bold whitespace-nowrap ${probColor}`}>
                        {row.churn_probability_pct}
                      </td>
                      <td className="px-2 py-2.5 whitespace-nowrap">
                        <RiskBadge risk={row.risk_category} />
                      </td>
                      <td className="px-2 py-2.5 whitespace-nowrap">
                        <ValueBadge tier={row.value_tier} />
                      </td>
                      <td className="px-2 py-2.5 whitespace-nowrap">
                        <PriorityBadge group={row.priority_group} />
                      </td>
                      <td className="px-2 py-2.5 text-center whitespace-nowrap">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            loadCustomerProfile(row.organization_id);
                          }}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-blue-50 hover:bg-blue-600 text-blue-700 hover:text-white text-[11px] font-semibold transition-colors"
                          aria-label={`Inspect Organization #${row.organization_id}`}
                        >
                          <Eye size={12} />
                          <span>View</span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Footer */}
        {!error && total > 0 && (
          <div className="px-5 py-3.5 border-t border-slate-200 bg-slate-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-slate-600">
            <div>
              Showing <strong className="text-slate-900">{startIdx.toLocaleString()}</strong> to{' '}
              <strong className="text-slate-900">{endIdx.toLocaleString()}</strong> of{' '}
              <strong className="text-slate-900">{total.toLocaleString()}</strong> organizations
            </div>

            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1 || loading}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 font-semibold hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <ChevronLeft size={14} />
                <span>Prev</span>
              </button>

              <span className="px-3 py-1.5 font-semibold text-slate-700">
                Page {page} of {totalPages}
              </span>

              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages || loading}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 font-semibold hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <span>Next</span>
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Customer Detail Profile Drawer */}
      <CustomerProfileDrawer
        organizationId={selectedOrgId}
        profile={profileData}
        loading={profileLoading}
        error={profileError}
        onClose={() => setSelectedOrgId(null)}
        onRetry={() => selectedOrgId && loadCustomerProfile(selectedOrgId)}
        onCreateTask={onCreateTask}
      />
    </div>
  );
}
