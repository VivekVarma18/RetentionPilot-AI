import React, { useCallback, useEffect, useState } from 'react';
import {
  DollarSign,
  TrendingUp,
  Award,
  AlertTriangle,
  Download,
  RefreshCw,
  Search,
  ChevronLeft,
  ChevronRight,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  Eye,
  ShieldAlert,
  BookOpen,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Target,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell,
} from 'recharts';

import api from '../services/api';
import ChartCard from '../components/common/ChartCard';
import ValueCustomerDrawer from '../components/value/ValueCustomerDrawer';

const TIER_COLORS = {
  High: '#1E3A8A',
  Medium: '#3B82F6',
  Low: '#94A3B8',
};

function SortHeader({ label, field, sortBy, sortOrder, onSort }) {
  const active = sortBy === field;
  return (
    <th
      onClick={() => onSort(field)}
      className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 cursor-pointer select-none hover:text-white whitespace-nowrap"
    >
      <span className="inline-flex items-center gap-1">
        <span>{label}</span>
        {active ? (
          sortOrder === 'asc' ? <ArrowUp size={11} className="text-blue-400" /> : <ArrowDown size={11} className="text-blue-400" />
        ) : (
          <ArrowUpDown size={11} className="text-slate-500" />
        )}
      </span>
    </th>
  );
}

function ValueBadge({ tier }) {
  const cls =
    tier === 'High'
      ? 'bg-blue-50 text-blue-800 border-blue-200'
      : tier === 'Medium'
        ? 'bg-slate-100 text-slate-700 border-slate-200'
        : 'bg-slate-50 text-slate-600 border-slate-200';
  return <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${cls}`}>{tier} Value</span>;
}

function RiskBadge({ risk }) {
  if (!risk) return <span className="text-[11px] text-slate-400">Not scored</span>;
  const tier = String(risk).trim().replace(/\s*risk$/i, '');
  const cls =
    tier === 'High'
      ? 'bg-red-50 text-red-700 border-red-200'
      : tier === 'Medium'
        ? 'bg-amber-50 text-amber-700 border-amber-200'
        : 'bg-emerald-50 text-emerald-700 border-emerald-200';
  return <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${cls}`}>{tier}</span>;
}

