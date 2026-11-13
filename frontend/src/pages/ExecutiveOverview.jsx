import React, { useState, useMemo } from 'react';
import { 
  Users, 
  TrendingDown, 
  AlertTriangle, 
  Crown, 
  DollarSign, 
  Activity, 
  Search, 
  ArrowUpDown, 
  ArrowUp, 
  ArrowDown, 
  ChevronLeft, 
  ChevronRight, 
  AlertCircle, 
  CheckCircle2, 
  Sparkles, 
  Info 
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
  CartesianGrid
} from 'recharts';
import KPICard from '../components/common/KPICard';
import ChartCard from '../components/common/ChartCard';
import FilterBar from '../components/layout/FilterBar';

/**
 * Custom Tooltip for Risk Distribution Donut Chart
 */
function RiskTooltip({ active, payload }) {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-[#0F172A] text-white p-3 rounded-lg shadow-xl border border-slate-700 text-xs">
        <div className="flex items-center gap-2 mb-1">
          <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: data.color }} />
          <span className="font-bold text-sm">{data.name} Risk</span>
        </div>
        <p className="text-slate-300">
          Accounts: <span className="font-bold text-white">{data.value.toLocaleString()}</span>
        </p>
        <p className="text-slate-300">
          Cohort Share: <span className="font-bold text-white">{data.percentage}%</span>
        </p>
        <p className="text-[10px] text-slate-400 mt-1 pt-1 border-t border-slate-700">
          {data.name === 'High' && 'Model Churn Probability ≥ 60%'}
          {data.name === 'Medium' && 'Model Churn Probability 30% - 60%'}
          {data.name === 'Low' && 'Model Churn Probability < 30%'}
        </p>
      </div>
    );
  }
  return null;
}

/**
 * Custom Tooltip for Priority Groups Horizontal Bar Chart
 */
function PriorityTooltip({ active, payload }) {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-[#0F172A] text-white p-3 rounded-lg shadow-xl border border-slate-700 text-xs">
        <div className="flex items-center gap-2 mb-1">
          <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: data.color }} />
          <span className="font-bold text-sm">{data.name}</span>
        </div>
        <p className="text-slate-300">
          Customer Count: <span className="font-bold text-white">{data.value.toLocaleString()}</span>
        </p>
        <p className="text-slate-300">
          Cohort Share: <span className="font-bold text-white">{data.percentage}%</span>
        </p>
        <p className="text-[10px] text-slate-400 mt-1 pt-1 border-t border-slate-700">
          {data.name === 'Priority 1' && 'High Risk (≥60%) & High Value (≥$13,196)'}
          {data.name === 'Priority 2' && 'Medium Risk or Medium Value accounts under review'}
          {data.name === 'Priority 3' && 'Low Risk accounts with stable retention profile'}
        </p>
      </div>
    );
  }
  return null;
}

/**
 * Custom Tooltip for Observed Churn Column Chart
 */
function ChurnTooltip({ active, payload }) {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-[#0F172A] text-white p-3 rounded-lg shadow-xl border border-slate-700 text-xs">
        <div className="flex items-center gap-2 mb-1">
          <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: data.color }} />
          <span className="font-bold text-sm">{data.name} Status</span>
        </div>
        <p className="text-slate-300">
          Customers: <span className="font-bold text-white">{data.value.toLocaleString()}</span>
        </p>
        <p className="text-slate-300">
          Percentage: <span className="font-bold text-white">{data.percentage}%</span>
        </p>
        <p className="text-[10px] text-slate-400 mt-1 pt-1 border-t border-slate-700">
          Snapshot as of 30-Sep-2025 (90-day evaluation window)
        </p>
      </div>
    );
  }
  return null;
}

