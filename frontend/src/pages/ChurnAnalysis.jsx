import React, { useState, useMemo, useEffect, useCallback } from 'react';
import { 
  TrendingDown, 
  CheckCircle2, 
  AlertTriangle, 
  Clock, 
  Search, 
  ArrowUpDown, 
  ArrowUp, 
  ArrowDown, 
  ChevronLeft, 
  ChevronRight, 
  AlertCircle, 
  Sparkles, 
  Filter, 
  RotateCcw
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
  ReferenceLine
} from 'recharts';
import KPICard from '../components/common/KPICard';
import ChartCard from '../components/common/ChartCard';
import api from '../services/api';

/**
 * Custom Tooltip for Breakdown Charts
 */
function BreakdownTooltip({ active, payload }) {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-[#0F172A] text-white p-3 rounded-lg shadow-xl border border-slate-700 text-xs">
        <div className="flex items-center gap-2 mb-1.5">
          <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: data.color || '#3B82F6' }} />
          <span className="font-bold text-sm">{data.category}</span>
        </div>
        <p className="text-slate-300">
          Observed Churn Rate: <span className="font-bold text-red-400">{data.churn_rate_pct}%</span>
        </p>
        <p className="text-slate-300">
          Churned Accounts: <span className="font-bold text-white">{data.churned.toLocaleString()}</span> of {data.total.toLocaleString()}
        </p>
        <p className="text-slate-300">
          Retained Accounts: <span className="font-bold text-emerald-400">{data.retained.toLocaleString()}</span>
        </p>
      </div>
    );
  }
  return null;
}

