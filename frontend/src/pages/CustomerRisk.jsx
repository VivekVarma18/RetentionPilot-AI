import React, { useState, useMemo, useEffect, useCallback } from 'react';
import { 
  Users, 
  AlertTriangle, 
  TrendingUp, 
  DollarSign, 
  Percent, 
  Search, 
  ArrowUpDown, 
  ChevronLeft, 
  ChevronRight, 
  Filter, 
  RotateCcw,
  Sparkles,
  ShieldCheck,
  FileText
} from 'lucide-react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend
} from 'recharts';
import KPICard from '../components/common/KPICard';
import ChartCard from '../components/common/ChartCard';
import api from '../services/api';

// Brand Palette
const PALETTE = {
  navy: '#0F172A',
  royal: '#1E3A8A',
  blue: '#3B82F6',
  teal: '#10B981',
  amber: '#F59E0B',
  red: '#EF4444',
  slate: '#64748B',
  lightSlate: '#94A3B8'
};

/**
 * Custom Tooltip for Stacked Charts
 */
function StackedTooltip({ active, payload, label }) {
  if (active && payload && payload.length) {
    const total = payload.reduce((sum, entry) => sum + (Number(entry.value) || 0), 0);
    return (
      <div className="bg-[#0F172A] text-white p-3 rounded-lg shadow-xl border border-slate-700 text-xs">
        <p className="font-bold text-sm mb-1.5 text-slate-100">{label}</p>
        <div className="space-y-1">
          {payload.map((entry, idx) => (
            <div key={idx} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-1.5 text-slate-300">
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: entry.color }} />
                {entry.name}:
              </span>
              <span className="font-semibold text-white">
                {entry.value} ({total > 0 ? ((entry.value / total) * 100).toFixed(1) : 0}%)
              </span>
            </div>
          ))}
          <div className="pt-1.5 mt-1.5 border-t border-slate-700 flex justify-between font-bold">
            <span className="text-slate-300">Total Accounts:</span>
            <span className="text-blue-400">{total}</span>
          </div>
        </div>
      </div>
    );
  }
  return null;
}

/**
 * Custom Tooltip for Donut Chart
 */
function DonutTooltip({ active, payload }) {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-[#0F172A] text-white p-3 rounded-lg shadow-xl border border-slate-700 text-xs">
        <div className="flex items-center gap-2 mb-1">
          <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: data.color }} />
          <span className="font-bold text-sm">{data.name} Risk</span>
        </div>
        <p className="text-slate-300">
          Threshold: <span className="text-slate-100 font-medium">{data.threshold}</span>
        </p>
        <p className="text-slate-300">
          Accounts: <span className="font-bold text-white">{data.value.toLocaleString()}</span> ({data.percentage}%)
        </p>
      </div>
    );
  }
  return null;
}