export default function ExecutiveOverview({
  filters,
  filterOptions,
  onFilterChange,
  onResetFilters,
  summaryData,
  loading,
  error,
  onRetry
}) {
  // Table search, sorting, and pagination
  const [searchTerm, setSearchTerm] = useState('');
  const [sortField, setSortField] = useState('predicted_churn_probability');
  const [sortAscending, setSortAscending] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 10;

  const kpis = summaryData?.kpis;
  const insights = summaryData?.insights;
  const rawPriority1 = summaryData?.top_priority1_customers;

  // Filter & sort Priority 1 customers
  const filteredAndSortedCustomers = useMemo(() => {
    let result = Array.isArray(rawPriority1) ? [...rawPriority1] : [];

    // Search filter (Customer ID, Industry, Plan Tier)
    if (searchTerm.trim()) {
      const q = searchTerm.trim().toLowerCase();
      result = result.filter(cust => 
        String(cust.organization_id).includes(q) ||
        cust.industry.toLowerCase().includes(q) ||
        cust.plan_tier.toLowerCase().includes(q)
      );
    }

    // Sort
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
  }, [rawPriority1, searchTerm, sortField, sortAscending]);

  // Pagination calculation
  const totalItems = filteredAndSortedCustomers.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  const paginatedCustomers = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredAndSortedCustomers.slice(start, start + pageSize);
  }, [filteredAndSortedCustomers, currentPage, pageSize]);

  // Adjust current page if out of bounds
  if (currentPage > totalPages && totalPages > 0) {
    setCurrentPage(totalPages);
  }

  const handleSort = (field) => {
    if (sortField === field) {
      setSortAscending(!sortAscending);
    } else {
      setSortField(field);
      setSortAscending(false); // default desc for new field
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

  return (
    <div className="space-y-6">
      {/* 1. Global Slicers Filter Bar */}
      <FilterBar
        filters={filters}
        filterOptions={filterOptions}
        onFilterChange={onFilterChange}
        onResetFilters={onResetFilters}
        totalMatching={kpis?.total_customers}
      />

      {/* Error Banner with Retry */}
      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <AlertCircle size={20} className="text-red-600 shrink-0" />
            <div className="text-xs">
              <p className="font-bold">Backend Communication Notice</p>
              <p className="mt-0.5 text-red-700">{error}</p>
            </div>
          </div>
          {onRetry && (
            <button
              onClick={onRetry}
              className="text-xs font-semibold px-3 py-1.5 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors cursor-pointer"
            >
              Retry Connection
            </button>
          )}
        </div>
      )}

      {/* 2. Six Standardized KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-4">
        <KPICard
          title="Total Customers"
          value={loading ? '...' : (kpis ? kpis.total_customers.toLocaleString() : '1,918')}
          subtext="Monitored active cohort"
          color="#1E3A8A"
          icon={Users}
        />
        <KPICard
          title="Observed Churn Rate"
          value={loading ? '...' : (kpis ? kpis.observed_churn_pct : '20.13%')}
          subtext={kpis ? `${kpis.churned_customers.toLocaleString()} of ${kpis.total_customers.toLocaleString()} churned` : '386 of 1,918 churned'}
          color="#EF4444"
          badgeText="Ground Truth"
          badgeColor="#EF4444"
          icon={TrendingDown}
        />
        <KPICard
          title="High-Risk Customers"
          value={loading ? '...' : (kpis ? kpis.high_risk_customers.toLocaleString() : '449')}
          subtext={kpis ? `${kpis.high_risk_pct} of cohort (Prob ≥ 60%)` : '23.41% of cohort'}
          color="#F59E0B"
          icon={AlertTriangle}
        />
        <KPICard
          title="Priority 1 Customers"
          value={loading ? '...' : (kpis ? kpis.priority1_customers.toLocaleString() : '43')}
          subtext="High Risk & High Value accounts"
          color="#EF4444"
          badgeText="Urgent"
          badgeColor="#EF4444"
          icon={Crown}
        />
        <KPICard
          title="Historical Paid Revenue"
          value={loading ? '...' : (kpis ? kpis.historical_paid_revenue_formatted : '$19.24M')}
          subtext="Cumulative paid revenue"
          color="#10B981"
          icon={DollarSign}
        />
        <KPICard
          title="Avg Churn Probability"
          value={loading ? '...' : (kpis ? kpis.average_churn_probability_pct : '43.81%')}
          subtext="Gradient Boosting estimate"
          color="#3B82F6"
          icon={Activity}
        />
      </div>

      {/* 3. Three Analytical Charts (Recharts) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Chart A: Customer Risk Distribution (Donut Chart) */}
        <ChartCard
          title="Customer Risk Distribution"
          subtitle="Model prediction tiers (Low <30%, Med 30-60%, High ≥60%)"
          badge="Donut"
          height="h-68"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading distribution...
            </div>
          ) : (summaryData?.risk_distribution && summaryData.risk_distribution.length > 0) ? (
            <div className="w-full h-full flex flex-col justify-between">
              <div style={{ width: '100%', height: 175, minHeight: 175 }}>
                <ResponsiveContainer width="100%" height={175} initialDimension={{ width: 360, height: 175 }}>
                  <PieChart>
                    <Pie
                      data={summaryData.risk_distribution}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={48}
                      outerRadius={76}
                      paddingAngle={3}
                      isAnimationActive={false}
                    >
                      {summaryData.risk_distribution.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} stroke="#FFFFFF" strokeWidth={2} />
                      ))}
                    </Pie>
                    <Tooltip content={<RiskTooltip />} />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              {/* Custom Legend Below Chart */}
              <div className="grid grid-cols-3 gap-1 pt-2 border-t border-slate-100 text-[11px]">
                {summaryData.risk_distribution.map((seg) => (
                  <div key={seg.name} className="flex flex-col items-center text-center">
                    <div className="flex items-center gap-1 font-semibold text-slate-700">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: seg.color }} />
                      <span>{seg.name}</span>
                    </div>
                    <span className="text-xs font-bold text-slate-900 mt-0.5">
                      {seg.value.toLocaleString()}
                    </span>
                    <span className="text-[10px] text-slate-500">
                      {seg.percentage}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data for selected filters</div>
          )}
        </ChartCard>

        {/* Chart B: Customers by Priority Group (Horizontal Bar Chart) */}
        <ChartCard
          title="Customers by Priority Group"
          subtitle="Risk x Economic Value prioritization"
          badge="Horizontal Bar"
          height="h-68"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading priority groups...
            </div>
          ) : (summaryData?.priority_groups && summaryData.priority_groups.length > 0) ? (
            <div className="w-full h-full flex flex-col justify-between">
              <div style={{ width: '100%', height: 175, minHeight: 175 }}>
                <ResponsiveContainer width="100%" height={175} initialDimension={{ width: 360, height: 175 }}>
                  <BarChart
                    data={summaryData.priority_groups}
                    layout="vertical"
                    margin={{ top: 5, right: 30, left: 15, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E2E8F0" />
                    <XAxis 
                      type="number" 
                      tick={{ fontSize: 10, fill: '#64748B' }} 
                      axisLine={{ stroke: '#CBD5E1' }}
                    />
                    <YAxis 
                      type="category" 
                      dataKey="name" 
                      tick={{ fontSize: 11, fill: '#1E293B', fontWeight: 600 }} 
                      axisLine={{ stroke: '#CBD5E1' }}
                      width={68}
                    />
                    <Tooltip content={<PriorityTooltip />} />
                    <Bar dataKey="value" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                      {summaryData.priority_groups.map((entry, index) => (
                        <Cell key={`prio-cell-${index}`} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Priority Groups Summary Bar */}
              <div className="grid grid-cols-3 gap-1 pt-2 border-t border-slate-100 text-[11px]">
                {summaryData.priority_groups.map((seg) => (
                  <div key={seg.name} className="flex flex-col items-center text-center">
                    <div className="flex items-center gap-1 font-semibold text-slate-700">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: seg.color }} />
                      <span>{seg.name}</span>
                    </div>
                    <span className="text-xs font-bold text-slate-900 mt-0.5">
                      {seg.value.toLocaleString()}
                    </span>
                    <span className="text-[10px] text-slate-500">
                      {seg.percentage}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data for selected filters</div>
          )}
        </ChartCard>

        {/* Chart C: Observed Churn Status (Column Chart) */}
        <ChartCard
          title="Observed Churn Status"
          subtitle="Ground-truth 90-day outcome (Snapshot: 30-Sep-2025)"
          badge="Column"
          height="h-68"
        >
          {loading ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
              Loading churn status...
            </div>
          ) : (summaryData?.churn_status && summaryData.churn_status.length > 0) ? (
            <div className="w-full h-full flex flex-col justify-between">
              <div style={{ width: '100%', height: 175, minHeight: 175 }}>
                <ResponsiveContainer width="100%" height={175} initialDimension={{ width: 360, height: 175 }}>
                  <BarChart
                    data={summaryData.churn_status}
                    margin={{ top: 10, right: 20, left: 10, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                    <XAxis 
                      dataKey="name" 
                      tick={{ fontSize: 11, fill: '#1E293B', fontWeight: 600 }} 
                      axisLine={{ stroke: '#CBD5E1' }}
                    />
                    <YAxis 
                      tick={{ fontSize: 10, fill: '#64748B' }} 
                      axisLine={{ stroke: '#CBD5E1' }}
                    />
                    <Tooltip content={<ChurnTooltip />} />
                    <Bar dataKey="value" radius={[4, 4, 0, 0]} barSize={42} isAnimationActive={false}>
                      {summaryData.churn_status.map((entry, index) => (
                        <Cell key={`churn-cell-${index}`} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Churn Status Legend */}
              <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100 text-[11px]">
                {summaryData.churn_status.map((seg) => (
                  <div key={seg.name} className="flex flex-col items-center text-center">
                    <div className="flex items-center gap-1 font-semibold text-slate-700">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: seg.color }} />
                      <span>{seg.name}</span>
                    </div>
                    <span className="text-xs font-bold text-slate-900 mt-0.5">
                      {seg.value.toLocaleString()}
                    </span>
                    <span className="text-[10px] text-slate-500">
                      {seg.percentage}% of cohort
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-400">No data for selected filters</div>
          )}
        </ChartCard>
      </div>

      {/* 4. Bottom Section: Priority 1 Customer Table (2 cols) & Executive Insights (1 col) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Priority 1 Retention Action List (2 cols) */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between">
          <div>
            {/* Table Header and Controls */}
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-slate-100 gap-3 mb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-slate-900 tracking-tight">
                    Priority 1 Retention Action List
                  </h3>
                  <span className="text-[11px] font-bold px-2 py-0.5 bg-red-100 text-red-800 rounded-full">
                    {totalItems} {totalItems === 1 ? 'Account' : 'Accounts'}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  High Churn Risk (≥ 60%) and High Economic Value (≥ $13,196 75th percentile)
                </p>
              </div>

              {/* Table Search Input */}
              <div className="relative min-w-[220px]">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search ID, industry, plan..."
                  value={searchTerm}
                  onChange={(e) => {
                    setSearchTerm(e.target.value);
                    setCurrentPage(1);
                  }}
                  className="w-full text-xs pl-8 pr-3 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-slate-800 focus:outline-hidden focus:ring-1 focus:ring-blue-500 focus:bg-white"
                />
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
                      onClick={() => handleSort('predicted_churn_probability')}
                      className="py-2.5 px-3 font-semibold text-right cursor-pointer select-none hover:bg-slate-800 transition-colors"
                    >
                      <span>Churn Probability</span>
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
                      <span>Value Tier</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loading ? (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-slate-400">
                        <div className="flex items-center justify-center gap-2">
                          <Activity size={16} className="animate-spin text-blue-600" />
                          <span>Loading customer accounts...</span>
                        </div>
                      </td>
                    </tr>
                  ) : paginatedCustomers.length > 0 ? (
                    paginatedCustomers.map((cust) => {
                      const prob = cust.predicted_churn_probability;
                      const isVeryHigh = prob >= 0.70;
                      return (
                        <tr 
                          key={cust.organization_id} 
                          className="hover:bg-slate-50 transition-colors group"
                        >
                          <td className="py-2.5 px-3 font-mono font-bold text-slate-800">
                            #{cust.organization_id}
                          </td>
                          <td className="py-2.5 px-3 text-slate-700 font-medium">
                            {cust.industry}
                          </td>
                          <td className="py-2.5 px-3 text-slate-600">
                            <span className="inline-block px-2 py-0.5 text-[11px] font-medium rounded-md bg-slate-100 text-slate-700">
                              {cust.plan_tier}
                            </span>
                          </td>
                          <td className="py-2.5 px-3 text-right">
                            <span className={`inline-flex items-center gap-1 font-bold px-2 py-0.5 rounded-full text-[11px] ${
                              isVeryHigh ? 'bg-red-100 text-red-800' : 'bg-amber-100 text-amber-800'
                            }`}>
                              <span className={`w-1.5 h-1.5 rounded-full ${isVeryHigh ? 'bg-red-600' : 'bg-amber-600'}`} />
                              {cust.churn_probability_pct}
                            </span>
                          </td>
                          <td className="py-2.5 px-3 text-right font-semibold text-slate-900">
                            {cust.historical_paid_revenue_formatted}
                          </td>
                          <td className="py-2.5 px-3 text-center">
                            <span className="inline-block px-2 py-0.5 text-[10px] font-bold rounded-full bg-blue-100 text-blue-800">
                              {cust.value_tier}
                            </span>
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-slate-500">
                        <div className="flex flex-col items-center justify-center gap-1">
                          <p className="font-semibold text-slate-700">No Priority 1 customers match criteria</p>
                          <p className="text-[11px] text-slate-400">
                            {searchTerm ? `No results found for "${searchTerm}".` : 'Try clearing global slicers to view Priority 1 accounts.'}
                          </p>
                          {searchTerm && (
                            <button
                              onClick={() => setSearchTerm('')}
                              className="mt-2 text-xs text-blue-600 hover:underline font-semibold cursor-pointer"
                            >
                              Clear search query
                            </button>
                          )}
                        </div>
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
                of <strong className="text-slate-800">{totalItems}</strong> Priority 1 accounts
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                  disabled={currentPage === 1}
                  className="px-2.5 py-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1 cursor-pointer font-medium"
                >
                  <ChevronLeft size={14} /> Previous
                </button>

                <div className="flex items-center gap-1">
                  {Array.from({ length: totalPages }, (_, i) => i + 1).map(page => (
                    <button
                      key={page}
                      onClick={() => setCurrentPage(page)}
                      className={`w-7 h-7 rounded-md text-xs font-semibold cursor-pointer transition-colors ${
                        currentPage === page
                          ? 'bg-[#0F172A] text-white'
                          : 'text-slate-600 hover:bg-slate-100'
                      }`}
                    >
                      {page}
                    </button>
                  ))}
                </div>

                <button
                  onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                  disabled={currentPage === totalPages}
                  className="px-2.5 py-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1 cursor-pointer font-medium"
                >
                  Next <ChevronRight size={14} />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Executive Strategic Insights (1 col) */}
        <div className="bg-gradient-to-br from-white to-slate-50 rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-slate-200/80 mb-4">
              <div className="flex items-center gap-2">
                <Sparkles size={16} className="text-blue-600" />
                <h3 className="text-xs font-bold text-[#1E3A8A] uppercase tracking-wider">
                  Executive Strategic Insights
                </h3>
              </div>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-red-100 text-red-800 uppercase tracking-wider">
                Priority 1 Action
              </span>
            </div>

            <div className="space-y-4">
              {/* Insight 1: Customer Count */}
              <div>
                <p className="text-2xl font-black text-red-600 tracking-tight">
                  {insights?.priority1_count ?? 43} Priority 1 Accounts
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Dual-classified with <strong className="text-slate-800">High Churn Risk (≥ 60%)</strong> and <strong className="text-slate-800">High Economic Value (≥ $13,196)</strong>, requiring urgent executive focus.
                </p>
              </div>

              {/* Insight 2: Revenue at Risk */}
              <div className="pt-3 border-t border-slate-200/60">
                <p className="text-2xl font-black text-[#0F172A] tracking-tight">
                  {insights?.priority1_revenue_formatted ?? '$893,289'}
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Represents <strong className="text-slate-800">{insights?.priority1_revenue_share_pct ?? 4.64}%</strong> of total historical cohort revenue concentrated in just {insights?.priority1_count ?? 43} organizations.
                </p>
              </div>

              {/* Insight 3: Average Churn Probability */}
              <div className="pt-3 border-t border-slate-200/60">
                <p className="text-2xl font-black text-amber-500 tracking-tight">
                  {insights?.priority1_avg_churn_prob_pct ?? '66.90%'}
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Average churn probability for Priority 1 accounts, dramatically exceeding the <strong className="text-slate-800">20.13%</strong> observed cohort baseline.
                </p>
              </div>

              {/* Retention Recommendations */}
              <div className="pt-3 border-t border-slate-200/60">
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-2">
                  Actionable Retention Protocols
                </p>
                <ul className="space-y-2 text-xs text-slate-700">
                  <li className="flex items-start gap-2">
                    <CheckCircle2 size={14} className="text-emerald-600 shrink-0 mt-0.5" />
                    <span><strong>Executive Sponsor Review:</strong> Dispatch Customer Success Directors to conduct immediate health check-ins on the top 10 accounts.</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <CheckCircle2 size={14} className="text-emerald-600 shrink-0 mt-0.5" />
                    <span><strong>Usage Intervention:</strong> Address feature adoption barriers identified by SHAP indicators (license underutilization, ticket backlog).</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <CheckCircle2 size={14} className="text-emerald-600 shrink-0 mt-0.5" />
                    <span><strong>Contract Incentives:</strong> Offer flexible multi-year renewal terms and tailored SLA tier upgrades prior to expiration.</span>
                  </li>
                </ul>
              </div>
            </div>
          </div>

          {/* Compliance & Methodology Footer */}
          <div className="mt-5 p-3 rounded-lg bg-blue-50/60 border border-blue-200/60 text-[11px] text-blue-900 flex items-start gap-2">
            <Info size={14} className="text-blue-600 shrink-0 mt-0.5" />
            <p className="leading-relaxed">
              Historical Paid Revenue represents actual collected billings. Customer IDs reflect unique entity identifiers and are never mathematically aggregated.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
