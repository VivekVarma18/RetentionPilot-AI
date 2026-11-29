import React, { useState, useEffect, useCallback } from 'react';
import {
  Zap,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Cpu,
  Play,
  RefreshCw,
  Download,
  Search,
  Filter,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ChevronLeft,
  ChevronRight,
  Eye,
  History,
  AlertCircle,
  Info,
  Loader2,
  ShieldCheck,
  Database,
  Users,
  Activity,
  Target,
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
  Legend,
} from 'recharts';
import KPICard from '../components/common/KPICard';
import ChartCard from '../components/common/ChartCard';
import PredictionCustomerDrawer from '../components/predictions/PredictionCustomerDrawer';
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
    risk === 'High Risk'
      ? 'bg-red-50 text-red-700 border-red-200'
      : risk === 'Medium Risk'
        ? 'bg-amber-50 text-amber-800 border-amber-200'
        : 'bg-emerald-50 text-emerald-700 border-emerald-200';
  const dot =
    risk === 'High Risk' ? 'bg-red-500' : risk === 'Medium Risk' ? 'bg-amber-500' : 'bg-emerald-500';
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold border whitespace-nowrap ${cls}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dot}`} />
      <span>{risk}</span>
    </span>
  );
}

function ReadinessBadge({ ready }) {
  return ready ? (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 whitespace-nowrap">
      <CheckCircle2 size={11} /> Model-Ready
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-50 text-amber-800 border border-amber-200 whitespace-nowrap">
      <AlertTriangle size={11} /> Incompatible
    </span>
  );
}

function SourceBadge({ sourceType }) {
  return sourceType === 'canonical' ? (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200 whitespace-nowrap">
      <Database size={11} /> Canonical Cohort (1,918)
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-sky-50 text-sky-700 border border-sky-200 whitespace-nowrap">
      <Database size={11} /> Imported Dataset
    </span>
  );
}

const CANONICAL_BATCH_ID = 'CANONICAL-COHORT-1918';

export default function ChurnPrediction({ onCreateTask }) {
  // Phase 3 import batches + canonical cohort compatibility check
  const [batchesData, setBatchesData] = useState(null);
  const [batchesLoading, setBatchesLoading] = useState(true);
  const [batchesError, setBatchesError] = useState(null);

  const [selectedBatchId, setSelectedBatchId] = useState(null);
  const [selectionSource, setSelectionSource] = useState('imported'); // 'imported' | 'canonical'
  const [compatData, setCompatData] = useState(null);
  const [compatLoading, setCompatLoading] = useState(false);
  const [compatError, setCompatError] = useState(null);

  // Prediction execution state
  const [runningPred, setRunningPred] = useState(false);
  const [confirmRerunPending, setConfirmRerunPending] = useState(false);
  const [runError, setRunError] = useState(null);
  const [runSuccess, setRunSuccess] = useState(null);

  // Prediction history & active run inspection
  const [historyData, setHistoryData] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [selectedRunId, setSelectedRunId] = useState(null);
  const [runDetail, setRunDetail] = useState(null);
  const [runDetailLoading, setRunDetailLoading] = useState(false);

  // Results table state
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState('All');
  const [sortBy, setSortBy] = useState('predicted_churn_probability');
  const [sortOrder, setSortOrder] = useState('desc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [resultsData, setResultsData] = useState(null);
  const [resultsLoading, setResultsLoading] = useState(false);
  const [resultsError, setResultsError] = useState(null);
  const [exporting, setExporting] = useState(false);

  // Customer prediction detail drawer
  const [selectedCustomer, setSelectedCustomer] = useState(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadBatchesAndHistory = useCallback(async (preferredRunId = null) => {
    setBatchesLoading(true);
    setHistoryLoading(true);
    setBatchesError(null);
    try {
      const [batchesRes, histRes] = await Promise.all([
        api.getPredictionBatches(),
        api.getPredictionHistory(),
      ]);
      setBatchesData(batchesRes);
      setHistoryData(histRes);

      if (preferredRunId) {
        setSelectedRunId(preferredRunId);
      } else if (!selectedRunId && histRes?.runs?.length > 0) {
        setSelectedRunId(histRes.runs[0].run_id);
      }
    } catch (err) {
      setBatchesError(err.message || 'Failed to load prediction batches and history.');
    } finally {
      setBatchesLoading(false);
      setHistoryLoading(false);
    }
  }, [selectedRunId]);

  useEffect(() => {
    loadBatchesAndHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSelectBatch = async (batchId) => {
    setSelectionSource('imported');
    setSelectedBatchId(batchId);
    setConfirmRerunPending(false);
    setCompatData(null);
    setCompatError(null);
    setRunError(null);
    setRunSuccess(null);
    setCompatLoading(true);
    try {
      const compat = await api.validatePredictionBatch(batchId);
      setCompatData(compat);
    } catch (err) {
      setCompatError(err.message || `Compatibility check failed for batch ${batchId}.`);
    } finally {
      setCompatLoading(false);
    }
  };

  const handleSelectCanonicalCohort = async () => {
    setSelectionSource('canonical');
    setSelectedBatchId(CANONICAL_BATCH_ID);
    setConfirmRerunPending(false);
    setCompatData(null);
    setCompatError(null);
    setRunError(null);
    setRunSuccess(null);
    setCompatLoading(true);
    try {
      const compat = await api.validateCanonicalCohort();
      setCompatData(compat);
    } catch (err) {
      setCompatError(err.message || 'Canonical cohort compatibility check failed.');
    } finally {
      setCompatLoading(false);
    }
  };

  const handleRunPrediction = async (allowRerun = false) => {
    if (!selectedBatchId) return;
    setRunningPred(true);
    setConfirmRerunPending(false);
    setRunError(null);
    setRunSuccess(null);
    try {
      const isCanonical = selectionSource === 'canonical' || selectedBatchId === CANONICAL_BATCH_ID;
      const summary = isCanonical
        ? await api.runCanonicalPrediction(allowRerun)
        : await api.runPrediction(selectedBatchId, allowRerun);
      setRunSuccess(summary);
      setSelectedRunId(summary.run_id);
      setPage(1);
      await loadBatchesAndHistory(summary.run_id);
      const updatedCompat = isCanonical
        ? await api.validateCanonicalCohort()
        : await api.validatePredictionBatch(selectedBatchId);
      setCompatData(updatedCompat);
    } catch (err) {
      const msg = typeof err?.message === 'string' ? err.message : 'Prediction execution failed.';
      setRunError(msg);
    } finally {
      setRunningPred(false);
    }
  };

  const fetchRunDetail = useCallback(async () => {
    if (!selectedRunId) {
      setRunDetail(null);
      return;
    }
    setRunDetailLoading(true);
    try {
      const detail = await api.getPredictionRunDetail(selectedRunId);
      setRunDetail(detail);
    } catch (err) {
      console.error('Failed to load run detail:', err);
    } finally {
      setRunDetailLoading(false);
    }
  }, [selectedRunId]);

  const fetchRunResults = useCallback(async () => {
    if (!selectedRunId) {
      setResultsData(null);
      return;
    }
    setResultsLoading(true);
    setResultsError(null);
    try {
      const res = await api.getPredictionRunResults(selectedRunId, {
        search: debouncedSearch,
        risk_category: riskFilter,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: pageSize,
      });
      setResultsData(res);
    } catch (err) {
      setResultsError(err.message || 'Failed to load prediction results.');
    } finally {
      setResultsLoading(false);
    }
  }, [selectedRunId, debouncedSearch, riskFilter, sortBy, sortOrder, page, pageSize]);

  useEffect(() => {
    fetchRunDetail();
  }, [fetchRunDetail]);

  useEffect(() => {
    fetchRunResults();
  }, [fetchRunResults]);

  const handleExportCsv = async () => {
    if (!selectedRunId) return;
    setExporting(true);
    try {
      await api.exportPredictionRunCsv(selectedRunId);
    } catch (err) {
      setResultsError(`CSV export failed: ${err.message}`);
    } finally {
      setExporting(false);
    }
  };

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortOrder(field === 'predicted_churn_probability' ? 'desc' : 'asc');
    }
    setPage(1);
  };

  const batches = batchesData?.batches || [];
  const runs = historyData?.runs || [];
  const canonicalRuns = runs.filter((r) => r.source_type === 'canonical');
  const latestCanonicalRun = canonicalRuns[0] || null;
  const batchSummary = historyData?.batch_summary || [];
  const kpis = runDetail?.kpis;
  const results = resultsData?.items || [];
  const totalRes = resultsData?.total ?? 0;
  const totalPages = resultsData?.total_pages ?? 0;

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200">
              Model Inference Engine
            </span>
            <span className="text-xs text-slate-400">· Canonical Cohort &amp; Imported Batch Scoring</span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">Churn Prediction Center</h1>
          <p className="text-sm text-slate-500 mt-1">
            Run <span className="font-mono">gradient_boosting_initial.pkl</span> inference on either the verified{' '}
            <strong>Canonical Cohort (1,918 organizations)</strong> or Phase 3 <strong>Imported Dataset batches</strong>, inspect risk distributions, and export audit-ready results.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
          <div className="px-3 py-2 rounded-xl bg-white border border-slate-200 shadow-xs text-xs font-semibold text-slate-700 flex items-center gap-2">
            <Cpu size={14} className="text-blue-600" />
            <span>gradient_boosting_initial.pkl · lr=0.05 · depth=2</span>
          </div>
          <div className="px-3 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-semibold text-emerald-800 flex items-center gap-1.5">
            <ShieldCheck size={14} className="text-emerald-600" />
            <span>Isolated Operational Storage</span>
          </div>
        </div>
      </div>

      {/* Section 1: Dataset Source Selector & Compatibility Check */}
      <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Database size={17} className="text-blue-600" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">1. Dataset Source &amp; Model Compatibility</h2>
              <p className="text-xs text-slate-500">
                Choose the Canonical Cohort (1,918 organizations) or an Imported Dataset batch to verify all 25 required features before scoring.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => loadBatchesAndHistory(selectedRunId)}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:text-blue-800 self-start sm:self-center"
          >
            <RefreshCw size={13} />
            <span>Refresh Sources</span>
          </button>
        </div>

        {/* Canonical Cohort Option */}
        <div
          className={`px-5 py-4 border-b border-slate-200 flex flex-col lg:flex-row lg:items-center justify-between gap-4 transition-colors ${
            selectedBatchId === CANONICAL_BATCH_ID ? 'bg-indigo-50/70' : 'bg-slate-50/50'
          }`}
        >
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <SourceBadge sourceType="canonical" />
              <span className="font-mono text-xs font-bold text-slate-900">{CANONICAL_BATCH_ID}</span>
              <span className="text-[11px] font-semibold text-slate-600">
                · source: <span className="font-mono">customer_churn.duckdb :: customer_churn_features</span>
              </span>
              {latestCanonicalRun ? (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-blue-50 text-blue-700 border border-blue-200">
                  Predicted ({canonicalRuns.length} run{canonicalRuns.length > 1 ? 's' : ''})
                </span>
              ) : (
                <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-600">
                  Not Run
                </span>
              )}
            </div>
            <p className="text-xs text-slate-600">
              Score all <strong>1,918</strong> verified canonical organizations across the exact 25 model inputs with stable <span className="font-mono">organization_id</span>s (never uses <span className="font-mono">customer_prioritization.csv</span> as model input).
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={handleSelectCanonicalCohort}
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold transition-colors ${
                selectedBatchId === CANONICAL_BATCH_ID
                  ? 'bg-[#1E3A8A] text-white shadow-xs'
                  : 'bg-indigo-600 hover:bg-indigo-700 text-white shadow-xs'
              }`}
            >
              <Zap size={14} />
              <span>
                {selectedBatchId === CANONICAL_BATCH_ID
                  ? 'Canonical Cohort Selected'
                  : 'Verify & Select Canonical Cohort (1,918)'}
              </span>
            </button>
          </div>
        </div>

        {batchesError && (
          <div className="p-4 text-xs text-red-700 bg-red-50 border-b border-red-100">{batchesError}</div>
        )}

        {batchesLoading ? (
          <div className="py-10 flex flex-col items-center justify-center text-slate-500">
            <Loader2 size={24} className="animate-spin text-blue-600 mb-2" />
            <p className="text-xs">Loading Phase 3 import batches...</p>
          </div>
        ) : batches.length === 0 ? (
          <div className="py-12 px-6 text-center text-xs text-slate-500">
            No Phase 3 import batches found yet. Upload and confirm a compatible CSV in <strong>Data Import</strong> first.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="bg-[#0F172A] text-slate-200">
                <tr>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Batch ID</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Filename</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Upload Date</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Total</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Valid / Stored</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Model Readiness</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Prediction Status</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-center">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {batches.map((b) => {
                  const isSelected = selectedBatchId === b.batch_id;
                  return (
                    <tr
                      key={b.batch_id}
                      onClick={() => handleSelectBatch(b.batch_id)}
                      className={`cursor-pointer transition-colors ${isSelected ? 'bg-blue-50/70' : 'hover:bg-slate-50'}`}
                    >
                      <td className="px-3 py-3 font-mono font-bold text-slate-900 whitespace-nowrap">{b.batch_id}</td>
                      <td className="px-3 py-3 font-medium text-slate-800 whitespace-nowrap">{b.filename}</td>
                      <td className="px-3 py-3 text-slate-600 whitespace-nowrap">{b.uploaded_at}</td>
                      <td className="px-3 py-3 text-right font-semibold text-slate-700">{b.total_rows}</td>
                      <td className="px-3 py-3 text-right font-semibold text-slate-900">
                        {b.valid_rows} / {b.imported_rows}
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        <ReadinessBadge ready={b.model_ready} />
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        {b.prediction_status === 'Predicted' ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-blue-50 text-blue-700 border border-blue-200">
                            Predicted ({b.run_count} run{b.run_count > 1 ? 's' : ''})
                          </span>
                        ) : (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-600">
                            Not Run
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-3 text-center whitespace-nowrap">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleSelectBatch(b.batch_id);
                          }}
                          className={`px-3 py-1 rounded-lg text-[11px] font-semibold transition-colors ${
                            isSelected
                              ? 'bg-[#1E3A8A] text-white'
                              : 'bg-blue-50 hover:bg-blue-600 text-blue-700 hover:text-white'
                          }`}
                        >
                          {isSelected ? 'Selected' : 'Verify & Select'}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Selected Batch Compatibility & Execution Panel */}
        {selectedBatchId && (
          <div className="p-5 border-t border-slate-200 bg-slate-50/70 space-y-4">
            {compatLoading && (
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <Loader2 size={16} className="animate-spin text-blue-600" />
                <span>Verifying stored records for {selectedBatchId} against gradient_boosting_initial.pkl...</span>
              </div>
            )}

            {compatError && (
              <div className="bg-red-50 border border-red-200 rounded-xl p-3 text-xs text-red-800">{compatError}</div>
            )}

            {!compatLoading && compatData && (
              <>
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <SourceBadge sourceType={compatData.source_type || selectionSource} />
                      <h3 className="text-sm font-bold text-slate-900">
                        Compatibility Verification — {compatData.batch_id}
                      </h3>
                      <ReadinessBadge ready={compatData.is_compatible} />
                    </div>
                    <p className="text-xs text-slate-600">{compatData.compatibility_note}</p>
                    <p className="text-[11px] text-slate-500 font-mono">
                      Model: {compatData.model_artifact} · SHA-256: {compatData.model_sha256.slice(0, 16)}… · Classes: [{compatData.model_classes.join(', ')}] (Positive={compatData.positive_class}) · Features: {compatData.required_feature_count}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {compatData.existing_runs_count > 0 && !confirmRerunPending && (
                      <button
                        type="button"
                        onClick={() => setConfirmRerunPending(true)}
                        disabled={!compatData.is_compatible || runningPred}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-xs disabled:opacity-40"
                      >
                        {runningPred ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
                        <span>Run New Prediction (Preserve History)</span>
                      </button>
                    )}
                    {compatData.existing_runs_count === 0 && (
                      <button
                        type="button"
                        onClick={() => handleRunPrediction(false)}
                        disabled={!compatData.is_compatible || runningPred}
                        className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-xs disabled:opacity-40 disabled:cursor-not-allowed"
                      >
                        {runningPred ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />}
                        <span>
                          {compatData.source_type === 'canonical'
                            ? `Run Canonical Cohort Prediction (${compatData.eligible_records.toLocaleString()} records)`
                            : `Run Churn Prediction (${compatData.eligible_records.toLocaleString()} records)`}
                        </span>
                      </button>
                    )}
                  </div>
                </div>

                {compatData.existing_runs_count > 0 && confirmRerunPending && (
                  <div className="bg-amber-50 border border-amber-300 rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-amber-950">
                    <div className="flex items-start gap-2">
                      <AlertTriangle size={16} className="text-amber-600 shrink-0 mt-0.5" />
                      <div>
                        <strong>Confirm Repeat Prediction Run:</strong> A completed run (
                        <span className="font-mono font-bold">{compatData.latest_run_id}</span>) already exists for{' '}
                        <strong>{compatData.source_label || compatData.batch_id}</strong>. Confirming creates a new
                        immutable historical run ({compatData.eligible_records.toLocaleString()} records) without modifying existing results.
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => handleRunPrediction(true)}
                        disabled={runningPred}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white font-semibold disabled:opacity-50"
                      >
                        {runningPred ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />}
                        <span>Confirm New Run</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmRerunPending(false)}
                        className="px-3 py-1.5 rounded-lg bg-white border border-amber-300 text-amber-900 font-semibold hover:bg-amber-100"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}

                {/* Unseen Categorical Handling Info */}
                {compatData.unseen_categories?.length > 0 && (
                  <div className="bg-blue-50/70 border border-blue-200 rounded-lg p-3 text-xs text-slate-700">
                    <span className="font-bold text-blue-900">Unseen Categories Accepted Safely: </span>
                    {compatData.unseen_categories.map((g) => `${g.column} (${g.values.join(', ')})`).join(' · ')}.{' '}
                    Handled by fitted <span className="font-mono">OneHotEncoder(handle_unknown='ignore')</span>.
                  </div>
                )}

                {/* Compatibility Issues (if incompatible) */}
                {!compatData.is_compatible && compatData.issues?.length > 0 && (
                  <div className="bg-red-50 border border-red-200 rounded-xl p-4 space-y-2">
                    <p className="text-xs font-bold text-red-900 flex items-center gap-1.5">
                      <XCircle size={15} className="text-red-600" />
                      Incompatible Fields / Records ({compatData.issues.length})
                    </p>
                    {compatData.missing_features?.length > 0 && (
                      <div className="flex flex-wrap gap-1 pb-1">
                        {compatData.missing_features.map((f) => (
                          <span key={f} className="px-2 py-0.5 rounded bg-red-100 text-red-800 font-mono text-[10px]">
                            Missing: {f}
                          </span>
                        ))}
                      </div>
                    )}
                    <div className="max-h-36 overflow-y-auto space-y-1 text-xs text-red-800">
                      {compatData.issues.slice(0, 15).map((iss, idx) => (
                        <div key={idx}>• {iss.message}</div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Priority Clarification Notice */}
                <div className="bg-amber-50/80 border border-amber-200 rounded-lg p-3 flex items-start gap-2 text-xs text-amber-900">
                  <Info size={15} className="text-amber-600 shrink-0 mt-0.5" />
                  <span>{compatData.priority_note}</span>
                </div>

                {runError && (
                  <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-xs text-red-800 flex items-start gap-2">
                    <AlertCircle size={15} className="text-red-600 shrink-0 mt-0.5" />
                    <span>{runError}</span>
                  </div>
                )}

                {runSuccess && (
                  <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-3.5 text-xs text-emerald-900 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      <CheckCircle2 size={18} className="text-emerald-600 shrink-0" />
                      <span>
                        Prediction run <strong className="font-mono">{runSuccess.run_id}</strong> completed:{' '}
                        <strong>{runSuccess.success_count}</strong> customers scored (Avg churn prob:{' '}
                        <strong>{runSuccess.avg_churn_probability_pct}</strong>).
                      </span>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </section>

      {/* Section 2: Active Prediction Run KPIs, Charts & Results Table */}
      {selectedRunId && runDetail && (
        <>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-2">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-extrabold text-slate-900">
                  2. Prediction Run Analytics — <span className="font-mono text-blue-700">{runDetail.run.run_id}</span>
                </h2>
                <SourceBadge sourceType={runDetail.run.source_type || 'imported'} />
              </div>
              <p className="text-xs text-slate-500">
                Source: <strong>{runDetail.run.source_label || runDetail.run.filename}</strong> ({runDetail.run.batch_id}) · Processed:{' '}
                <strong>{runDetail.run.total_eligible.toLocaleString()}</strong> · Succeeded:{' '}
                <strong className="text-emerald-700">{runDetail.run.success_count.toLocaleString()}</strong> · Failed:{' '}
                <strong className={runDetail.run.failed_count > 0 ? 'text-red-600' : 'text-slate-700'}>
                  {runDetail.run.failed_count.toLocaleString()}
                </strong>{' '}
                · Executed {runDetail.run.executed_at} by {runDetail.run.executed_by}
              </p>
            </div>
            <button
              type="button"
              onClick={handleExportCsv}
              disabled={exporting}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#10B981] hover:bg-emerald-600 text-white text-xs font-semibold shadow-xs transition-colors self-start sm:self-center disabled:opacity-50"
            >
              {exporting ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />}
              <span>Export Run CSV</span>
            </button>
          </div>

          {/* 5 KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <KPICard
              title="Total Predicted"
              value={kpis.total_predicted.toLocaleString()}
              subtext={`${runDetail.run.source_type === 'canonical' ? 'Canonical Cohort' : 'Imported Batch'} (${runDetail.run.total_eligible.toLocaleString()} processed · ${runDetail.run.failed_count} failed)`}
              color={PALETTE.royal}
              icon={Users}
            />
            <KPICard
              title="High Risk (≥60%)"
              value={kpis.high_risk_customers.toLocaleString()}
              badgeText={kpis.high_risk_pct}
              badgeColor={PALETTE.red}
              subtext="Predicted churn ≥ 60%"
              color={PALETTE.red}
              icon={AlertTriangle}
            />
            <KPICard
              title="Medium Risk (30–60%)"
              value={kpis.medium_risk_customers.toLocaleString()}
              badgeText={kpis.medium_risk_pct}
              badgeColor={PALETTE.amber}
              subtext="30% ≤ prob < 60%"
              color={PALETTE.amber}
              icon={Activity}
            />
            <KPICard
              title="Low Risk (<30%)"
              value={kpis.low_risk_customers.toLocaleString()}
              badgeText={kpis.low_risk_pct}
              badgeColor={PALETTE.teal}
              subtext="Predicted churn < 30%"
              color={PALETTE.teal}
              icon={ShieldCheck}
            />
            <KPICard
              title="Avg Churn Probability"
              value={kpis.average_churn_probability_pct}
              subtext="Model mean across batch"
              color={PALETTE.blue}
              icon={Zap}
            />
          </div>

          {/* 4 Visualizations Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <ChartCard
              title="Risk Distribution"
              subtitle="Threshold classification (<30%, 30–60%, ≥60%)"
              badge="Donut"
              loading={runDetailLoading}
            >
              <div className="w-full h-[240px]">
                <ResponsiveContainer width="100%" height={240}>
                  <PieChart>
                    <Pie
                      data={runDetail.risk_distribution}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={55}
                      outerRadius={85}
                      paddingAngle={3}
                    >
                      {runDetail.risk_distribution.map((entry, idx) => (
                        <Cell key={idx} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(val, name) => [`${val} accounts`, name]} />
                    <Legend verticalAlign="bottom" height={32} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="High / Medium / Low Risk Breakdown"
              subtitle="Account volume per risk category in selected run"
              badge="Column"
              loading={runDetailLoading}
            >
              <div className="w-full h-[240px]">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={runDetail.risk_distribution} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip formatter={(val) => [`${val} accounts`, 'Count']} />
                    <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                      {runDetail.risk_distribution.map((entry, idx) => (
                        <Cell key={idx} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Churn Probability Distribution"
              subtitle="10% probability score buckets across predicted customers"
              badge="Histogram"
              loading={runDetailLoading}
            >
              <div className="w-full h-[240px]">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={runDetail.probability_distribution} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                    <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip formatter={(val) => [`${val} accounts`, 'Customers']} />
                    <Bar dataKey="count" fill={PALETTE.blue} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Prediction Summary by Batch"
              subtitle="Latest predicted risk composition across imported batches"
              badge="Stacked Bar"
              loading={historyLoading}
            >
              <div className="w-full h-[240px]">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={batchSummary} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                    <XAxis dataKey="batch_id" tick={{ fontSize: 10, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip />
                    <Legend verticalAlign="bottom" height={32} />
                    <Bar dataKey="high_risk" name="High Risk" stackId="a" fill={PALETTE.red} />
                    <Bar dataKey="medium_risk" name="Medium Risk" stackId="a" fill={PALETTE.amber} />
                    <Bar dataKey="low_risk" name="Low Risk" stackId="a" fill={PALETTE.teal} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          {/* Disclaimer */}
          <div className="bg-blue-50/70 border border-blue-200 rounded-xl p-4 text-xs text-slate-700 flex items-start gap-2.5">
            <Info size={16} className="text-blue-600 shrink-0 mt-0.5" />
            <p className="leading-relaxed">{runDetail.estimate_disclaimer}</p>
          </div>

          {/* Section 3: Customer Prediction Results Table */}
          <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  3. Customer Prediction Results ({totalRes.toLocaleString()} matching)
                </h2>
                <p className="text-xs text-slate-500">
                  Click any row to view stored prediction details. Historical Paid Revenue is past collections only (not predicted CLV).
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    type="text"
                    value={searchInput}
                    onChange={(e) => setSearchInput(e.target.value)}
                    placeholder="Search Org ID, industry..."
                    aria-label="Search predictions"
                    className="pl-8 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-800"
                  />
                </div>

                <div className="inline-flex items-center gap-1.5">
                  <Filter size={13} className="text-slate-400" />
                  <select
                    value={riskFilter}
                    onChange={(e) => { setRiskFilter(e.target.value); setPage(1); }}
                    aria-label="Filter predictions by risk category"
                    className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 font-medium"
                  >
                    <option value="All">All Risk Categories</option>
                    <option value="High Risk">High Risk (≥60%)</option>
                    <option value="Medium Risk">Medium Risk (30–60%)</option>
                    <option value="Low Risk">Low Risk (&lt;30%)</option>
                  </select>
                </div>

                <select
                  value={pageSize}
                  onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
                  aria-label="Predictions per page"
                  className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-800 font-medium"
                >
                  <option value={10}>10 / page</option>
                  <option value={25}>25 / page</option>
                  <option value={50}>50 / page</option>
                </select>
              </div>
            </div>

            {resultsError && (
              <div className="p-4 text-xs text-red-700 bg-red-50 border-b border-red-100">{resultsError}</div>
            )}

            {resultsLoading && results.length === 0 ? (
              <div className="py-12 flex flex-col items-center justify-center text-slate-500">
                <Loader2 size={24} className="animate-spin text-blue-600 mb-2" />
                <p className="text-xs">Loading prediction results...</p>
              </div>
            ) : results.length === 0 ? (
              <div className="py-12 text-center text-xs text-slate-500">
                No predicted customers match the current search or risk filter.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead className="bg-[#0F172A] text-slate-200">
                    <tr>
                      <th
                        onClick={() => handleSort('organization_id')}
                        className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider cursor-pointer"
                      >
                        <span className="inline-flex items-center gap-1">
                          Org ID
                          {sortBy === 'organization_id' ? (sortOrder === 'asc' ? <ArrowUp size={11} /> : <ArrowDown size={11} />) : <ArrowUpDown size={11} className="text-slate-500" />}
                        </span>
                      </th>
                      <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Industry</th>
                      <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Subscription Plan</th>
                      <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Hist. Paid Rev</th>
                      <th
                        onClick={() => handleSort('predicted_churn_probability')}
                        className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right cursor-pointer"
                      >
                        <span className="inline-flex items-center gap-1 justify-end">
                          Predicted Churn Prob
                          {sortBy === 'predicted_churn_probability' ? (sortOrder === 'asc' ? <ArrowUp size={11} /> : <ArrowDown size={11} />) : <ArrowUpDown size={11} className="text-slate-500" />}
                        </span>
                      </th>
                      <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Risk Category</th>
                      <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Prediction Date</th>
                      <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-center">Detail</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {results.map((r) => {
                      const pCls =
                        r.risk_category === 'High Risk'
                          ? 'text-red-600'
                          : r.risk_category === 'Medium Risk'
                            ? 'text-amber-600'
                            : 'text-emerald-600';
                      return (
                        <tr
                          key={r.prediction_id}
                          onClick={() => setSelectedCustomer(r)}
                          className="hover:bg-blue-50/40 cursor-pointer transition-colors"
                        >
                          <td className="px-3 py-3 font-mono font-bold text-slate-900 whitespace-nowrap">
                            #{r.organization_id}
                          </td>
                          <td className="px-3 py-3 font-medium text-slate-800 whitespace-nowrap">
                            {r.industry || '—'}
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap">
                            <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold text-[11px]">
                              {r.plan_tier || '—'}
                            </span>
                          </td>
                          <td className="px-3 py-3 text-right font-semibold text-slate-900 whitespace-nowrap">
                            {r.historical_paid_revenue_formatted || '—'}
                          </td>
                          <td className={`px-3 py-3 text-right font-bold whitespace-nowrap ${pCls}`}>
                            {r.churn_probability_pct}
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap">
                            <RiskBadge risk={r.risk_category} />
                          </td>
                          <td className="px-3 py-3 text-slate-600 whitespace-nowrap">{r.predicted_at}</td>
                          <td className="px-3 py-3 text-center whitespace-nowrap">
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setSelectedCustomer(r);
                                }}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-50 hover:bg-blue-600 text-blue-700 hover:text-white text-[11px] font-semibold"
                                aria-label={`Inspect prediction for Org #${r.organization_id}`}
                              >
                                <Eye size={12} />
                                <span>View</span>
                              </button>
                              {onCreateTask && (
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    const isCanonical = r.source_type === 'canonical' || runDetail?.run?.source_type === 'canonical';
                                    onCreateTask({
                                      source_type: isCanonical ? 'baseline' : 'imported',
                                      organization_id: r.organization_id,
                                      ...(isCanonical ? {} : { batch_id: r.batch_id, prediction_run_id: r.run_id }),
                                      industry: r.industry,
                                      plan_tier: r.plan_tier,
                                      historical_paid_revenue_formatted: r.historical_paid_revenue_formatted,
                                      churn_probability_pct: r.churn_probability_pct,
                                      risk_category: r.risk_category,
                                      priority: r.risk_category === 'High Risk' ? 'High' : 'Medium',
                                    });
                                  }}
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-[#1E3A8A] text-slate-700 hover:text-white text-[11px] font-semibold"
                                  aria-label={`Create retention task for Org #${r.organization_id}`}
                                >
                                  <Target size={12} />
                                  <span>Task</span>
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {totalRes > 0 && (
              <div className="px-5 py-3 border-t border-slate-200 bg-slate-50/60 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({totalRes.toLocaleString()} records)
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
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40"
                  >
                    Next <ChevronRight size={13} />
                  </button>
                </div>
              </div>
            )}
          </section>
        </>
      )}

      {/* Section 4: Prediction Run History */}
      <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <History size={17} className="text-blue-600" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">4. Prediction Run History</h2>
              <p className="text-xs text-slate-500">
                Immutable log of historical prediction runs ({historyData?.total_runs ?? 0} runs · {historyData?.total_predictions ?? 0} predictions)
              </p>
            </div>
          </div>
        </div>

        {historyLoading ? (
          <div className="py-10 flex justify-center">
            <Loader2 size={22} className="animate-spin text-blue-600" />
          </div>
        ) : runs.length === 0 ? (
          <div className="py-12 px-6 text-center text-xs text-slate-500">
            No churn prediction runs have been executed yet. Select a model-ready batch above and click <strong>Run Churn Prediction</strong>.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="bg-[#0F172A] text-slate-200">
                <tr>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Run ID</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Dataset Source</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Batch / Source ID</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Execution Date</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Processed</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Succeeded</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Failed</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Risk Dist (H / M / L)</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Status</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Executed By</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-center">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {runs.map((run) => {
                  const active = selectedRunId === run.run_id;
                  return (
                    <tr
                      key={run.run_id}
                      onClick={() => { setSelectedRunId(run.run_id); setPage(1); }}
                      className={`cursor-pointer transition-colors ${active ? 'bg-blue-50/60' : 'hover:bg-slate-50'}`}
                    >
                      <td className="px-3 py-3 font-mono font-bold text-slate-900 whitespace-nowrap">{run.run_id}</td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        <SourceBadge sourceType={run.source_type || 'imported'} />
                      </td>
                      <td className="px-3 py-3 font-mono text-slate-700 whitespace-nowrap">
                        <div>{run.batch_id}</div>
                        <div className="text-[10px] text-slate-400 font-sans truncate max-w-[180px]">{run.filename || run.source_label}</div>
                      </td>
                      <td className="px-3 py-3 text-slate-600 whitespace-nowrap">{run.executed_at}</td>
                      <td className="px-3 py-3 text-right font-semibold text-slate-800">{run.total_eligible.toLocaleString()}</td>
                      <td className="px-3 py-3 text-right font-bold text-emerald-700">{run.success_count.toLocaleString()}</td>
                      <td className="px-3 py-3 text-right font-bold text-red-600">{run.failed_count.toLocaleString()}</td>
                      <td className="px-3 py-3 whitespace-nowrap text-[11px] font-semibold">
                        <span className="text-red-600">H:{run.high_risk_count}</span>{' · '}
                        <span className="text-amber-600">M:{run.medium_risk_count}</span>{' · '}
                        <span className="text-emerald-700">L:{run.low_risk_count}</span>
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                          {run.status}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-slate-700 whitespace-nowrap">{run.executed_by}</td>
                      <td className="px-3 py-3 text-center whitespace-nowrap">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedRunId(run.run_id);
                            setPage(1);
                          }}
                          className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold ${
                            active ? 'bg-[#1E3A8A] text-white' : 'bg-blue-50 text-blue-700 hover:bg-blue-600 hover:text-white'
                          }`}
                        >
                          {active ? 'Viewing' : 'Inspect'}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Customer-Level Prediction Detail Drawer */}
      <PredictionCustomerDrawer
        record={selectedCustomer}
        onClose={() => setSelectedCustomer(null)}
        onCreateTask={onCreateTask}
      />
    </div>
  );
}
