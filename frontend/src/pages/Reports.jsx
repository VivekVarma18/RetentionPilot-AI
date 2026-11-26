import React, { useCallback, useEffect, useState } from 'react';
import {
  FileBarChart2,
  FileText,
  Download,
  Printer,
  RefreshCw,
  AlertCircle,
  Loader2,
  Eye,
  X,
  TrendingDown,
  ShieldAlert,
  DollarSign,
  BrainCircuit,
  Target,
  Upload,
  LayoutDashboard,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from 'recharts';

import api from '../services/api';
import ChartCard from '../components/common/ChartCard';

const REPORT_TYPES = [
  { id: 'overview', label: 'Executive Summary', icon: LayoutDashboard },
  { id: 'churn', label: 'Customer Churn', icon: TrendingDown },
  { id: 'risk', label: 'Customer Risk', icon: ShieldAlert },
  { id: 'value', label: 'Customer Value & CLV', icon: DollarSign },
  { id: 'model', label: 'Prediction Performance', icon: BrainCircuit },
  { id: 'retention', label: 'Retention Activity', icon: Target },
  { id: 'imports', label: 'Data Import Audit', icon: Upload },
];

const REPORT_FILTER_VISIBILITY = {
  overview: { industry: true, plan: true, risk: true, value: true, dates: true },
  churn: { industry: true, plan: true, risk: true },
  risk: { source: true, batch: true, run: true, industry: true, plan: true, risk: true, value: true },
  value: { source: true, batch: true, industry: true, plan: true, risk: true, value: true },
  model: {},
  retention: { taskStatus: true, dates: true },
  imports: { batch: true, dates: true },
};

const PIE_COLORS = ['#EF4444', '#F59E0B', '#10B981', '#3B82F6', '#1E3A8A'];

export default function Reports() {
  const [reportType, setReportType] = useState('overview');
  const [filters, setFilters] = useState({
    source_type: 'baseline',
    batch_id: 'All',
    prediction_run_id: 'All',
    industry: 'All',
    plan_tier: 'All',
    risk_category: 'All',
    value_tier: 'All',
    task_status: 'All',
    date_from: '',
    date_to: '',
  });

  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [exporting, setExporting] = useState(null); // 'pdf' | 'csv' | 'preview' | null
  const [tablePage, setTablePage] = useState(1);

  // PDF Preview modal state
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState(null);
  const [pdfPreviewName, setPdfPreviewName] = useState('');

  useEffect(() => {
    return () => {
      if (pdfPreviewUrl) window.URL.revokeObjectURL(pdfPreviewUrl);
    };
  }, [pdfPreviewUrl]);

  const buildActivePayload = useCallback(() => {
    const vis = REPORT_FILTER_VISIBILITY[reportType] || {};
    const clean = (v) => (v && v !== 'All' ? v : undefined);
    return {
      report_type: reportType,
      source_type: vis.source ? filters.source_type : 'baseline',
      batch_id: vis.batch ? clean(filters.batch_id) : undefined,
      prediction_run_id: vis.run ? clean(filters.prediction_run_id) : undefined,
      industry: vis.industry ? clean(filters.industry) : undefined,
      plan_tier: vis.plan ? clean(filters.plan_tier) : undefined,
      risk_category: vis.risk ? clean(filters.risk_category) : undefined,
      value_tier: vis.value ? clean(filters.value_tier) : undefined,
      task_status: vis.taskStatus ? clean(filters.task_status) : undefined,
      date_from: vis.dates && filters.date_from ? filters.date_from : undefined,
      date_to: vis.dates && filters.date_to ? filters.date_to : undefined,
    };
  }, [reportType, filters]);

  const fetchReport = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const payload = buildActivePayload();
      const { report_type: _rt, ...queryParams } = payload;
      const data = await api.getReport(reportType, queryParams);
      setReport(data);
      setTablePage(1);
    } catch (err) {
      setError(err.message || 'Failed to generate analytics report.');
    } finally {
      setLoading(false);
    }
  }, [reportType, buildActivePayload]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) fetchReport();
    });
    return () => { active = false; };
  }, [fetchReport]);

  const handleExport = async (mode) => {
    setExporting(mode);
    setError(null);
    try {
      const payload = buildActivePayload();
      const format = mode === 'csv' ? 'csv' : 'pdf';
      const { blob, filename } = await api.fetchReportExportBlob(format, payload);
      const url = window.URL.createObjectURL(blob);

      if (mode === 'preview') {
        if (pdfPreviewUrl) window.URL.revokeObjectURL(pdfPreviewUrl);
        setPdfPreviewUrl(url);
        setPdfPreviewName(filename);
      } else {
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
      }
    } catch (err) {
      setError(err.message || `Export (${mode}) failed.`);
    } finally {
      setExporting(null);
    }
  };

  const handleResetFilters = () => {
    setFilters({
      source_type: 'baseline',
      batch_id: 'All',
      prediction_run_id: 'All',
      industry: 'All',
      plan_tier: 'All',
      risk_category: 'All',
      value_tier: 'All',
      task_status: 'All',
      date_from: '',
      date_to: '',
    });
  };

  const vis = REPORT_FILTER_VISIBILITY[reportType] || {};
  const catalog = report?.filter_options || {};
  const charts = report?.charts || {};
  const tableCols = report?.table_columns || [];
  const tableRows = report?.table_rows || [];
  const pageSize = 12;
  const totalPages = Math.max(1, Math.ceil(tableRows.length / pageSize));
  const pagedRows = tableRows.slice((tablePage - 1) * pageSize, tablePage * pageSize);

  const renderReportCharts = () => {
    if (!report) return null;

    if (reportType === 'overview') {
      const riskData = charts.risk_distribution || [];
      const valData = charts.value_segments || [];
      return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Risk Tier Allocation" subtitle="Distribution across High, Medium, and Low risk tiers" badge="Overview">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={riskData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={52} outerRadius={84} paddingAngle={3}>
                    {riskData.map((entry, idx) => (
                      <Cell key={entry.name || idx} fill={entry.color || PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val, name) => [`${val} accounts`, name]} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <ChartCard title="Historical Revenue vs. 90d CLV Forecast" subtitle="Canonical value tiers" badge="Value">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={valData} margin={{ top: 10, right: 16, left: 4, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="value_tier" tick={{ fontSize: 12 }} />
                  <YAxis tickFormatter={(v) => `$${(v / 1000000).toFixed(1)}M`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [`$${Number(v).toLocaleString()}`, undefined]} />
                  <Bar dataKey="historical_revenue" name="Historical Paid Revenue" fill="#1E3A8A" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="estimated_clv_90d_total" name="Est. 90d CLV" fill="#10B981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      );
    }

    if (reportType === 'churn') {
      const byInd = (charts.by_industry || []).map((x) => ({
        label: x.category || x.label,
        churn_pct: Number(Number(x.churn_rate_pct ?? (x.churn_rate * 100)).toFixed(2)),
      }));
      const topFeat = charts.top_model_features || [];
      return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Observed Churn Rate by Industry (%)" subtitle="Historical snapshot churn breakdown" badge="Observed">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byInd} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" unit="%" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="label" width={96} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [`${v}%`, 'Churn Rate']} />
                  <Bar dataKey="churn_pct" fill="#EF4444" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <ChartCard title="Top Statistical Churn Predictors (%)" subtitle="Associations only — non-causal SHAP / GBDT weights" badge="Model Features">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topFeat} layout="vertical" margin={{ top: 5, right: 20, left: 30, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" unit="%" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="feature" width={125} tick={{ fontSize: 10 }} />
                  <Tooltip formatter={(v) => [`${v}%`, 'Importance']} />
                  <Bar dataKey="importance_pct" fill="#1E3A8A" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      );
    }

    if (reportType === 'risk') {
      const dist = charts.risk_distribution || [];
      const hist = charts.probability_histogram || [];
      return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Churn Probability Histogram" subtitle="Distribution across predicted probability bands" badge="Probability">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={hist}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Accounts" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <ChartCard title="Risk Segmentation Split" subtitle="High (>=60%), Medium (30-60%), Low (<30%)" badge="Risk Tiers">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={dist} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={50} outerRadius={85} paddingAngle={3}>
                    {dist.map((d, i) => (
                      <Cell key={d.name || i} fill={d.color || PIE_COLORS[i % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      );
    }

    if (reportType === 'value') {
      const byInd = charts.revenue_by_industry || [];
      const cmp = charts.historical_vs_clv || [];
      return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Historical Paid Revenue by Industry" subtitle="Verified historical collections" badge="Revenue">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byInd} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="industry" width={96} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [`$${Number(v).toLocaleString()}`, undefined]} />
                  <Bar dataKey="historical_revenue" name="Historical Revenue" fill="#0F172A" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <ChartCard title="Historical Avg Revenue vs. Future CLV" subtitle="Per-account benchmark across value tiers" badge="CLV">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={cmp}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="segment_label" tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [`$${Number(v).toLocaleString()}`, undefined]} />
                  <Bar dataKey="avg_historical_revenue" name="Avg Historical" fill="#1E3A8A" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="avg_projected_clv_12m" name="Avg 12M Scenario" fill="#10B981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      );
    }

    if (reportType === 'model') {
      const cm = charts.confusion_matrix || {};
      const topFeat = charts.top_features || [];
      return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Approved Evaluation Confusion Matrix (n=384)" subtitle="Preserved benchmark of gradient_boosting_initial.pkl" badge="Holdout">
            <div className="grid grid-cols-2 gap-3 text-xs pt-2">
              <div className="p-4 rounded-lg bg-emerald-50 border border-emerald-200 text-center">
                <p className="text-[10px] font-bold uppercase text-emerald-700">True Negative (TN)</p>
                <p className="text-2xl font-extrabold text-emerald-900 mt-1">{cm.true_negative}</p>
                <p className="text-[10px] text-emerald-700 mt-0.5">Correctly retained</p>
              </div>
              <div className="p-4 rounded-lg bg-amber-50 border border-amber-200 text-center">
                <p className="text-[10px] font-bold uppercase text-amber-700">False Positive (FP)</p>
                <p className="text-2xl font-extrabold text-amber-900 mt-1">{cm.false_positive}</p>
                <p className="text-[10px] text-amber-700 mt-0.5">False alarm</p>
              </div>
              <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-center">
                <p className="text-[10px] font-bold uppercase text-red-700">False Negative (FN)</p>
                <p className="text-2xl font-extrabold text-red-900 mt-1">{cm.false_negative}</p>
                <p className="text-[10px] text-red-700 mt-0.5">Missed churn</p>
              </div>
              <div className="p-4 rounded-lg bg-blue-50 border border-blue-200 text-center">
                <p className="text-[10px] font-bold uppercase text-blue-700">True Positive (TP)</p>
                <p className="text-2xl font-extrabold text-blue-900 mt-1">{cm.true_positive}</p>
                <p className="text-[10px] text-blue-700 mt-0.5">Correctly caught churn</p>
              </div>
            </div>
          </ChartCard>
          <ChartCard title="Top 10 Model Feature Importances (%)" subtitle="Global Gradient Boosting split gain" badge="XAI">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topFeat} layout="vertical" margin={{ top: 5, right: 20, left: 30, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" unit="%" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="feature" width={125} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="importance_pct" name="Importance %" fill="#1E3A8A" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      );
    }

    if (reportType === 'retention') {
      const byStatus = charts.by_status || [];
      const byAssignee = charts.by_assignee || [];
      return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Retention Tasks by Workflow Status" subtitle="Live operational task pipeline" badge="Status">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byStatus}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar isAnimationActive={false} dataKey="value" name="Tasks" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <ChartCard title="Team Workload by Assignee" subtitle="Open vs. completed vs. overdue tasks" badge="Assignees">
            {byAssignee.length === 0 ? (
              <div className="h-[250px] flex items-center justify-center text-xs text-slate-400">
                No retention tasks assigned yet.
              </div>
            ) : (
              <div className="w-full h-[250px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={byAssignee}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="assignee" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar isAnimationActive={false} dataKey="open" name="Open" stackId="a" fill="#3B82F6" />
                    <Bar isAnimationActive={false} dataKey="resolved" name="Resolved" stackId="a" fill="#10B981" />
                    <Bar isAnimationActive={false} dataKey="overdue" name="Overdue" fill="#EF4444" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </ChartCard>
        </div>
      );
    }

    if (reportType === 'imports') {
      const byBatch = charts.by_batch || [];
      const readiness = charts.readiness || [];
      return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Imported vs. Rejected Rows per Batch" subtitle="Batch audit overview" badge="Batches">
            {byBatch.length === 0 ? (
              <div className="h-[250px] flex items-center justify-center text-xs text-slate-400">
                No import batches uploaded yet.
              </div>
            ) : (
              <div className="w-full h-[250px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={byBatch}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="batch_id" tick={{ fontSize: 10 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="imported" name="Imported" fill="#10B981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="invalid" name="Invalid" fill="#EF4444" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </ChartCard>
          <ChartCard title="Model Readiness Status" subtitle="Import batches compatible with active GBDT classifier" badge="Readiness">
            <div className="w-full h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={readiness}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="value" name="Batches" fill="#1E3A8A" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      );
    }

    return null;
  };

  return (
    <div className="space-y-6">
      {/* Header & Exports */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 print:hidden">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded bg-blue-100 text-[#1E3A8A] text-[10px] font-bold uppercase tracking-wider">
              Enterprise Reporting
            </span>
            <span className="text-xs text-slate-400">· Phase 7 Reports & Analytics</span>
          </div>
          <h1 className="text-2xl font-extrabold text-[#0F172A] tracking-tight">Reports & Analytics</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Live business reporting, print views, branded multi-page PDF generation, and formula-safe CSV exports across all platform modules.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => handleExport('preview')}
            disabled={!!exporting || loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 disabled:opacity-50"
          >
            {exporting === 'preview' ? <Loader2 size={14} className="animate-spin" /> : <Eye size={14} className="text-blue-600" />}
            <span>Preview PDF</span>
          </button>
          <button
            type="button"
            onClick={() => handleExport('pdf')}
            disabled={!!exporting || loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-xs disabled:opacity-50"
          >
            {exporting === 'pdf' ? <Loader2 size={14} className="animate-spin" /> : <FileText size={14} />}
            <span>Download PDF</span>
          </button>
          <button
            type="button"
            onClick={() => handleExport('csv')}
            disabled={!!exporting || loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#0F172A] hover:bg-slate-800 text-white text-xs font-semibold shadow-xs disabled:opacity-50"
          >
            {exporting === 'csv' ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />}
            <span>Export CSV</span>
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
          >
            <Printer size={14} />
            <span>Print View</span>
          </button>
        </div>
      </div>

      {/* Report Category Selector */}
      <div className="flex flex-wrap gap-2 print:hidden">
        {REPORT_TYPES.map((rt) => {
          const Icon = rt.icon;
          const active = reportType === rt.id;
          return (
            <button
              key={rt.id}
              type="button"
              onClick={() => setReportType(rt.id)}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold border transition-all ${
                active
                  ? 'bg-[#1E3A8A] text-white border-[#1E3A8A] shadow-xs'
                  : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon size={14} />
              <span>{rt.label}</span>
            </button>
          );
        })}
      </div>

      {/* Report-Specific Filters */}
      {Object.keys(vis).length > 0 && (
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-3 print:hidden">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
              Active Report Filters
            </span>
            <button
              type="button"
              onClick={handleResetFilters}
              className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 hover:text-slate-900"
            >
              <RefreshCw size={12} /> Reset Filters
            </button>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
            {vis.source && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Source</label>
                <select
                  value={filters.source_type}
                  onChange={(e) => setFilters((f) => ({ ...f, source_type: e.target.value, batch_id: 'All', prediction_run_id: 'All' }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="baseline">Baseline (1,918)</option>
                  <option value="imported">Imported Batches</option>
                </select>
              </div>
            )}
            {vis.batch && (filters.source_type === 'imported' || reportType === 'imports') && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Import Batch</label>
                <select
                  value={filters.batch_id}
                  onChange={(e) => setFilters((f) => ({ ...f, batch_id: e.target.value }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="All">All Batches</option>
                  {(catalog.batches || []).map((b) => (
                    <option key={b.batch_id} value={b.batch_id}>{b.filename} ({b.imported_rows})</option>
                  ))}
                </select>
              </div>
            )}
            {vis.run && filters.source_type === 'imported' && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Prediction Run</label>
                <select
                  value={filters.prediction_run_id}
                  onChange={(e) => setFilters((f) => ({ ...f, prediction_run_id: e.target.value }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="All">All Runs</option>
                  {(catalog.prediction_runs || []).map((r) => (
                    <option key={r.run_id} value={r.run_id}>{r.run_id} ({r.success_count})</option>
                  ))}
                </select>
              </div>
            )}
            {vis.industry && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Industry</label>
                <select
                  value={filters.industry}
                  onChange={(e) => setFilters((f) => ({ ...f, industry: e.target.value }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="All">All Industries</option>
                  {(catalog.industries || []).map((x) => <option key={x} value={x}>{x}</option>)}
                </select>
              </div>
            )}
            {vis.plan && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Plan Tier</label>
                <select
                  value={filters.plan_tier}
                  onChange={(e) => setFilters((f) => ({ ...f, plan_tier: e.target.value }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="All">All Plans</option>
                  {(catalog.plan_tiers || []).map((x) => <option key={x} value={x}>{x}</option>)}
                </select>
              </div>
            )}
            {vis.risk && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Risk Category</label>
                <select
                  value={filters.risk_category}
                  onChange={(e) => setFilters((f) => ({ ...f, risk_category: e.target.value }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="All">All Risks</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                </select>
              </div>
            )}
            {vis.value && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Value Segment</label>
                <select
                  value={filters.value_tier}
                  onChange={(e) => setFilters((f) => ({ ...f, value_tier: e.target.value }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="All">All Value Tiers</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                </select>
              </div>
            )}
            {vis.taskStatus && (
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Task Status</label>
                <select
                  value={filters.task_status}
                  onChange={(e) => setFilters((f) => ({ ...f, task_status: e.target.value }))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                >
                  <option value="All">All Statuses</option>
                  {(catalog.task_statuses || []).map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
            )}
            {vis.dates && (
              <>
                <div>
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Date From</label>
                  <input
                    type="date"
                    value={filters.date_from}
                    onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value }))}
                    className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Date To</label>
                  <input
                    type="date"
                    value={filters.date_to}
                    onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value }))}
                    className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                  />
                </div>
              </>
            )}
          </div>
        </section>
      )}

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-xs text-red-800 flex items-center justify-between">
          <span className="inline-flex items-center gap-2"><AlertCircle size={16} /> {error}</span>
          <button type="button" onClick={fetchReport} className="px-3 py-1 bg-red-600 text-white rounded font-semibold">Retry</button>
        </div>
      )}

      {loading && !report ? (
        <div className="py-20 flex flex-col items-center justify-center text-slate-500">
          <Loader2 size={28} className="animate-spin text-blue-600 mb-2" />
          <p className="text-xs font-medium">Compiling analytics report...</p>
        </div>
      ) : report && (
        <div className="space-y-6">
          {/* Source & Methodology Stamp */}
          <div className="bg-[#0F172A] text-white rounded-xl p-5 flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-wider text-blue-300">
                {report.meta.source_label} · {report.meta.reporting_period}
              </p>
              <h2 className="text-lg font-extrabold mt-0.5">{report.meta.report_title}</h2>
              <p className="text-xs text-slate-300 mt-1">{report.meta.methodology_note}</p>
            </div>
            <div className="text-left md:text-right text-[11px] text-slate-300 shrink-0">
              <p>Generated: <strong className="text-white">{report.meta.generated_at}</strong></p>
              <p className="text-[10px] text-slate-400">RetentionPilot AI Verified Output</p>
            </div>
          </div>

          {/* KPI Strip */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
            {report.kpis.map((k) => (
              <div key={k.label} className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
                <p className="text-[10px] font-bold uppercase text-slate-500">{k.label}</p>
                <p className="text-xl font-extrabold text-[#0F172A] mt-1.5">{k.value}</p>
                {k.sub && <p className="text-[11px] text-slate-500 mt-1">{k.sub}</p>}
              </div>
            ))}
          </div>

          {/* Visual Summaries */}
          {renderReportCharts()}

          {/* Insights */}
          {report.insights?.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#1E3A8A]">Key Analytical Insights</h3>
              <ul className="space-y-1.5 text-xs text-slate-700">
                {report.insights.map((ins, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <CheckCircle2 size={14} className="text-emerald-600 shrink-0 mt-0.5" />
                    <span>{ins}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Data Table */}
          <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                Report Detail Table ({tableRows.length.toLocaleString()} records)
              </h3>
              <span className="text-xs text-slate-500">Exports match filtered view exactly</span>
            </div>

            {tableRows.length === 0 ? (
              <div className="py-12 px-6 text-center text-xs text-slate-500 space-y-1">
                <FileBarChart2 size={28} className="mx-auto text-slate-400" />
                <p className="font-bold text-slate-800 text-sm">No records in report scope</p>
                <p>No matching data was found for the selected report category and filters.</p>
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead className="bg-[#0F172A] text-slate-200">
                      <tr>
                        {tableCols.map((c) => (
                          <th key={c.key} className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider whitespace-nowrap">
                            {c.label}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {pagedRows.map((row, idx) => (
                        <tr key={idx} className="hover:bg-blue-50/40">
                          {tableCols.map((c) => (
                            <td key={c.key} className="px-3 py-2 text-slate-700 whitespace-nowrap">
                              {row[c.key] !== null && row[c.key] !== undefined ? String(row[c.key]) : '—'}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {totalPages > 1 && (
                  <div className="px-5 py-3 border-t border-slate-200 bg-slate-50/60 flex items-center justify-between text-xs text-slate-600 print:hidden">
                    <span>Page <strong>{tablePage}</strong> of <strong>{totalPages}</strong></span>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={tablePage <= 1}
                        onClick={() => setTablePage((p) => Math.max(1, p - 1))}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40"
                      >
                        <ChevronLeft size={13} /> Prev
                      </button>
                      <button
                        type="button"
                        disabled={tablePage >= totalPages}
                        onClick={() => setTablePage((p) => Math.min(totalPages, p + 1))}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40"
                      >
                        Next <ChevronRight size={13} />
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </section>
        </div>
      )}

      {/* PDF Preview Modal */}
      {pdfPreviewUrl && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4" role="dialog" aria-modal="true">
          <div className="bg-white rounded-xl shadow-2xl border border-slate-200 w-full max-w-5xl h-[86vh] flex flex-col overflow-hidden">
            <div className="px-5 py-3.5 bg-[#0F172A] text-white flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileText size={16} className="text-blue-300" />
                <span className="text-sm font-bold">PDF Report Preview — {pdfPreviewName}</span>
              </div>
              <div className="flex items-center gap-2">
                <a
                  href={pdfPreviewUrl}
                  download={pdfPreviewName}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
                >
                  <Download size={13} /> Save PDF
                </a>
                <button
                  type="button"
                  onClick={() => {
                    window.URL.revokeObjectURL(pdfPreviewUrl);
                    setPdfPreviewUrl(null);
                  }}
                  aria-label="Close PDF preview"
                  className="p-1.5 rounded text-slate-300 hover:text-white hover:bg-white/10"
                >
                  <X size={18} />
                </button>
              </div>
            </div>
            <iframe title="RetentionPilot PDF Report Preview" src={pdfPreviewUrl} className="flex-1 w-full border-0" />
          </div>
        </div>
      )}
    </div>
  );
}