export default function CustomerRisk({ filterOptions }) {
  // Global Filters
  const [filters, setFilters] = useState({
    industry: 'All',
    plan_tier: 'All',
    risk_category: 'All',
    value_tier: 'All',
    priority_group: 'All'
  });

  const [riskData, setRiskData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Table State
  const [searchTerm, setSearchTerm] = useState('');
  const [directoryTab, setDirectoryTab] = useState('All'); // 'All', 'Priority 1', 'Priority 2', 'Priority 3', 'High Risk'
  const [sortField, setSortField] = useState('predicted_churn_probability');
  const [sortDirection, setSortDirection] = useState('desc');
  const [currentPage, setCurrentPage] = useState(1);
  const rowsPerPage = 10;

  // Fetch Risk Data from Backend
  const fetchRiskData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getRiskSummary(filters);
      setRiskData(data);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch risk summary:', err);
      setError('Failed to load risk analysis data from backend.');
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) fetchRiskData();
    });
    return () => { active = false; };
  }, [fetchRiskData]);

  // Handle Filter Changes
  const handleFilterChange = (key, value) => {
    setFilters(prev => ({ ...prev, [key]: value }));
    setCurrentPage(1);
  };

  const handleResetFilters = () => {
    setFilters({
      industry: 'All',
      plan_tier: 'All',
      risk_category: 'All',
      value_tier: 'All',
      priority_group: 'All'
    });
    setSearchTerm('');
    setDirectoryTab('All');
    setCurrentPage(1);
  };

  // Filtered and Sorted Customer Directory
  const filteredCustomers = useMemo(() => {
    if (!riskData || !riskData.customers) return [];
    let list = [...riskData.customers];

    // Quick Directory Tab filter
    if (directoryTab === 'Priority 1') {
      list = list.filter(c => c.priority_group.includes('Priority 1'));
    } else if (directoryTab === 'Priority 2') {
      list = list.filter(c => c.priority_group.includes('Priority 2'));
    } else if (directoryTab === 'Priority 3') {
      list = list.filter(c => c.priority_group.includes('Priority 3'));
    } else if (directoryTab === 'High Risk') {
      list = list.filter(c => c.risk_category === 'High');
    }

    // Search term filter
    if (searchTerm.trim() !== '') {
      const term = searchTerm.toLowerCase();
      list = list.filter(c => 
        c.organization_id.toString().includes(term) ||
        c.industry.toLowerCase().includes(term) ||
        c.plan_tier.toLowerCase().includes(term) ||
        c.country.toLowerCase().includes(term) ||
        c.risk_category.toLowerCase().includes(term) ||
        c.value_tier.toLowerCase().includes(term)
      );
    }

    // Sorting
    list.sort((a, b) => {
      let valA = a[sortField];
      let valB = b[sortField];
      if (typeof valA === 'string') {
        return sortDirection === 'asc' ? valA.localeCompare(valB) : valB.localeCompare(valA);
      }
      return sortDirection === 'asc' ? valA - valB : valB - valA;
    });

    return list;
  }, [riskData, directoryTab, searchTerm, sortField, sortDirection]);

  // Pagination calculation
  const totalPages = Math.max(1, Math.ceil(filteredCustomers.length / rowsPerPage));
  const paginatedCustomers = useMemo(() => {
    const start = (currentPage - 1) * rowsPerPage;
    return filteredCustomers.slice(start, start + rowsPerPage);
  }, [filteredCustomers, currentPage, rowsPerPage]);

  const handleSort = (field) => {
    if (sortField === field) {
      setSortDirection(prev => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortField(field);
      setSortDirection('desc');
    }
    setCurrentPage(1);
  };

  const kpis = riskData?.kpis;

  return (
    <div className="space-y-6 pb-12">
      {/* 1. Header Banner & Title */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-[11px] font-bold tracking-wider uppercase px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                Predictive Risk Intelligence
              </span>
              <span className="text-slate-400 text-xs">•</span>
              <span className="text-xs text-slate-500 font-medium">Snapshot: 30 September 2025</span>
            </div>
            <h1 className="text-2xl font-black text-slate-900 tracking-tight">
              Customer Risk & Retention
            </h1>
            <p className="text-xs text-slate-500 mt-1 max-w-2xl">
              Machine learning prioritization matrix segmenting accounts by predicted churn probability and audited historical paid revenue to orchestrate targeted customer retention workflows.
            </p>
          </div>

          <div className="flex items-center gap-2 self-start md:self-center">
            <span className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 border border-slate-200 flex items-center gap-1.5">
              <Users size={14} className="text-slate-500" />
              {kpis ? `${kpis.total_customers.toLocaleString()} Monitored Accounts` : 'Loading...'}
            </span>
          </div>
        </div>
      </div>

      {/* 2. Global Filter Bar */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-700">
            <Filter size={15} className="text-blue-600" />
            <span>Risk Slicers:</span>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Industry Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-semibold text-slate-500">Industry:</span>
              <select
                value={filters.industry}
                onChange={(e) => handleFilterChange('industry', e.target.value)}
                className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-slate-50 font-medium text-slate-800 hover:border-blue-400 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="All">All Industries</option>
                {filterOptions?.industries?.map(ind => (
                  <option key={ind} value={ind}>{ind.charAt(0).toUpperCase() + ind.slice(1)}</option>
                ))}
              </select>
            </div>

            {/* Plan Tier Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-semibold text-slate-500">Plan Tier:</span>
              <select
                value={filters.plan_tier}
                onChange={(e) => handleFilterChange('plan_tier', e.target.value)}
                className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-slate-50 font-medium text-slate-800 hover:border-blue-400 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="All">All Plans</option>
                {filterOptions?.plan_tiers?.map(plan => (
                  <option key={plan} value={plan}>{plan.charAt(0).toUpperCase() + plan.slice(1)}</option>
                ))}
              </select>
            </div>

            {/* Risk Category Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-semibold text-slate-500">Risk Tier:</span>
              <select
                value={filters.risk_category}
                onChange={(e) => handleFilterChange('risk_category', e.target.value)}
                className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-slate-50 font-medium text-slate-800 hover:border-blue-400 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="All">All Risk Tiers</option>
                <option value="High">High Risk (≥60%)</option>
                <option value="Medium">Medium Risk (30-60%)</option>
                <option value="Low">Low Risk (&lt;30%)</option>
              </select>
            </div>

            {/* Value Tier Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-semibold text-slate-500">Value Tier:</span>
              <select
                value={filters.value_tier}
                onChange={(e) => handleFilterChange('value_tier', e.target.value)}
                className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-slate-50 font-medium text-slate-800 hover:border-blue-400 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="All">All Value Tiers</option>
                <option value="High">High Value (≥$13,196)</option>
                <option value="Medium">Medium Value</option>
                <option value="Low">Low Value</option>
              </select>
            </div>

            {/* Priority Group Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-semibold text-slate-500">Priority:</span>
              <select
                value={filters.priority_group}
                onChange={(e) => handleFilterChange('priority_group', e.target.value)}
                className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-slate-50 font-medium text-slate-800 hover:border-blue-400 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="All">All Priority Groups</option>
                <option value="Priority 1">Priority 1 (Urgent Focus)</option>
                <option value="Priority 2">Priority 2 (Review)</option>
                <option value="Priority 3">Priority 3 (Standard)</option>
              </select>
            </div>

            {/* Reset Filters */}
            <button
              onClick={handleResetFilters}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors cursor-pointer"
            >
              <RotateCcw size={13} />
              Reset
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-xs text-red-800 flex items-center justify-between gap-3" role="alert">
          <div className="flex items-center gap-2">
            <AlertTriangle size={16} className="text-red-600 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={fetchRiskData}
            className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white font-semibold shrink-0"
          >
            Retry
          </button>
        </div>
      )}

      {/* 3. Section A: Customer Risk Overview (6 KPI Cards) */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <KPICard
          title="Monitored Accounts"
          value={kpis ? kpis.total_customers.toLocaleString() : '...'}
          subtext="Active cohort size"
          color={PALETTE.navy}
          icon={Users}
        />
        <KPICard
          title="High-Risk Accounts"
          value={kpis ? kpis.high_risk_customers.toLocaleString() : '...'}
          subtext={`${kpis?.high_risk_pct || '...'} of accounts`}
          color={PALETTE.red}
          badgeText="≥60% Prob"
          badgeColor={PALETTE.red}
          icon={AlertTriangle}
        />
        <KPICard
          title="Medium-Risk Accounts"
          value={kpis ? kpis.medium_risk_customers.toLocaleString() : '...'}
          subtext={`${kpis?.medium_risk_pct || '...'} of accounts`}
          color={PALETTE.amber}
          badgeText="30-60% Prob"
          badgeColor={PALETTE.amber}
          icon={TrendingUp}
        />
        <KPICard
          title="Low-Risk Accounts"
          value={kpis ? kpis.low_risk_customers.toLocaleString() : '...'}
          subtext={`${kpis?.low_risk_pct || '...'} of accounts`}
          color={PALETTE.teal}
          badgeText="<30% Prob"
          badgeColor={PALETTE.teal}
          icon={ShieldCheck}
        />
        <KPICard
          title="Avg Churn Probability"
          value={kpis?.average_churn_probability_pct || '...'}
          subtext="Cohort model mean"
          color={PALETTE.royal}
          badgeText="Model Estimate"
          badgeColor={PALETTE.royal}
          icon={Percent}
        />
        <KPICard
          title="High-Value Accounts"
          value={kpis ? kpis.high_value_customers.toLocaleString() : '...'}
          subtext={`${kpis?.high_value_pct || '...'} (≥$13,196)`}
          color={PALETTE.blue}
          badgeText="Top 25%"
          badgeColor={PALETTE.blue}
          icon={DollarSign}
        />
      </div>

      {/* 4. Section B & C: Risk Segmentation Visualizations */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Chart 1: Customer Risk Distribution (Donut Chart) */}
        <ChartCard
          title="Customer Risk Distribution"
          subtitle="Proportion of accounts across model risk thresholds"
        >
          <div className="flex flex-col items-center">
            <div style={{ width: '100%', height: 230, minHeight: 230 }}>
              <ResponsiveContainer width="100%" height={230} initialDimension={{ width: 340, height: 230 }}>
                <PieChart>
                  <Tooltip content={<DonutTooltip />} />
                  <Pie
                    data={riskData?.risk_distribution || []}
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={85}
                    paddingAngle={3}
                    dataKey="value"
                    isAnimationActive={false}
                  >
                    {riskData?.risk_distribution?.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
            </div>

            {/* Custom Legend / Metric Chips */}
            <div className="grid grid-cols-3 gap-2 w-full mt-2 pt-3 border-t border-slate-100">
              {riskData?.risk_distribution?.map((item) => (
                <div key={item.name} className="text-center p-2 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="flex items-center justify-center gap-1.5 mb-0.5">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                    <span className="text-xs font-bold text-slate-700">{item.name}</span>
                  </div>
                  <div className="text-sm font-black text-slate-900">{item.value.toLocaleString()}</div>
                  <div className="text-[10px] text-slate-500">{item.percentage}%</div>
                </div>
              ))}
            </div>
          </div>
        </ChartCard>

        {/* Chart 2: Priority Group Breakdown (Horizontal Bar) */}
        <div className="lg:col-span-2">
          <ChartCard
            title="Customer Prioritization Allocation"
            subtitle="Account count, historical revenue at stake, and average churn probability"
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
              {riskData?.priority_breakdown?.map((p) => (
                <div key={p.name} className="p-3 rounded-lg border border-slate-200 bg-slate-50/70">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-xs font-bold" style={{ color: p.color }}>{p.name}</span>
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white text-slate-700 border border-slate-200">
                      {p.avg_churn_prob_pct} avg risk
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between">
                    <span className="text-xl font-black text-slate-900">{p.value.toLocaleString()}</span>
                    <span className="text-xs font-bold text-slate-600">{p.revenue_formatted}</span>
                  </div>
                  <p className="text-[10px] text-slate-500 mt-1 line-clamp-2 leading-tight">
                    {p.description}
                  </p>
                </div>
              ))}
            </div>

            {/* Visual Bar representation */}
            <div style={{ width: '100%', height: 140, minHeight: 140 }}>
              <ResponsiveContainer width="100%" height={140} initialDimension={{ width: 680, height: 140 }}>
                <BarChart
                  data={riskData?.priority_breakdown || []}
                  layout="vertical"
                  margin={{ top: 5, right: 30, left: 60, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E2E8F0" />
                  <XAxis type="number" tick={{ fontSize: 11, fill: '#64748B' }} />
                  <YAxis 
                    dataKey="name" 
                    type="category" 
                    tick={{ fontSize: 11, fontWeight: 600, fill: '#1E293B' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip 
                    formatter={(val, name, props) => [
                      `${val.toLocaleString()} accounts (${props.payload.revenue_formatted} historical revenue)`,
                      props.payload.full_name
                    ]}
                  />
                  <Bar dataKey="value" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                    {riskData?.priority_breakdown?.map((entry, index) => (
                      <Cell key={`bar-${index}`} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      </div>

      {/* 5. 2D Risk Matrices: Value Tier, Industry, Plan Tier */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Risk by Value Tier */}
        <ChartCard
          title="Risk by Value Tier"
          subtitle="Cross-tabulation: High ($13.2k+), Medium, and Low historical revenue"
        >
          <div style={{ width: '100%', height: 230, minHeight: 230 }}>
            <ResponsiveContainer width="100%" height={230} initialDimension={{ width: 340, height: 230 }}>
              <BarChart
                data={riskData?.risk_by_value_tier || []}
                margin={{ top: 15, right: 15, left: -10, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip content={<StackedTooltip />} />
                <Legend iconType="circle" wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Bar dataKey="low" name="Low Risk" stackId="a" fill={PALETTE.teal} isAnimationActive={false} />
                <Bar dataKey="medium" name="Medium Risk" stackId="a" fill={PALETTE.amber} isAnimationActive={false} />
                <Bar dataKey="high" name="High Risk" stackId="a" fill={PALETTE.red} radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-[10px] text-slate-500 text-center mt-2">
            Priority 1 accounts = Intersection of <strong className="text-red-600">High Risk (43)</strong> &amp; <strong className="text-blue-700">High Value</strong>.
          </p>
        </ChartCard>

        {/* Risk by Plan Tier */}
        <ChartCard
          title="Risk by Plan Tier"
          subtitle="Model risk distribution across subscription contract levels"
        >
          <div style={{ width: '100%', height: 230, minHeight: 230 }}>
            <ResponsiveContainer width="100%" height={230} initialDimension={{ width: 340, height: 230 }}>
              <BarChart
                data={riskData?.risk_by_plan_tier || []}
                margin={{ top: 15, right: 15, left: -10, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip content={<StackedTooltip />} />
                <Legend iconType="circle" wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Bar dataKey="low" name="Low Risk" stackId="a" fill={PALETTE.teal} isAnimationActive={false} />
                <Bar dataKey="medium" name="Medium Risk" stackId="a" fill={PALETTE.amber} isAnimationActive={false} />
                <Bar dataKey="high" name="High Risk" stackId="a" fill={PALETTE.red} radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-[10px] text-slate-500 text-center mt-2">
            Business and Team tiers hold substantial enterprise value requiring targeted intervention.
          </p>
        </ChartCard>

        {/* Risk by Industry (Top Sectors) */}
        <ChartCard
          title="Risk by Industry"
          subtitle="Risk composition across key customer vertical segments"
        >
          <div style={{ width: '100%', height: 230, minHeight: 230 }}>
            <ResponsiveContainer width="100%" height={230} initialDimension={{ width: 340, height: 230 }}>
              <BarChart
                data={(riskData?.risk_by_industry || []).slice(0, 5)}
                margin={{ top: 15, right: 15, left: -10, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="category" tick={{ fontSize: 10, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip content={<StackedTooltip />} />
                <Legend iconType="circle" wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Bar dataKey="low" name="Low Risk" stackId="a" fill={PALETTE.teal} isAnimationActive={false} />
                <Bar dataKey="medium" name="Medium Risk" stackId="a" fill={PALETTE.amber} isAnimationActive={false} />
                <Bar dataKey="high" name="High Risk" stackId="a" fill={PALETTE.red} radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-[10px] text-slate-500 text-center mt-2">
            Top 5 industries ranked by raw count of high-risk customer accounts.
          </p>
        </ChartCard>
      </div>

      {/* 6. Section D: Customer Retention Directory Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        {/* Table Header & Controls */}
        <div className="p-5 border-b border-slate-200 space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <span>Customer Retention Directory</span>
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
                  {filteredCustomers.length.toLocaleString()} matching
                </span>
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Individual account risk records with model predictions, value categorization, and historical revenue.
              </p>
            </div>

            {/* Real-time Search Box */}
            <div className="relative w-full md:w-72">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Search Org ID, industry, plan..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setCurrentPage(1);
                }}
                className="w-full pl-9 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-300 rounded-lg text-slate-800 placeholder-slate-400 focus:outline-hidden focus:ring-1 focus:ring-blue-500 hover:border-blue-400"
              />
            </div>
          </div>

          {/* Quick-filter Segmentation Tabs */}
          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
            <span className="text-xs font-semibold text-slate-500 mr-1">Quick Views:</span>
            {[
              { id: 'All', label: 'All Accounts', count: riskData?.kpis?.total_customers },
              { id: 'Priority 1', label: 'Priority 1 (Urgent Focus)', count: riskData?.kpis?.priority1_customers, color: 'text-red-700 bg-red-50 border-red-200' },
              { id: 'Priority 2', label: 'Priority 2 (Review)', count: riskData?.kpis?.priority2_customers, color: 'text-amber-700 bg-amber-50 border-amber-200' },
              { id: 'Priority 3', label: 'Priority 3 (Standard)', count: riskData?.kpis?.priority3_customers, color: 'text-teal-700 bg-teal-50 border-teal-200' },
              { id: 'High Risk', label: 'High Risk Only', count: riskData?.kpis?.high_risk_customers, color: 'text-rose-700 bg-rose-50 border-rose-200' }
            ].map((tab) => {
              const active = directoryTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => {
                    setDirectoryTab(tab.id);
                    setCurrentPage(1);
                  }}
                  className={`text-xs px-3 py-1.5 rounded-lg font-semibold transition-all cursor-pointer border ${
                    active
                      ? 'bg-[#0F172A] text-white border-[#0F172A] shadow-xs'
                      : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {tab.label} {tab.count !== undefined ? `(${tab.count})` : ''}
                </button>
              );
            })}
          </div>
        </div>

        {/* Directory Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-600">
            <thead className="bg-slate-50 text-slate-700 text-[11px] font-bold uppercase tracking-wider border-b border-slate-200">
              <tr>
                <th 
                  onClick={() => handleSort('organization_id')}
                  className="py-3 px-4 cursor-pointer hover:bg-slate-100 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Account ID</span>
                    <ArrowUpDown size={12} className="text-slate-400" />
                  </div>
                </th>
                <th 
                  onClick={() => handleSort('industry')}
                  className="py-3 px-4 cursor-pointer hover:bg-slate-100 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Industry / Plan</span>
                    <ArrowUpDown size={12} className="text-slate-400" />
                  </div>
                </th>
                <th 
                  onClick={() => handleSort('predicted_churn_probability')}
                  className="py-3 px-4 cursor-pointer hover:bg-slate-100 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Predicted Churn Risk</span>
                    <ArrowUpDown size={12} className="text-slate-400" />
                  </div>
                </th>
                <th 
                  onClick={() => handleSort('risk_category')}
                  className="py-3 px-4 cursor-pointer hover:bg-slate-100 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Risk Category</span>
                    <ArrowUpDown size={12} className="text-slate-400" />
                  </div>
                </th>
                <th 
                  onClick={() => handleSort('historical_paid_revenue')}
                  className="py-3 px-4 cursor-pointer hover:bg-slate-100 transition-colors text-right"
                >
                  <div className="flex items-center justify-end gap-1.5">
                    <span>Historical Paid Revenue</span>
                    <ArrowUpDown size={12} className="text-slate-400" />
                  </div>
                </th>
                <th 
                  onClick={() => handleSort('value_tier')}
                  className="py-3 px-4 cursor-pointer hover:bg-slate-100 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Value Tier</span>
                    <ArrowUpDown size={12} className="text-slate-400" />
                  </div>
                </th>
                <th 
                  onClick={() => handleSort('priority_group')}
                  className="py-3 px-4 cursor-pointer hover:bg-slate-100 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Priority Group</span>
                    <ArrowUpDown size={12} className="text-slate-400" />
                  </div>
                </th>
                <th className="py-3 px-4 text-center">Observed Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan="8" className="py-12 text-center text-slate-400">
                    <div className="flex items-center justify-center gap-2">
                      <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                      <span>Loading customer directory records...</span>
                    </div>
                  </td>
                </tr>
              ) : paginatedCustomers.length === 0 ? (
                <tr>
                  <td colSpan="8" className="py-12 text-center text-slate-400">
                    No customers match the current filter and search criteria.
                  </td>
                </tr>
              ) : (
                paginatedCustomers.map((cust) => {
                  const prob = cust.predicted_churn_probability;
                  const probPct = (prob * 100).toFixed(1);

                  // Risk badge styling
                  let riskBadgeColor = 'bg-slate-100 text-slate-700 border-slate-200';
                  if (cust.risk_category === 'High') {
                    riskBadgeColor = 'bg-rose-50 text-rose-700 border-rose-200';
                  } else if (cust.risk_category === 'Medium') {
                    riskBadgeColor = 'bg-amber-50 text-amber-700 border-amber-200';
                  } else if (cust.risk_category === 'Low') {
                    riskBadgeColor = 'bg-emerald-50 text-emerald-700 border-emerald-200';
                  }

                  // Priority badge styling
                  let pBadgeColor = 'bg-slate-100 text-slate-700 border-slate-200';
                  if (cust.priority_group.includes('Priority 1')) {
                    pBadgeColor = 'bg-red-50 text-red-700 border-red-200 font-bold';
                  } else if (cust.priority_group.includes('Priority 2')) {
                    pBadgeColor = 'bg-amber-50 text-amber-700 border-amber-200';
                  } else if (cust.priority_group.includes('Priority 3')) {
                    pBadgeColor = 'bg-emerald-50 text-emerald-700 border-emerald-200';
                  }

                  // Value Tier badge
                  let valBadgeColor = 'bg-slate-100 text-slate-700 border-slate-200';
                  if (cust.value_tier === 'High') {
                    valBadgeColor = 'bg-blue-50 text-blue-700 border-blue-200 font-semibold';
                  }

                  return (
                    <tr key={cust.organization_id} className="hover:bg-slate-50/80 transition-colors">
                      {/* Org ID */}
                      <td className="py-3 px-4 font-mono font-bold text-slate-900">
                        #{cust.organization_id}
                      </td>

                      {/* Industry & Plan */}
                      <td className="py-3 px-4">
                        <div className="font-semibold text-slate-800">{cust.industry}</div>
                        <div className="text-[11px] text-slate-400 capitalize">{cust.plan_tier} Plan • {cust.country}</div>
                      </td>

                      {/* Predicted Churn Risk with Progress Bar */}
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <span className={`font-mono font-bold text-xs ${
                            prob >= 0.6 ? 'text-red-600' : prob >= 0.3 ? 'text-amber-600' : 'text-emerald-600'
                          }`}>
                            {probPct}%
                          </span>
                          <div className="w-16 h-1.5 bg-slate-200 rounded-full overflow-hidden">
                            <div 
                              className={`h-full rounded-full ${
                                prob >= 0.6 ? 'bg-red-500' : prob >= 0.3 ? 'bg-amber-500' : 'bg-emerald-500'
                              }`}
                              style={{ width: `${Math.min(100, Math.max(5, prob * 100))}%` }}
                            />
                          </div>
                        </div>
                      </td>

                      {/* Risk Category */}
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border ${riskBadgeColor}`}>
                          {cust.risk_category} Risk
                        </span>
                      </td>

                      {/* Historical Paid Revenue */}
                      <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                        {cust.historical_paid_revenue_formatted}
                      </td>

                      {/* Value Tier */}
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] border ${valBadgeColor}`}>
                          {cust.value_tier} Value
                        </span>
                      </td>

                      {/* Priority Group */}
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-[11px] border ${pBadgeColor}`}>
                          {cust.priority_group.split(' - ')[0]}
                        </span>
                      </td>

                      {/* Observed Status */}
                      <td className="py-3 px-4 text-center">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                          cust.actual_churn === 1 
                            ? 'bg-rose-100 text-rose-800' 
                            : 'bg-emerald-100 text-emerald-800'
                        }`}>
                          {cust.actual_churn === 1 ? 'Churned' : 'Retained'}
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination & Row Summary Footer */}
        <div className="p-4 bg-slate-50 border-t border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-600">
          <div>
            Showing <strong className="text-slate-900">{filteredCustomers.length > 0 ? (currentPage - 1) * rowsPerPage + 1 : 0}</strong> to{' '}
            <strong className="text-slate-900">{Math.min(currentPage * rowsPerPage, filteredCustomers.length)}</strong> of{' '}
            <strong className="text-slate-900">{filteredCustomers.length.toLocaleString()}</strong> accounts
          </div>

          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
              disabled={currentPage === 1}
              className="p-1.5 rounded-lg border border-slate-300 bg-white text-slate-600 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              <ChevronLeft size={14} />
            </button>
            <span className="px-3 py-1 font-semibold text-slate-700 bg-white border border-slate-300 rounded-lg">
              Page {currentPage} of {totalPages}
            </span>
            <button
              onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
              disabled={currentPage === totalPages}
              className="p-1.5 rounded-lg border border-slate-300 bg-white text-slate-600 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              <ChevronRight size={14} />
            </button>
          </div>
        </div>
      </div>

      {/* 7. Section E: Actionable Retention Protocols */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs">
        <div className="flex items-center gap-2 mb-4">
          <Sparkles className="text-blue-600" size={18} />
          <h2 className="text-base font-bold text-slate-900">
            Actionable Retention Playbooks by Priority Group
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {riskData?.protocols?.map((protocol, idx) => {
            const isP1 = protocol.priority_tier.includes('Priority 1');
            const isP2 = protocol.priority_tier.includes('Priority 2');
            return (
              <div 
                key={idx}
                className={`p-4 rounded-xl border transition-all ${
                  isP1 
                    ? 'border-red-200 bg-red-50/40' 
                    : isP2 
                    ? 'border-amber-200 bg-amber-50/40' 
                    : 'border-teal-200 bg-teal-50/40'
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <h3 className={`text-xs font-bold ${
                    isP1 ? 'text-red-800' : isP2 ? 'text-amber-800' : 'text-teal-800'
                  }`}>
                    {protocol.priority_tier}
                  </h3>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white text-slate-700 border border-slate-200">
                    {protocol.target_accounts} Accounts
                  </span>
                </div>
                <div className="flex items-baseline gap-2 mb-3">
                  <span className="text-base font-black text-slate-900">{protocol.revenue_at_stake_formatted}</span>
                  <span className="text-xs text-slate-500">historical revenue at stake</span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">
                  {protocol.recommended_action}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      {/* 8. Section F: Methodological Notes & Transparency Disclaimers */}
      <div className="bg-slate-50 rounded-xl border border-slate-200 p-5 text-xs text-slate-600 space-y-3">
        <div className="flex items-center gap-2 text-slate-800 font-bold">
          <FileText size={16} className="text-slate-600" />
          <span>Analytical Methodology &amp; Data Integrity Disclaimers</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
          <div className="space-y-1">
            <p className="font-semibold text-slate-700">1. Risk Category Definition</p>
            <p className="text-slate-500 text-[11px] leading-relaxed">
              {riskData?.methodology?.risk_definition || 'Model-estimated probabilities categorized into Low (<30%), Medium (30-60%), and High (≥60%).'}
            </p>
          </div>
          <div className="space-y-1">
            <p className="font-semibold text-slate-700">2. Economic Value Cutoff</p>
            <p className="text-slate-500 text-[11px] leading-relaxed">
              {riskData?.methodology?.value_definition || 'High Value represents the cohort top quartile (≥$13,196). Medium and Low value represent the remaining 75% distribution.'}
            </p>
          </div>
          <div className="space-y-1">
            <p className="font-semibold text-slate-700">3. Historical Revenue vs. Predicted CLV</p>
            <p className="text-slate-500 text-[11px] leading-relaxed">
              {riskData?.methodology?.revenue_vs_clv || 'Historical Paid Revenue reflects audited cumulative invoicing to date and is strictly distinguished from future customer lifetime value.'}
            </p>
          </div>
          <div className="space-y-1">
            <p className="font-semibold text-slate-700">4. Predictive Probabilities vs. Observed Outcomes</p>
            <p className="text-slate-500 text-[11px] leading-relaxed">
              {riskData?.methodology?.prediction_vs_outcome || 'Predicted churn probabilities reflect statistical risk estimation as of 30-Sep-2025; they do not represent deterministic cancellations.'}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