export default function ChurnAnalysis({ filterOptions }) {
  const [filters, setFilters] = useState({
    industry: 'All',
    plan_tier: 'All',
    employee_band: 'All',
    risk_category: 'All'
  });

  const [churnData, setChurnData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Table state: search, filter status, sort, pagination
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('All'); // 'All', 'Churned', 'Retained'
  const [sortField, setSortField] = useState('predicted_churn_probability');
  const [sortAscending, setSortAscending] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 10;

  const fetchChurn = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getChurnSummary(filters);
      setChurnData(data);
      setError(null);
    } catch (err) {
      console.error('Fetch churn summary error:', err);
      setError(`Failed to retrieve churn analysis: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) fetchChurn();
    });
    return () => { active = false; };
  }, [fetchChurn]);

  const handleFilterChange = (key, value) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  };

  const handleResetFilters = () => {
    setFilters({
      industry: 'All',
      plan_tier: 'All',
      employee_band: 'All',
      risk_category: 'All'
    });
  };

  const kpis = churnData?.kpis;
  const rawCustomers = churnData?.customers;

  // Filter & sort investigation customers
  const filteredAndSortedCustomers = useMemo(() => {
    let result = Array.isArray(rawCustomers) ? [...rawCustomers] : [];

    // 1. Status Filter (All, Churned Only, Retained Only)
    if (statusFilter === 'Churned') {
      result = result.filter(c => c.actual_churn === 1);
    } else if (statusFilter === 'Retained') {
      result = result.filter(c => c.actual_churn === 0);
    }

    // 2. Search Filter (Customer ID, Industry, Plan Tier, Country)
    if (searchTerm.trim()) {
      const q = searchTerm.trim().toLowerCase();
      result = result.filter(cust => 
        String(cust.organization_id).includes(q) ||
        cust.industry.toLowerCase().includes(q) ||
        cust.plan_tier.toLowerCase().includes(q) ||
        cust.country.toLowerCase().includes(q)
      );
    }

    // 3. Sort
    result.sort((a, b) => {
      let valA = a[sortField];
      let valB = b[sortField];

      if (typeof valA === 'string') {
        const cmp = valA.localeCompare(valB);
        return sortAscending ? cmp : -cmp;
      }

      if (valA < valB) return sortAscending ? -1 : 1;
      if (valA > valB) return sortAscending ? 1 : -1;
      return 0;
    });

    return result;
  }, [rawCustomers, statusFilter, searchTerm, sortField, sortAscending]);

  // Pagination calculation
  const totalItems = filteredAndSortedCustomers.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  const paginatedCustomers = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredAndSortedCustomers.slice(start, start + pageSize);
  }, [filteredAndSortedCustomers, currentPage, pageSize]);

  if (currentPage > totalPages && totalPages > 0) {
    setCurrentPage(totalPages);
  }

  const handleSort = (field) => {
    if (sortField === field) {
      setSortAscending(!sortAscending);
    } else {
      setSortField(field);
      setSortAscending(false);
    }
    setCurrentPage(1);
  };

  const renderSortIcon = (field) => {
    if (sortField !== field) {
      return <ArrowUpDown size={12} className="text-slate-400 opacity-60 inline ml-1" />;
    }
    return sortAscending ? (
      <ArrowUp size={12} className="text-sky-400 inline ml-1" />
    ) : (
      <ArrowDown size={12} className="text-sky-400 inline ml-1" />
    );
  };

  const isFiltered = Boolean(
    filters.industry !== 'All' ||
    filters.plan_tier !== 'All' ||
    filters.employee_band !== 'All' ||
    filters.risk_category !== 'All'
  );

  return (
    <div className="space-y-6">
      {/* 1. Global Slicers Filter Bar */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="flex items-center gap-2 text-slate-800 text-xs font-bold uppercase tracking-wider shrink-0">
          <div className="w-7 h-7 rounded-md bg-blue-50 text-blue-600 flex items-center justify-center">
            <Filter size={15} />
          </div>
          <span>Cohort Filters</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 flex-1 max-w-4xl">
          {/* Industry */}
          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Industry</label>
            <select
              value={filters.industry || 'All'}
              onChange={(e) => handleFilterChange('industry', e.target.value)}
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
              onChange={(e) => handleFilterChange('plan_tier', e.target.value)}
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

          {/* Employee Band */}
          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Company Size</label>
            <select
              value={filters.employee_band || 'All'}
              onChange={(e) => handleFilterChange('employee_band', e.target.value)}
              className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="All">All Company Sizes</option>
              <option value="1-10">1–10 employees</option>
              <option value="11-50">11–50 employees</option>
              <option value="51-200">51–200 employees</option>
              <option value="201-1000">201–1,000 employees</option>
              <option value="1000+">&gt; 1,000 employees (1,001+)</option>
            </select>
          </div>

          {/* Risk Category */}
          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Model Risk Tier</label>
            <select
              value={filters.risk_category || 'All'}
              onChange={(e) => handleFilterChange('risk_category', e.target.value)}
              className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="All">All Risk Tiers</option>
              <option value="High">High Risk (≥60%)</option>
              <option value="Medium">Medium Risk (30-60%)</option>
              <option value="Low">Low Risk (&lt;30%)</option>
            </select>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {kpis?.total_customers !== undefined && (
            <span className="text-xs text-slate-500 font-medium hidden lg:inline">
              Showing <strong className="text-slate-800">{kpis.total_customers.toLocaleString()}</strong> accounts
            </span>
          )}

          {isFiltered && (
            <button
              onClick={handleResetFilters}
              className="flex items-center gap-1.5 text-xs text-blue-600 hover:text-blue-800 bg-blue-50 hover:bg-blue-100 font-semibold px-2.5 py-1.5 rounded-lg transition-colors cursor-pointer"
            >
              <RotateCcw size={12} />
              <span>Reset</span>
            </button>
          )}
        </div>
      </div>

      {/* Error Notice */}
      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <AlertCircle size={20} className="text-red-600 shrink-0" />
            <div className="text-xs">
              <p className="font-bold">Backend Communication Notice</p>
              <p className="mt-0.5 text-red-700">{error}</p>
            </div>
          </div>
          <button
            onClick={fetchChurn}
            className="text-xs font-semibold px-3 py-1.5 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      {/* 2. Four Churn KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title="Observed Churn Rate"
          value={loading ? '...' : (kpis ? kpis.observed_churn_pct : '20.13%')}
          subtext={kpis ? `${kpis.churned_customers.toLocaleString()} of ${kpis.total_customers.toLocaleString()} cohort baseline` : '386 of 1,918 churned'}
          color="#EF4444"
          badgeText="Ground Truth"
          badgeColor="#EF4444"
          icon={TrendingDown}
        />
        <KPICard
          title="Churned Customers"
          value={loading ? '...' : (kpis ? kpis.churned_customers.toLocaleString() : '386')}
          subtext="Accounts lost in 90-day window"
          color="#EF4444"
          icon={AlertTriangle}
        />
        <KPICard
          title="Retained Customers"
          value={loading ? '...' : (kpis ? kpis.retained_customers.toLocaleString() : '1,532')}
          subtext="Active retained accounts"
          color="#10B981"
          icon={CheckCircle2}
        />
        <KPICard
          title="Average Customer Tenure"
          value={loading ? '...' : (kpis ? kpis.average_customer_tenure_formatted : '515 days')}
          subtext="Mean active lifetime (~17.2 mo)"
          color="#1E3A8A"
          icon={Clock}
        />
      </div>

      {/* 3. Analytical Breakdown Charts (Recharts) */}
      {/* Row 1: Industry Breakdown & Plan Tier Breakdown */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Chart 1: Churn Rate by Industry */}
        <ChartCard
          title="Observed Churn Rate by Industry"
          subtitle="Cohort churn rate % across 10 business sectors"
          badge="Horizontal Bar"
          height="h-72"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading industry breakdown...
            </div>
          ) : (churnData?.by_industry && churnData.by_industry.length > 0) ? (
            <div style={{ width: '100%', height: 230, minHeight: 230 }}>
              <ResponsiveContainer width="100%" height={230} initialDimension={{ width: 550, height: 230 }}>
                <BarChart
                  data={churnData.by_industry}
                  layout="vertical"
                  margin={{ top: 5, right: 35, left: 15, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E2E8F0" />
                  <XAxis 
                    type="number" 
                    unit="%" 
                    tick={{ fontSize: 10, fill: '#64748B' }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                    domain={[0, 35]}
                  />
                  <YAxis 
                    type="category" 
                    dataKey="category" 
                    tick={{ fontSize: 10, fill: '#1E293B', fontWeight: 600 }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                    width={85}
                  />
                  <Tooltip content={<BreakdownTooltip />} />
                  <ReferenceLine x={20.13} stroke="#94A3B8" strokeDasharray="3 3" label={{ value: 'Avg 20.1%', fontSize: 9, fill: '#64748B', position: 'top' }} />
                  <Bar dataKey="churn_rate_pct" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                    {churnData.by_industry.map((entry, index) => (
                      <Cell key={`ind-cell-${index}`} fill={entry.color || '#3B82F6'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data for selected filters</div>
          )}
        </ChartCard>

        {/* Chart 2: Churn Rate by Plan Tier */}
        <ChartCard
          title="Observed Churn Rate by Plan Tier"
          subtitle="Vulnerability comparison from Free to Enterprise"
          badge="Column"
          height="h-72"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading plan breakdown...
            </div>
          ) : (churnData?.by_plan_tier && churnData.by_plan_tier.length > 0) ? (
            <div style={{ width: '100%', height: 230, minHeight: 230 }}>
              <ResponsiveContainer width="100%" height={230} initialDimension={{ width: 550, height: 230 }}>
                <BarChart
                  data={churnData.by_plan_tier}
                  margin={{ top: 15, right: 25, left: 10, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                  <XAxis 
                    dataKey="category" 
                    tick={{ fontSize: 11, fill: '#1E293B', fontWeight: 600 }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                  />
                  <YAxis 
                    unit="%" 
                    tick={{ fontSize: 10, fill: '#64748B' }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                    domain={[0, 30]}
                  />
                  <Tooltip content={<BreakdownTooltip />} />
                  <ReferenceLine y={20.13} stroke="#94A3B8" strokeDasharray="3 3" label={{ value: 'Avg 20.1%', fontSize: 9, fill: '#64748B', position: 'right' }} />
                  <Bar dataKey="churn_rate_pct" radius={[4, 4, 0, 0]} barSize={45} isAnimationActive={false}>
                    {churnData.by_plan_tier.map((entry, index) => (
                      <Cell key={`plan-cell-${index}`} fill={entry.color || '#3B82F6'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data for selected filters</div>
          )}
        </ChartCard>
      </div>

      {/* Row 2: Three Breakdown Charts (Subscription Age, Engagement, Employee Band) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Chart 3: Subscription Age Band */}
        <ChartCard
          title="Churn by Subscription Age"
          subtitle="Early tenure vulnerability (<3mo vs mature)"
          badge="Column"
          height="h-68"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading tenure data...
            </div>
          ) : (churnData?.by_subscription_age && churnData.by_subscription_age.length > 0) ? (
            <div style={{ width: '100%', height: 210, minHeight: 210 }}>
              <ResponsiveContainer width="100%" height={210} initialDimension={{ width: 350, height: 210 }}>
                <BarChart
                  data={churnData.by_subscription_age}
                  margin={{ top: 15, right: 15, left: 5, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                  <XAxis 
                    dataKey="category" 
                    tick={{ fontSize: 10, fill: '#1E293B', fontWeight: 600 }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                  />
                  <YAxis 
                    unit="%" 
                    tick={{ fontSize: 10, fill: '#64748B' }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                    domain={[0, 45]}
                  />
                  <Tooltip content={<BreakdownTooltip />} />
                  <Bar dataKey="churn_rate_pct" radius={[4, 4, 0, 0]} barSize={36} isAnimationActive={false}>
                    {churnData.by_subscription_age.map((entry, index) => (
                      <Cell key={`age-cell-${index}`} fill={entry.color || '#3B82F6'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data</div>
          )}
        </ChartCard>

        {/* Chart 4: Customer Engagement Band */}
        <ChartCard
          title="Churn by Engagement Tier"
          subtitle="Active user ratio impact on retention"
          badge="Column"
          height="h-68"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading engagement data...
            </div>
          ) : (churnData?.by_engagement && churnData.by_engagement.length > 0) ? (
            <div style={{ width: '100%', height: 210, minHeight: 210 }}>
              <ResponsiveContainer width="100%" height={210} initialDimension={{ width: 350, height: 210 }}>
                <BarChart
                  data={churnData.by_engagement}
                  margin={{ top: 15, right: 15, left: 5, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                  <XAxis 
                    dataKey="category" 
                    tick={{ fontSize: 10, fill: '#1E293B', fontWeight: 600 }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                  />
                  <YAxis 
                    unit="%" 
                    tick={{ fontSize: 10, fill: '#64748B' }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                    domain={[0, 40]}
                  />
                  <Tooltip content={<BreakdownTooltip />} />
                  <Bar dataKey="churn_rate_pct" radius={[4, 4, 0, 0]} barSize={38} isAnimationActive={false}>
                    {churnData.by_engagement.map((entry, index) => (
                      <Cell key={`eng-cell-${index}`} fill={entry.color || '#3B82F6'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data</div>
          )}
        </ChartCard>

        {/* Chart 5: Employee Band */}
        <ChartCard
          title="Churn by Company Size"
          subtitle="Churn distribution across employee bands"
          badge="Horizontal Bar"
          height="h-68"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading employee band data...
            </div>
          ) : (churnData?.by_employee_band && churnData.by_employee_band.length > 0) ? (
            <div style={{ width: '100%', height: 210, minHeight: 210 }}>
              <ResponsiveContainer width="100%" height={210} initialDimension={{ width: 350, height: 210 }}>
                <BarChart
                  data={churnData.by_employee_band}
                  layout="vertical"
                  margin={{ top: 5, right: 30, left: 15, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E2E8F0" />
                  <XAxis 
                    type="number" 
                    unit="%" 
                    tick={{ fontSize: 10, fill: '#64748B' }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                    domain={[0, 28]}
                  />
                  <YAxis 
                    type="category" 
                    dataKey="category" 
                    tick={{ fontSize: 10, fill: '#1E293B', fontWeight: 600 }} 
                    axisLine={{ stroke: '#CBD5E1' }}
                    width={58}
                  />
                  <Tooltip content={<BreakdownTooltip />} />
                  <Bar dataKey="churn_rate_pct" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                    {churnData.by_employee_band.map((entry, index) => (
                      <Cell key={`emp-cell-${index}`} fill={entry.color || '#3B82F6'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data</div>
          )}
        </ChartCard>
      </div>

      {/* 4. Bottom Section: Customer Churn Investigation Table (2 cols) & Executive Findings (1 col) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Customer Churn Investigation Table (2 cols) */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between">
          <div>
            {/* Table Controls */}
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-slate-100 gap-3 mb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-slate-900 tracking-tight">
                    Customer Churn Investigation
                  </h3>
                  <span className="text-[11px] font-bold px-2 py-0.5 bg-slate-100 text-slate-800 rounded-full">
                    {totalItems} {totalItems === 1 ? 'Account' : 'Accounts'}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Account-level audit of observed outcomes vs model predictions
                </p>
              </div>

              {/* Status Filter Buttons + Search */}
              <div className="flex items-center gap-2 flex-wrap">
                <div className="flex items-center bg-slate-100 p-0.5 rounded-lg text-[11px] font-semibold text-slate-600">
                  <button
                    onClick={() => { setStatusFilter('All'); setCurrentPage(1); }}
                    className={`px-2 py-1 rounded-md cursor-pointer transition-colors ${
                      statusFilter === 'All' ? 'bg-white text-slate-900 shadow-xs' : 'hover:text-slate-900'
                    }`}
                  >
                    All ({rawCustomers?.length || 0})
                  </button>
                  <button
                    onClick={() => { setStatusFilter('Churned'); setCurrentPage(1); }}
                    className={`px-2 py-1 rounded-md cursor-pointer transition-colors ${
                      statusFilter === 'Churned' ? 'bg-red-600 text-white shadow-xs' : 'hover:text-red-700'
                    }`}
                  >
                    Churned ({kpis?.churned_customers || 0})
                  </button>
                  <button
                    onClick={() => { setStatusFilter('Retained'); setCurrentPage(1); }}
                    className={`px-2 py-1 rounded-md cursor-pointer transition-colors ${
                      statusFilter === 'Retained' ? 'bg-emerald-600 text-white shadow-xs' : 'hover:text-emerald-700'
                    }`}
                  >
                    Retained ({kpis?.retained_customers || 0})
                  </button>
                </div>

                <div className="relative min-w-[180px]">
                  <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    type="text"
                    placeholder="Search ID, industry..."
                    value={searchTerm}
                    onChange={(e) => {
                      setSearchTerm(e.target.value);
                      setCurrentPage(1);
                    }}
                    className="w-full text-xs pl-7 pr-3 py-1 bg-slate-50 border border-slate-200 rounded-lg text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500 focus:bg-white"
                  />
                </div>
              </div>
            </div>

            {/* Table Component */}
            <div className="overflow-x-auto rounded-lg border border-slate-100">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#0F172A] text-white">
                  <tr>
                    <th 
                      onClick={() => handleSort('organization_id')}
                      className="py-2.5 px-3 font-semibold cursor-pointer select-none hover:bg-slate-800 transition-colors"
                    >
                      <span>Customer ID</span>
                      {renderSortIcon('organization_id')}
                    </th>
                    <th 
                      onClick={() => handleSort('industry')}
                      className="py-2.5 px-3 font-semibold cursor-pointer select-none hover:bg-slate-800 transition-colors"
                    >
                      <span>Industry</span>
                      {renderSortIcon('industry')}
                    </th>
                    <th 
                      onClick={() => handleSort('plan_tier')}
                      className="py-2.5 px-3 font-semibold cursor-pointer select-none hover:bg-slate-800 transition-colors"
                    >
                      <span>Plan Tier</span>
                      {renderSortIcon('plan_tier')}
                    </th>
                    <th 
                      onClick={() => handleSort('actual_churn')}
                      className="py-2.5 px-3 font-semibold text-center cursor-pointer select-none hover:bg-slate-800 transition-colors"
                    >
                      <span>Observed Churn</span>
                      {renderSortIcon('actual_churn')}
                    </th>
                    <th 
                      onClick={() => handleSort('predicted_churn_probability')}
                      className="py-2.5 px-3 font-semibold text-right cursor-pointer select-none hover:bg-slate-800 transition-colors"
                    >
                      <span>Model Probability</span>
                      {renderSortIcon('predicted_churn_probability')}
                    </th>
                    <th 
                      onClick={() => handleSort('historical_paid_revenue')}
                      className="py-2.5 px-3 font-semibold text-right cursor-pointer select-none hover:bg-slate-800 transition-colors"
                    >
                      <span>Historical Revenue</span>
                      {renderSortIcon('historical_paid_revenue')}
                    </th>
                    <th className="py-2.5 px-3 font-semibold text-center">
                      <span>Priority</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loading ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        Loading customer records...
                      </td>
                    </tr>
                  ) : paginatedCustomers.length > 0 ? (
                    paginatedCustomers.map((cust) => {
                      const isChurned = cust.actual_churn === 1;
                      const prob = cust.predicted_churn_probability;
                      return (
                        <tr key={cust.organization_id} className="hover:bg-slate-50 transition-colors">
                          <td className="py-2 px-3 font-mono font-bold text-slate-800">
                            #{cust.organization_id}
                          </td>
                          <td className="py-2 px-3 text-slate-700 font-medium">
                            {cust.industry}
                          </td>
                          <td className="py-2 px-3 text-slate-600">
                            <span className="inline-block px-2 py-0.5 text-[11px] font-medium rounded-md bg-slate-100 text-slate-700">
                              {cust.plan_tier}
                            </span>
                          </td>
                          <td className="py-2 px-3 text-center">
                            <span className={`inline-flex items-center gap-1 font-bold px-2 py-0.5 rounded-full text-[10px] ${
                              isChurned ? 'bg-red-100 text-red-800' : 'bg-emerald-100 text-emerald-800'
                            }`}>
                              <span className={`w-1.5 h-1.5 rounded-full ${isChurned ? 'bg-red-600' : 'bg-emerald-600'}`} />
                              {cust.churn_status}
                            </span>
                          </td>
                          <td className="py-2 px-3 text-right">
                            <span className={`font-semibold ${
                              prob >= 0.60 ? 'text-red-600 font-bold' : prob >= 0.30 ? 'text-amber-600' : 'text-emerald-600'
                            }`}>
                              {cust.churn_probability_pct}
                            </span>
                          </td>
                          <td className="py-2 px-3 text-right font-semibold text-slate-900">
                            {cust.historical_paid_revenue_formatted}
                          </td>
                          <td className="py-2 px-3 text-center">
                            <span className={`inline-block px-2 py-0.5 text-[10px] font-bold rounded-full ${
                              cust.priority_group.includes('Priority 1')
                                ? 'bg-red-100 text-red-800'
                                : cust.priority_group.includes('Priority 2')
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-slate-100 text-slate-700'
                            }`}>
                              {cust.priority_group.split(' - ')[0]}
                            </span>
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-500">
                        No customer accounts match current criteria.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Table Pagination Controls */}
          {totalPages > 1 && (
            <div className="pt-4 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500 mt-4">
              <div>
                Showing{' '}
                <strong className="text-slate-800">
                  {Math.min(totalItems, (currentPage - 1) * pageSize + 1)}
                </strong>{' '}
                to{' '}
                <strong className="text-slate-800">
                  {Math.min(totalItems, currentPage * pageSize)}
                </strong>{' '}
                of <strong className="text-slate-800">{totalItems}</strong> accounts
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                  disabled={currentPage === 1}
                  className="px-2 py-1 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1 cursor-pointer font-medium"
                >
                  <ChevronLeft size={14} /> Prev
                </button>

                <div className="flex items-center gap-1">
                  {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                    const page = i + 1;
                    return (
                      <button
                        key={page}
                        onClick={() => setCurrentPage(page)}
                        className={`w-6 h-6 rounded-md text-xs font-semibold cursor-pointer transition-colors ${
                          currentPage === page
                            ? 'bg-[#0F172A] text-white'
                            : 'text-slate-600 hover:bg-slate-100'
                        }`}
                      >
                        {page}
                      </button>
                    );
                  })}
                </div>

                <button
                  onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                  disabled={currentPage === totalPages}
                  className="px-2 py-1 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1 cursor-pointer font-medium"
                >
                  Next <ChevronRight size={14} />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Executive Cohort Findings Panel (1 col) */}
        <div className="bg-gradient-to-br from-white to-slate-50 rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-slate-200/80 mb-4">
              <div className="flex items-center gap-2">
                <Sparkles size={16} className="text-blue-600" />
                <h3 className="text-xs font-bold text-[#1E3A8A] uppercase tracking-wider">
                  Key Churn Findings
                </h3>
              </div>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-blue-100 text-blue-800 uppercase tracking-wider">
                Cohort Drivers
              </span>
            </div>

            <div className="space-y-4">
              {/* Finding 1: Early Tenure Observed Difference */}
              <div>
                <p className="text-sm font-bold text-red-600 flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-red-600" />
                  Observed Tenure Difference (38.05% vs 7.92%)
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Early subscriptions (<strong className="text-slate-800">&lt; 3 months</strong>) show an observed churn rate of <strong className="text-red-700">38.05%</strong>, reflecting an observed <strong className="text-slate-800">4.8× cross-sectional difference</strong> compared to mature subscriptions (&gt;12 months at <strong className="text-emerald-700">7.92%</strong>). This represents an empirical cohort difference across tenure bands rather than an asserted causal mechanism.
                </p>
              </div>

              {/* Finding 2: Sector Variation */}
              <div className="pt-3 border-t border-slate-200/60">
                <p className="text-sm font-bold text-amber-600 flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-amber-600" />
                  Sector Variation (31.01% vs 16.06%)
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  <strong className="text-slate-800">Media (31.01%)</strong> and <strong className="text-slate-800">Nonprofit (25.23%)</strong> show the highest observed churn in this snapshot, whereas <strong className="text-emerald-700">Finance (16.06%)</strong> and <strong className="text-emerald-700">Education (16.33%)</strong> display lower observed attrition.
                </p>
              </div>

              {/* Finding 3: Engagement Tier Association */}
              <div className="pt-3 border-t border-slate-200/60">
                <p className="text-sm font-bold text-blue-900 flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-blue-600" />
                  Engagement Tier Association
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Accounts with <strong className="text-slate-800">Low Active User Ratios (&lt;50%)</strong> show an observed churn rate of <strong className="text-red-700">31.48%</strong>, compared to <strong className="text-slate-800">12.98%</strong> for Medium Engagement (50–80%) and <strong className="text-slate-800">18.72%</strong> for High Engagement (&ge;80%). While inactivity correlates with higher churn in this cross-sectional view, establishing temporal precedence requires longitudinal sequence tracking.
                </p>
              </div>

              {/* Finding 4: Plan Tier Retention */}
              <div className="pt-3 border-t border-slate-200/60">
                <p className="text-sm font-bold text-emerald-700 flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-emerald-600" />
                  Plan Tier Observed Retention
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  <strong className="text-slate-800">Enterprise plans</strong> exhibit the highest proportion of retained customers with the lowest observed churn (<strong className="text-emerald-700">17.37%</strong>), whereas <strong className="text-slate-800">Team (22.43%)</strong> and <strong className="text-slate-800">Free (21.74%)</strong> show higher observed attrition.
                </p>
              </div>
            </div>
          </div>

          <div className="mt-5 p-3 rounded-lg bg-slate-50 border border-slate-200/80 text-[11px] text-slate-600">
            <p className="font-semibold text-slate-800">Methodology Note</p>
            <p className="mt-0.5 leading-relaxed text-slate-500">
              Observed churn measures actual cancellations over the 90-day evaluation window. Customer IDs are discrete organizational keys and never aggregated.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