export default function CustomerValue({ onCreateTask }) {
  const [sourceType, setSourceType] = useState('baseline');
  const [batchId, setBatchId] = useState('All');
  const [filters, setFilters] = useState({
    industry: 'All',
    plan_tier: 'All',
    risk_category: 'All',
    value_tier: 'All',
  });
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [sortBy, setSortBy] = useState('historical_paid_revenue');
  const [sortOrder, setSortOrder] = useState('desc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);

  const [overview, setOverview] = useState(null);
  const [listData, setListData] = useState(null);
  const [methodology, setMethodology] = useState(null);
  const [showMethodology, setShowMethodology] = useState(true);

  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState(null);

  // Drawer state
  const [selectedOrg, setSelectedOrg] = useState(null);
  const [drawerProfile, setDrawerProfile] = useState(null);
  const [drawerLoading, setDrawerLoading] = useState(false);
  const [drawerError, setDrawerError] = useState(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput);
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const commonParams = {
        source_type: sourceType,
        batch_id: sourceType === 'imported' && batchId !== 'All' ? batchId : undefined,
        industry: filters.industry,
        plan_tier: filters.plan_tier,
        risk_category: filters.risk_category,
        value_tier: filters.value_tier,
      };
      const [ov, list, meth] = await Promise.all([
        api.getValueOverview(commonParams),
        api.getValueCustomers({
          ...commonParams,
          search: debouncedSearch,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: pageSize,
        }),
        methodology ? Promise.resolve(methodology) : api.getValueMethodology(),
      ]);
      setOverview(ov);
      setListData(list);
      if (!methodology) setMethodology(meth);
    } catch (err) {
      setError(err.message || 'Failed to load Customer Value & CLV analytics.');
    } finally {
      setLoading(false);
    }
  }, [sourceType, batchId, filters, debouncedSearch, sortBy, sortOrder, page, pageSize, methodology]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadData();
    });
    return () => { active = false; };
  }, [loadData]);

  const openCustomerProfile = async (row) => {
    setSelectedOrg(row.organization_id);
    setDrawerProfile(null);
    setDrawerError(null);
    setDrawerLoading(true);
    try {
      const detail = await api.getValueCustomerDetail(row.organization_id, {
        source_type: row.source_type,
        batch_id: row.batch_id || undefined,
      });
      setDrawerProfile(detail);
    } catch (err) {
      setDrawerError(err.message || 'Unable to load customer value profile.');
    } finally {
      setDrawerLoading(false);
    }
  };

  const handleFilterChange = (key, val) => {
    setFilters((prev) => ({ ...prev, [key]: val }));
    setPage(1);
  };

  const handleReset = () => {
    setFilters({ industry: 'All', plan_tier: 'All', risk_category: 'All', value_tier: 'All' });
    setSearchInput('');
    setDebouncedSearch('');
    setPage(1);
  };

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder((o) => (o === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortOrder(field === 'organization_id' ? 'asc' : 'desc');
    }
    setPage(1);
  };

  const handleExportCsv = async () => {
    setExporting(true);
    try {
      await api.exportValueCustomersCsv({
        source_type: sourceType,
        batch_id: sourceType === 'imported' && batchId !== 'All' ? batchId : undefined,
        ...filters,
        search: debouncedSearch,
      });
    } catch (err) {
      setError(err.message || 'CSV export failed.');
    } finally {
      setExporting(false);
    }
  };

  const kpis = overview?.kpis;
  const segments = overview?.revenue_by_segment || [];
  const distribution = overview?.revenue_distribution || [];
  const industries = overview?.revenue_by_industry || [];
  const matrix = overview?.value_vs_risk_matrix || [];
  const comparison = overview?.historical_vs_clv_comparison || [];
  const filterOptions = listData?.filter_options;
  const importedBatches = filterOptions?.imported_batches || [];

  const getMatrixCell = (vTier, rCat) =>
    matrix.find((m) => m.value_tier === vTier && m.risk_category === rCat) || {
      customer_count: 0,
      historical_revenue: 0,
    };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded bg-blue-100 text-[#1E3A8A] text-[10px] font-bold uppercase tracking-wider">
              Value & CLV Analytics
            </span>
            <span className="text-xs text-slate-400">· Phase 6 Intelligence Module</span>
          </div>
          <h1 className="text-2xl font-extrabold text-[#0F172A] tracking-tight">Customer Value & CLV</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Historical paid revenue segmentation ($13,196 High-Value cutoff), leakage-safe 90-day future ML forecasts, and 12-month survival scenarios.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowMethodology((s) => !s)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
          >
            <BookOpen size={14} className="text-blue-600" />
            <span>{showMethodology ? 'Hide Methodology' : 'Show CLV Methodology'}</span>
          </button>
          <button
            type="button"
            onClick={handleExportCsv}
            disabled={exporting || !listData?.total}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 disabled:opacity-50 text-white text-xs font-semibold shadow-xs"
          >
            {exporting ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />}
            <span>Export CSV</span>
          </button>
        </div>
      </div>

      {/* Explicit Historical Revenue vs CLV Banner */}
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3 text-xs text-amber-950">
        <AlertCircle size={18} className="text-amber-600 shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-bold">Critical Distinction: Historical Paid Revenue vs. Estimated Future CLV</p>
          <p className="text-amber-900 leading-relaxed">
            <strong>Historical Paid Revenue</strong> reports verified billed invoice collections through the <strong>30-Sep-2025</strong> snapshot.
            <strong> Estimated 90-Day Future Revenue</strong> is predicted by a separate leakage-safe Gradient Boosting Regressor validated against real Q4 2025 post-snapshot invoices (MAE ${methodology?.holdout_validation?.mae?.toLocaleString() ?? '1,006'}, R&sup2; {methodology?.holdout_validation?.r2 ?? '0.5779'}).
            <strong> 12M Expected CLV</strong> is an explicit non-ML survival-adjusted scenario estimate, not guaranteed future revenue.
          </p>
        </div>
      </div>

      {/* Source Switcher & Filter Bar */}
      <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-3">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mr-1">Customer Source:</span>
            <button
              type="button"
              onClick={() => { setSourceType('baseline'); setPage(1); }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                sourceType === 'baseline'
                  ? 'bg-[#0F172A] text-white border-[#0F172A]'
                  : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
              }`}
            >
              Canonical Baseline Cohort (1,918)
            </button>
            <button
              type="button"
              onClick={() => { setSourceType('imported'); setPage(1); }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                sourceType === 'imported'
                  ? 'bg-[#0F172A] text-white border-[#0F172A]'
                  : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
              }`}
            >
              Imported Customer Batches ({importedBatches.length})
            </button>

            {sourceType === 'imported' && (
              <select
                value={batchId}
                onChange={(e) => { setBatchId(e.target.value); setPage(1); }}
                aria-label="Filter by Imported Batch"
                className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-800"
              >
                <option value="All">All Imported Batches</option>
                {importedBatches.map((b) => (
                  <option key={b.batch_id} value={b.batch_id}>
                    {b.filename} ({b.imported_rows} rows)
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex items-center gap-2">
            <div className="relative w-full sm:w-64">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search Org ID, industry, tier..."
                className="w-full pl-8 pr-3 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500/30"
              />
            </div>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700"
            >
              <RefreshCw size={12} /> Reset
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Industry</label>
            <select
              value={filters.industry}
              onChange={(e) => handleFilterChange('industry', e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Industries</option>
              {(filterOptions?.industries || []).map((i) => (
                <option key={i} value={i}>{i}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Plan Tier</label>
            <select
              value={filters.plan_tier}
              onChange={(e) => handleFilterChange('plan_tier', e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Plans</option>
              {(filterOptions?.plan_tiers || []).map((p) => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Value Segment</label>
            <select
              value={filters.value_tier}
              onChange={(e) => handleFilterChange('value_tier', e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Value Tiers</option>
              <option value="High">High Value (&ge; $13,196)</option>
              <option value="Medium">Medium Value ($5,610–$13,195)</option>
              <option value="Low">Low Value (&lt; $5,610)</option>
            </select>
          </div>
          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Churn Risk</label>
            <select
              value={filters.risk_category}
              onChange={(e) => handleFilterChange('risk_category', e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Risk Categories</option>
              <option value="High">High Risk (&ge; 60%)</option>
              <option value="Medium">Medium Risk (30%–60%)</option>
              <option value="Low">Low Risk (&lt; 30%)</option>
            </select>
          </div>
        </div>
      </section>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-xs text-red-800 flex items-center justify-between">
          <span className="inline-flex items-center gap-2"><AlertCircle size={16} /> {error}</span>
          <button type="button" onClick={loadData} className="px-3 py-1 bg-red-600 text-white rounded font-semibold">Retry</button>
        </div>
      )}

      {/* 6 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[10px] font-bold uppercase text-slate-500">
            <span>Total Historical Revenue</span>
            <DollarSign size={14} className="text-[#1E3A8A]" />
          </div>
          <p className="text-2xl font-extrabold text-[#0F172A] mt-2">{kpis?.total_historical_revenue_formatted ?? '—'}</p>
          <p className="text-[11px] text-slate-500 mt-1">{kpis?.total_customers?.toLocaleString() ?? 0} organizations</p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[10px] font-bold uppercase text-slate-500">
            <span>Avg Historical Revenue</span>
            <DollarSign size={14} className="text-[#3B82F6]" />
          </div>
          <p className="text-2xl font-extrabold text-[#0F172A] mt-2">{kpis?.avg_historical_revenue_formatted ?? '—'}</p>
          <p className="text-[11px] text-slate-500 mt-1">Per organization (paid)</p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[10px] font-bold uppercase text-slate-500">
            <span>Median Historical Revenue</span>
            <DollarSign size={14} className="text-slate-500" />
          </div>
          <p className="text-2xl font-extrabold text-[#0F172A] mt-2">{kpis?.median_historical_revenue_formatted ?? '—'}</p>
          <p className="text-[11px] text-slate-500 mt-1">50th percentile cutoff</p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[10px] font-bold uppercase text-slate-500">
            <span>High-Value Accounts</span>
            <Award size={14} className="text-[#10B981]" />
          </div>
          <p className="text-2xl font-extrabold text-[#1E3A8A] mt-2">{kpis?.high_value_customers?.toLocaleString() ?? '—'}</p>
          <p className="text-[11px] text-red-600 font-semibold mt-1">
            {kpis?.high_value_high_risk_customers ?? 0} High-Risk Priority 1
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[10px] font-bold uppercase text-slate-500">
            <span>Avg Est. 90d Future CLV</span>
            <TrendingUp size={14} className="text-[#3B82F6]" />
          </div>
          <p className="text-2xl font-extrabold text-[#1E3A8A] mt-2">
            {kpis?.avg_estimated_clv_90d_formatted ?? 'Unavailable'}
          </p>
          <p className="text-[11px] text-slate-500 mt-1">
            {kpis?.total_estimated_clv_90d_formatted
              ? `Total ${kpis.total_estimated_clv_90d_formatted} (ML OOF)`
              : 'Requires full CLV inputs'}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[10px] font-bold uppercase text-slate-500">
            <span>Total 12M Scenario Value</span>
            <AlertTriangle size={14} className="text-[#F59E0B]" />
          </div>
          <p className="text-2xl font-extrabold text-[#10B981] mt-2">
            {kpis?.total_projected_clv_12m_scenario_formatted ?? 'Unavailable'}
          </p>
          <p className="text-[11px] text-slate-500 mt-1">
            {kpis?.avg_projected_clv_12m_scenario_formatted
              ? `Avg ${kpis.avg_projected_clv_12m_scenario_formatted} (Survival)`
              : 'Survival scenario unavailable'}
          </p>
        </div>
      </div>

      {/* CLV Availability Notice when partial/unavailable */}
      {kpis && kpis.clv_available_count < kpis.total_customers && (
        <div className="bg-slate-100 border border-slate-200 rounded-xl px-4 py-3 text-xs text-slate-700">
          <strong>CLV Coverage Notice:</strong> {kpis.clv_availability_note}
        </div>
      )}

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartCard
          title="Historical Revenue by Value Segment"
          subtitle="Cumulative historical revenue vs. validated 90d ML estimate across canonical tiers"
          badge="Canonical Cutoff >= $13,196"
        >
          <div className="w-full h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={segments} margin={{ top: 10, right: 16, left: 6, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="value_tier" tick={{ fontSize: 12, fill: '#334155' }} />
                <YAxis tickFormatter={(v) => `$${(v / 1000000).toFixed(1)}M`} tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip formatter={(val) => [`$${Number(val).toLocaleString()}`, undefined]} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="historical_revenue" name="Historical Paid Revenue" fill="#1E3A8A" radius={[4, 4, 0, 0]} />
                <Bar dataKey="estimated_clv_90d_total" name="Est. 90d Future Rev (ML)" fill="#10B981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Customer Value Segment Distribution"
          subtitle="Organization share across canonical High ($13,196+), Medium ($5,610+), and Low (<$5,610) tiers"
          badge="Donut"
        >
          <div className="w-full h-[250px] flex flex-col sm:flex-row items-center">
            <div className="w-full sm:w-1/2 h-[220px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={segments}
                    dataKey="customer_count"
                    nameKey="value_tier"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={3}
                  >
                    {segments.map((s) => (
                      <Cell key={s.value_tier} fill={TIER_COLORS[s.value_tier] || '#94A3B8'} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(v, n) => [`${v} accounts`, `${n} Value`]} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="w-full sm:w-1/2 space-y-2.5 text-xs pr-2">
              {segments.map((s) => (
                <div key={s.value_tier} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2 font-bold text-slate-900">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: TIER_COLORS[s.value_tier] }} />
                      {s.value_tier} Value
                    </div>
                    <p className="text-[10px] text-slate-500 mt-0.5">{s.threshold_rule}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-extrabold text-slate-900">{s.customer_count.toLocaleString()}</p>
                    <p className="text-[10px] text-slate-500">{s.historical_revenue_share_pct}% rev</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </ChartCard>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartCard
          title="Revenue Distribution"
          subtitle="Organization count across historical paid revenue brackets"
          badge="Histogram"
        >
          <div className="w-full h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={distribution} margin={{ top: 10, right: 16, left: 0, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#334155' }} interval={0} angle={-12} textAnchor="end" height={45} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip formatter={(val) => [Number(val).toLocaleString(), 'Organizations']} />
                <Bar dataKey="customer_count" name="Organizations" fill="#3B82F6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Revenue by Industry"
          subtitle="Historical revenue and 90-day projected ML run-rate across industry verticals"
          badge="Industry"
        >
          <div className="w-full h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={industries} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" tickFormatter={(v) => `$${(v / 1000000).toFixed(1)}M`} tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis type="category" dataKey="industry" width={96} tick={{ fontSize: 11, fill: '#334155' }} />
                <Tooltip formatter={(v) => [`$${Number(v).toLocaleString()}`, undefined]} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="historical_revenue" name="Historical Revenue" fill="#0F172A" radius={[0, 4, 4, 0]} />
                <Bar dataKey="estimated_clv_90d_total" name="Est. 90d Future Rev" fill="#10B981" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Charts Row 3: Value vs Risk Matrix & Historical vs Estimated CLV */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartCard
          title="Customer Value vs. Churn Risk Matrix"
          subtitle="Distinguishes high-value accounts at urgent churn risk (Priority 1) from stable accounts"
          badge="Risk × Value"
        >
          <div className="space-y-3">
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200 text-slate-600">
                    <th className="p-2.5 text-left font-bold">Value \ Risk</th>
                    <th className="p-2.5 text-center font-bold text-red-700">High Risk (&ge;60%)</th>
                    <th className="p-2.5 text-center font-bold text-amber-700">Medium Risk</th>
                    <th className="p-2.5 text-center font-bold text-emerald-700">Low Risk (&lt;30%)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {['High', 'Medium', 'Low'].map((vt) => (
                    <tr key={vt}>
                      <td className="p-2.5 font-bold text-slate-800">{vt} Value</td>
                      {['High', 'Medium', 'Low'].map((rc) => {
                        const cell = getMatrixCell(vt, rc);
                        const isPriority1 = vt === 'High' && rc === 'High';
                        return (
                          <td
                            key={rc}
                            onClick={() => {
                              setFilters((f) => ({ ...f, value_tier: vt, risk_category: rc }));
                              setPage(1);
                            }}
                            className={`p-2.5 text-center cursor-pointer transition-colors rounded ${
                              isPriority1
                                ? 'bg-red-50 hover:bg-red-100 border border-red-200'
                                : 'hover:bg-blue-50'
                            }`}
                            title="Click to filter table to this cohort"
                          >
                            <div className={`font-extrabold ${isPriority1 ? 'text-red-700' : 'text-slate-900'}`}>
                              {cell.customer_count.toLocaleString()} orgs
                            </div>
                            <div className="text-[10px] text-slate-500">
                              ${Math.round(cell.historical_revenue).toLocaleString()}
                            </div>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-[11px] text-slate-500">
              Click any cell above to filter the Customer Value Directory to that Value &times; Risk segment.
              Priority 1 (<strong>High Value + High Risk</strong>) contains{' '}
              <strong className="text-red-700">{kpis?.high_value_high_risk_customers ?? 0}</strong> organizations representing{' '}
              <strong>${Math.round(kpis?.high_value_high_risk_revenue ?? 0).toLocaleString()}</strong> in historical revenue.
            </p>
          </div>
        </ChartCard>

        <ChartCard
          title="Historical Avg Revenue vs. Estimated Future CLV"
          subtitle="Per-account average comparison showing historical paid collections vs. forward projections"
          badge="Historical vs. Forecast"
        >
          <div className="w-full h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparison} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="segment_label" tick={{ fontSize: 12, fill: '#334155' }} />
                <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip formatter={(v) => [`$${Number(v).toLocaleString()}`, undefined]} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="avg_historical_revenue" name="Avg Historical Paid Revenue" fill="#0F172A" radius={[4, 4, 0, 0]} />
                <Bar dataKey="avg_estimated_clv_90d" name="Avg Est. 90d Future (ML)" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="avg_projected_clv_12m" name="Avg 12M CLV Scenario" fill="#10B981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* CLV Methodology & Validation Evidence Panel */}
      {showMethodology && methodology && (
        <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-sm font-extrabold text-[#0F172A] flex items-center gap-2">
                <BookOpen size={16} className="text-blue-600" />
                CLV Methodology, Leakage Safeguards & Validation Benchmarks
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Target window: <strong>{methodology.post_snapshot_target_window}</strong> · Snapshot cutoff: <strong>{methodology.snapshot_cutoff}</strong> · Isolated artifact: <span className="font-mono">{methodology.model_artifact}</span>
              </p>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-bold self-start">
              Holdout R&sup2; = {methodology.holdout_validation?.r2} · 5-Fold OOF R&sup2; = {methodology.cross_validation?.oof_r2}
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 text-xs">
            <div className="space-y-2.5">
              <h3 className="font-bold text-slate-800 uppercase tracking-wider text-[11px]">
                Held-Out Test Validation (80/20 Split, n = {methodology.holdout_validation?.test_size})
              </h3>
              <table className="w-full border-collapse border border-slate-200 rounded-lg overflow-hidden">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="p-2 text-left font-bold">Model / Baseline</th>
                    <th className="p-2 text-right font-bold">MAE</th>
                    <th className="p-2 text-right font-bold">RMSE</th>
                    <th className="p-2 text-right font-bold">R&sup2;</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  <tr className="bg-blue-50/40 font-semibold text-[#0F172A]">
                    <td className="p-2">90d Future Rev GBR (Leakage-Safe ML)</td>
                    <td className="p-2 text-right font-mono">${methodology.holdout_validation?.mae?.toLocaleString()}</td>
                    <td className="p-2 text-right font-mono">${methodology.holdout_validation?.rmse?.toLocaleString()}</td>
                    <td className="p-2 text-right font-mono text-emerald-700">{methodology.holdout_validation?.r2}</td>
                  </tr>
                  <tr>
                    <td className="p-2 text-slate-600">{methodology.holdout_validation?.persistence_baseline?.name}</td>
                    <td className="p-2 text-right font-mono">${methodology.holdout_validation?.persistence_baseline?.mae?.toLocaleString()}</td>
                    <td className="p-2 text-right font-mono">${methodology.holdout_validation?.persistence_baseline?.rmse?.toLocaleString()}</td>
                    <td className="p-2 text-right font-mono text-red-600">{methodology.holdout_validation?.persistence_baseline?.r2}</td>
                  </tr>
                  <tr>
                    <td className="p-2 text-slate-600">{methodology.holdout_validation?.mean_baseline?.name}</td>
                    <td className="p-2 text-right font-mono">${methodology.holdout_validation?.mean_baseline?.mae?.toLocaleString()}</td>
                    <td className="p-2 text-right font-mono">${methodology.holdout_validation?.mean_baseline?.rmse?.toLocaleString()}</td>
                    <td className="p-2 text-right font-mono text-red-600">{methodology.holdout_validation?.mean_baseline?.r2}</td>
                  </tr>
                </tbody>
              </table>

              <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-1">
                <p className="font-bold text-slate-800">12-Month Scenario Projection Rule (Non-ML)</p>
                <p className="text-slate-600 leading-relaxed">{methodology.scenario_12m_assumption}</p>
              </div>
            </div>

            <div className="space-y-3">
              <div>
                <h3 className="font-bold text-slate-800 uppercase tracking-wider text-[11px] mb-1.5">
                  Leakage Prevention & Scope Safeguards
                </h3>
                <ul className="space-y-1 text-slate-600">
                  {(methodology.leakage_safeguards || []).map((item, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <CheckCircle2 size={13} className="text-emerald-600 shrink-0 mt-0.5" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <h3 className="font-bold text-slate-800 uppercase tracking-wider text-[11px] mb-1.5">
                  Additional Data Required for Multi-Year Net Margin CLV
                </h3>
                <ul className="space-y-1 text-slate-600 list-disc pl-4">
                  {(methodology.additional_data_required_for_full_clv || []).map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Customer Value Directory Table */}
      <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-slate-900">
              Customer Value & CLV Directory ({(listData?.total ?? 0).toLocaleString()} organizations)
            </h2>
            <p className="text-xs text-slate-500">
              Click any organization row to inspect historical revenue vs. future CLV estimates or trigger retention outreach.
            </p>
          </div>
          <select
            value={pageSize}
            onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
            aria-label="Rows per page"
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-semibold text-slate-800 self-start"
          >
            <option value={15}>15 / page</option>
            <option value={25}>25 / page</option>
            <option value={50}>50 / page</option>
          </select>
        </div>

        {loading && !listData ? (
          <div className="py-16 flex flex-col items-center justify-center text-slate-500">
            <Loader2 size={26} className="animate-spin text-blue-600 mb-2" />
            <p className="text-xs">Loading Customer Value Directory...</p>
          </div>
        ) : (listData?.items?.length ?? 0) === 0 ? (
          <div className="py-16 px-6 text-center text-slate-500 text-xs space-y-2">
            <ShieldAlert size={28} className="mx-auto text-slate-400" />
            <p className="font-bold text-slate-800 text-sm">No matching organizations found</p>
            <p>
              {sourceType === 'imported'
                ? 'Import CSV batches with historical_paid_revenue via Data Import or reset your active filters.'
                : 'Try adjusting your active Industry, Plan, Value, or Churn Risk filters.'}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-[11px]">
              <thead className="bg-[#0F172A]">
                <tr>
                  <SortHeader label="Org ID" field="organization_id" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Industry" field="industry" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Plan" field="plan_tier" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Tenure" field="customer_tenure_days" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Hist. Rev" field="historical_paid_revenue" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Value Tier" field="value_tier" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Churn" field="predicted_churn_probability" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Risk" field="risk_category" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Est. 90d" field="estimated_future_rev_90d" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="12M Scen." field="projected_clv_12m_scenario" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 whitespace-nowrap">CLV Method</th>
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 text-center whitespace-nowrap">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {listData.items.map((row) => (
                  <tr
                    key={`${row.source_type}-${row.batch_id || 'base'}-${row.organization_id}`}
                    onClick={() => openCustomerProfile(row)}
                    className="hover:bg-blue-50/40 cursor-pointer transition-colors"
                  >
                    <td className="px-1.5 py-2 font-mono font-bold text-slate-900 whitespace-nowrap">
                      #{row.organization_id}
                    </td>
                    <td className="px-1.5 py-2 text-slate-700 whitespace-nowrap">{row.industry}</td>
                    <td className="px-1.5 py-2 text-slate-700 whitespace-nowrap">{row.plan_tier}</td>
                    <td className="px-1.5 py-2 text-slate-600 whitespace-nowrap">
                      {row.customer_tenure_days != null ? `${row.customer_tenure_days}d` : '—'}
                    </td>
                    <td className="px-1.5 py-2 font-bold text-slate-900 whitespace-nowrap">
                      {row.historical_paid_revenue_formatted}
                    </td>
                    <td className="px-1.5 py-2 whitespace-nowrap"><ValueBadge tier={row.value_tier} /></td>
                    <td className="px-1.5 py-2 font-mono text-slate-800 whitespace-nowrap">
                      {row.churn_probability_pct ?? '—'}
                    </td>
                    <td className="px-1.5 py-2 whitespace-nowrap"><RiskBadge risk={row.risk_category} /></td>
                    <td className="px-1.5 py-2 font-semibold text-[#1E3A8A] whitespace-nowrap">
                      {row.estimated_future_rev_90d_formatted ?? 'Unavailable'}
                    </td>
                    <td className="px-1.5 py-2 font-semibold text-emerald-700 whitespace-nowrap">
                      {row.projected_clv_12m_scenario_formatted ?? 'Unavailable'}
                    </td>
                    <td className="px-1.5 py-2 text-[10px] text-slate-500 max-w-[105px] truncate" title={row.clv_source}>
                      {row.clv_source}
                    </td>
                    <td className="px-1.5 py-2 text-center whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            openCustomerProfile(row);
                          }}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-blue-50 hover:bg-blue-600 text-blue-700 hover:text-white text-[11px] font-semibold"
                        >
                          <Eye size={12} /> Inspect
                        </button>
                        {onCreateTask && row.risk_category === 'High' && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onCreateTask({
                                source_type: row.source_type,
                                organization_id: row.organization_id,
                                batch_id: row.batch_id || null,
                                title: `Retain high-value Org #${row.organization_id}`,
                                priority: 'High',
                                task_type: 'Renewal Discussion',
                              });
                            }}
                            title="Create Retention Task"
                            className="p-1 rounded bg-red-50 hover:bg-red-600 text-red-700 hover:text-white"
                          >
                            <Target size={12} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {listData && listData.total > 0 && (
          <div className="px-5 py-3 border-t border-slate-200 bg-slate-50/60 flex items-center justify-between text-xs text-slate-600">
            <span>
              Page <strong>{listData.page}</strong> of <strong>{listData.total_pages}</strong> ({listData.total.toLocaleString()} accounts)
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40"
              >
                <ChevronLeft size={13} /> Prev
              </button>
              <button
                type="button"
                disabled={page >= listData.total_pages}
                onClick={() => setPage((p) => Math.min(listData.total_pages, p + 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40"
              >
                Next <ChevronRight size={13} />
              </button>
            </div>
          </div>
        )}
      </section>

      <ValueCustomerDrawer
        organizationId={selectedOrg}
        profile={drawerProfile}
        loading={drawerLoading}
        error={drawerError}
        onClose={() => setSelectedOrg(null)}
        onRetry={() => drawerProfile && openCustomerProfile(drawerProfile)}
        onCreateTask={(draft) => {
          setSelectedOrg(null);
          if (onCreateTask) onCreateTask(draft);
        }}
      />
    </div>
  );
}
