import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Upload,
  FileSpreadsheet,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  X,
  ShieldCheck,
  Database,
  History,
  Eye,
  Loader2,
  AlertCircle,
  Cpu,
  FileWarning,
  Info,
  Sparkles,
  Download,
} from 'lucide-react';
import KPICard from '../components/common/KPICard';
import ImportBatchModal from '../components/imports/ImportBatchModal';
import api from '../services/api';

const DEFAULT_MAX_MB = 10;

const PALETTE = {
  navy: '#0F172A',
  royal: '#1E3A8A',
  blue: '#3B82F6',
  teal: '#10B981',
  amber: '#F59E0B',
  red: '#EF4444',
};

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function RowStatusBadge({ status }) {
  const map = {
    valid: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    warning: 'bg-amber-50 text-amber-800 border-amber-200',
    invalid: 'bg-red-50 text-red-700 border-red-200',
    duplicate: 'bg-red-100 text-red-800 border-red-300',
  };
  const label = status ? status.charAt(0).toUpperCase() + status.slice(1) : 'Unknown';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold border ${map[status] || map.invalid}`}>
      {label}
    </span>
  );
}

function BatchStatusBadge({ status }) {
  const s = status || '';
  const cls = s === 'Completed'
    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
    : s.startsWith('Completed')
      ? 'bg-amber-50 text-amber-800 border-amber-200'
      : 'bg-red-50 text-red-700 border-red-200';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold border whitespace-nowrap ${cls}`}>
      {status}
    </span>
  );
}

export default function DataImport() {
  const fileInputRef = useRef(null);

  // Upload & validation state
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadError, setUploadError] = useState(null);
  const [validating, setValidating] = useState(false);
  const [validationResult, setValidationResult] = useState(null);

  // Confirmation state
  const [duplicatePolicy, setDuplicatePolicy] = useState('skip');
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState(null);
  const [confirmedBatch, setConfirmedBatch] = useState(null);

  // History state
  const [historyData, setHistoryData] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState(null);

  // Batch detail modal state
  const [selectedBatchId, setSelectedBatchId] = useState(null);
  const [batchDetail, setBatchDetail] = useState(null);
  const [batchDetailLoading, setBatchDetailLoading] = useState(false);
  const [batchDetailError, setBatchDetailError] = useState(null);

  // Schema help toggle & live config
  const [showSchemaGuide, setShowSchemaGuide] = useState(false);
  const [maxImportMb, setMaxImportMb] = useState(DEFAULT_MAX_MB);
  const [templateSchema, setTemplateSchema] = useState(null);
  const [downloadingTemplate, setDownloadingTemplate] = useState(false);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError(null);
    try {
      const data = await api.getImportHistory();
      setHistoryData(data);
    } catch (err) {
      setHistoryError(err.message || 'Failed to load import history.');
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      loadHistory();
      api.getSettings()
        .then((res) => {
          const mb = Number(res?.settings?.max_import_file_mb);
          if (active && Number.isFinite(mb) && mb >= 1 && mb <= 10) setMaxImportMb(mb);
        })
        .catch(() => {});
      api.getImportTemplateSchema()
        .then((res) => {
          if (active && res?.columns) setTemplateSchema(res.columns);
        })
        .catch(() => {});
    });
    return () => { active = false; };
  }, [loadHistory]);

  const handleDownloadTemplate = async () => {
    setDownloadingTemplate(true);
    setUploadError(null);
    try {
      await api.downloadImportTemplateCsv();
    } catch (err) {
      setUploadError(err.message || 'Failed to download ML CSV template.');
    } finally {
      setDownloadingTemplate(false);
    }
  };

  const handleFileCandidate = (file) => {
    setUploadError(null);
    setConfirmError(null);
    setConfirmedBatch(null);
    setValidationResult(null);

    if (!file) return;

    if (!file.name.toLowerCase().endsWith('.csv')) {
      setSelectedFile(null);
      setUploadError(`Unsupported file "${file.name}". Please select a valid .csv file.`);
      return;
    }

    if (file.size === 0) {
      setSelectedFile(null);
      setUploadError('The selected CSV file is empty (0 bytes).');
      return;
    }

    const maxBytes = maxImportMb * 1024 * 1024;
    if (file.size > maxBytes) {
      setSelectedFile(null);
      setUploadError(`File "${file.name}" (${formatBytes(file.size)}) exceeds the ${maxImportMb} MB maximum limit.`);
      return;
    }

    setSelectedFile(file);
  };

  const handleClearFile = () => {
    setSelectedFile(null);
    setUploadError(null);
    setValidationResult(null);
    setConfirmError(null);
    setConfirmedBatch(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleValidate = async () => {
    if (!selectedFile) return;
    setValidating(true);
    setUploadError(null);
    setConfirmError(null);
    setConfirmedBatch(null);
    try {
      const res = await api.validateImport(selectedFile);
      setValidationResult(res);
    } catch (err) {
      setUploadError(err.message || 'CSV validation failed.');
      setValidationResult(null);
    } finally {
      setValidating(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!validationResult?.validation_id) return;
    setConfirming(true);
    setConfirmError(null);
    try {
      const batch = await api.confirmImport(validationResult.validation_id, duplicatePolicy);
      setConfirmedBatch(batch);
      setValidationResult((prev) => (prev ? { ...prev, can_confirm: false } : prev));
      await loadHistory();
    } catch (err) {
      setConfirmError(err.message || 'Failed to confirm CSV import.');
    } finally {
      setConfirming(false);
    }
  };

  const handleInspectBatch = async (batchId) => {
    setSelectedBatchId(batchId);
    setBatchDetail(null);
    setBatchDetailError(null);
    setBatchDetailLoading(true);
    try {
      const detail = await api.getImportBatchDetail(batchId);
      setBatchDetail(detail);
    } catch (err) {
      setBatchDetailError(err.message || `Failed to load batch ${batchId}.`);
    } finally {
      setBatchDetailLoading(false);
    }
  };

  const batches = historyData?.batches || [];

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200">
              Isolated Batch Ingestion
            </span>
            <span className="text-xs text-slate-400">· Phase 3 Staging Storage</span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">Data Import</h1>
          <p className="text-sm text-slate-500 mt-1">
            Upload, validate, preview, and safely ingest customer CSV files into isolated batch storage without modifying the canonical 1,918-account cohort or ML model.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
          <div className="px-3.5 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-semibold text-emerald-800 flex items-center gap-2">
            <ShieldCheck size={15} className="text-emerald-600" />
            <span>Canonical 1,918 Cohort Protected</span>
          </div>
        </div>
      </div>

      {/* Section 1: CSV Upload */}
      <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Upload size={16} />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">1. Upload Customer CSV</h2>
              <p className="text-xs text-slate-500">Accepted format: .csv · Maximum size: {maxImportMb} MB · UTF-8 encoded</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 self-start sm:self-center">
            <button
              type="button"
              onClick={handleDownloadTemplate}
              disabled={downloadingTemplate}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-blue-200 bg-blue-50 hover:bg-blue-100 text-blue-800 text-xs font-semibold transition-colors disabled:opacity-60"
            >
              {downloadingTemplate ? <Loader2 size={13} className="animate-spin" /> : <Download size={13} />}
              <span>Download 25-Feature ML Template (.csv)</span>
            </button>
            <button
              type="button"
              onClick={() => setShowSchemaGuide((v) => !v)}
              className="text-xs font-semibold text-blue-600 hover:text-blue-800 inline-flex items-center gap-1"
            >
              <Info size={14} />
              <span>{showSchemaGuide ? 'Hide Expected Schema' : 'View Expected Schema'}</span>
            </button>
          </div>
        </div>

        {showSchemaGuide && (
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 text-xs space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <p className="font-bold text-slate-800 uppercase text-[10px] tracking-wider mb-1">Required Column</p>
                <span className="inline-block px-2 py-0.5 rounded bg-blue-100 text-blue-800 font-mono font-semibold text-[11px]">
                  organization_id
                </span>
                <p className="text-slate-500 mt-1">Positive unique integer per organization.</p>
              </div>
              <div>
                <p className="font-bold text-slate-800 uppercase text-[10px] tracking-wider mb-1">Recommended Customer Fields</p>
                <p className="text-slate-600 font-mono text-[11px] leading-relaxed">
                  industry, plan_tier, country, employee_band, customer_tenure_days, subscription_age_days, total_users, active_user_ratio, historical_paid_revenue
                </p>
              </div>
              <div>
                <p className="font-bold text-slate-800 uppercase text-[10px] tracking-wider mb-1">ML Scoring Schema (25 Features)</p>
                <p className="text-slate-600 leading-relaxed">
                  Checked for future scoring readiness against <span className="font-mono">gradient_boosting_initial.pkl</span>. Missing optional/ML fields generate warnings without blocking structural import.
                </p>
              </div>
            </div>
            {templateSchema && (
              <div className="border-t border-slate-200 pt-3">
                <p className="font-bold text-slate-800 uppercase text-[10px] tracking-wider mb-2">
                  Exact 25-Feature ML Template Columns &amp; Expected Types ({templateSchema.length} Columns Total)
                </p>
                <div className="max-h-48 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-1.5">
                  {templateSchema.map((c) => (
                    <div key={c.column} className="bg-white border border-slate-200 rounded px-2.5 py-1.5 flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] font-semibold text-slate-800 truncate">{c.column}</span>
                      <span className="text-[10px] font-medium text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded whitespace-nowrap">{c.data_type}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Drag & Drop Dropzone */}
        <div
          onDragEnter={(e) => { e.preventDefault(); e.stopPropagation(); setDragActive(true); }}
          onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); setDragActive(true); }}
          onDragLeave={(e) => { e.preventDefault(); e.stopPropagation(); setDragActive(false); }}
          onDrop={(e) => {
            e.preventDefault();
            e.stopPropagation();
            setDragActive(false);
            const dropped = e.dataTransfer?.files?.[0];
            if (dropped) handleFileCandidate(dropped);
          }}
          className={`border-2 border-dashed rounded-xl p-6 text-center transition-all ${
            dragActive
              ? 'border-blue-500 bg-blue-50/70'
              : 'border-slate-300 bg-slate-50/60 hover:border-blue-400 hover:bg-slate-50'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => handleFileCandidate(e.target.files?.[0])}
            className="hidden"
            id="csv-file-input"
          />

          <div className="w-12 h-12 rounded-xl bg-blue-100/80 text-blue-700 flex items-center justify-center mx-auto mb-3">
            <FileSpreadsheet size={24} />
          </div>
          <p className="text-sm font-bold text-slate-800">
            Drag and drop your customer CSV file here
          </p>
          <p className="text-xs text-slate-500 mt-1 mb-4">
            Or browse from your device (.csv up to {maxImportMb} MB)
          </p>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={validating || confirming}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-xs transition-colors disabled:opacity-50"
          >
            <Upload size={14} />
            <span>Browse CSV File</span>
          </button>
        </div>

        {/* Selected File Bar */}
        {selectedFile && (
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-9 h-9 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center shrink-0">
                <FileSpreadsheet size={18} />
              </div>
              <div className="min-w-0">
                <p className="text-xs font-bold text-slate-900 truncate">{selectedFile.name}</p>
                <p className="text-[11px] text-slate-500">{formatBytes(selectedFile.size)} · Ready for validation</p>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={handleClearFile}
                disabled={validating || confirming}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-700 text-xs font-semibold disabled:opacity-50"
              >
                <X size={13} />
                <span>Remove</span>
              </button>
              <button
                type="button"
                onClick={handleValidate}
                disabled={validating || confirming}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow-xs disabled:opacity-60"
              >
                {validating ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    <span>Validating CSV...</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 size={14} />
                    <span>Validate CSV</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Upload Error */}
        {uploadError && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-3.5 flex items-start gap-2.5 text-xs text-red-800" role="alert">
            <AlertCircle size={17} className="text-red-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Upload / Validation Error</p>
              <p className="mt-0.5">{uploadError}</p>
            </div>
          </div>
        )}
      </section>

      {/* Section 2 & 3 & 4: Validation Summary, Data Preview, and Confirmation */}
      {validationResult && (
        <>
          {/* Section 2: Validation Summary */}
          <section className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <FileWarning size={17} className="text-blue-600" />
                <span>2. Validation Summary — {validationResult.filename}</span>
              </h2>
              <span className="text-xs font-mono text-slate-500">
                Session: {validationResult.validation_id}
              </span>
            </div>

            {/* 6 Summary Metric Cards */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <KPICard title="Total Rows" value={validationResult.total_rows.toLocaleString()} color={PALETTE.navy} />
              <KPICard title="Valid Rows" value={validationResult.valid_rows.toLocaleString()} color={PALETTE.teal} />
              <KPICard title="Invalid Rows" value={validationResult.invalid_rows.toLocaleString()} color={PALETTE.red} />
              <KPICard title="Duplicate IDs" value={validationResult.duplicate_rows.toLocaleString()} color={PALETTE.red} />
              <KPICard title="Missing Values" value={validationResult.missing_values_count.toLocaleString()} color={PALETTE.amber} />
              <KPICard title="Warnings" value={validationResult.warning_count.toLocaleString()} color={PALETTE.amber} />
            </div>

            {/* Dual Readiness Banners: Structural vs ML Model Compatibility */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {/* Structural Import Readiness */}
              <div className={`rounded-xl border p-4 text-xs flex items-start gap-3 ${
                validationResult.structurally_valid
                  ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
                  : 'bg-red-50 border-red-200 text-red-900'
              }`}>
                {validationResult.structurally_valid ? (
                  <CheckCircle2 size={18} className="text-emerald-600 shrink-0 mt-0.5" />
                ) : (
                  <XCircle size={18} className="text-red-600 shrink-0 mt-0.5" />
                )}
                <div className="space-y-1">
                  <p className="font-bold">
                    {validationResult.structurally_valid
                      ? 'Customer CSV Structurally Valid for Import'
                      : 'CSV Failed Required Structural Validation'}
                  </p>
                  <p className="leading-relaxed">
                    {validationResult.structurally_valid
                      ? `${validationResult.valid_rows} valid record(s) ready for isolated staging storage. Existing baseline records will NOT be overwritten.`
                      : 'Required identifier validation failed or 0 valid rows remain. Fix errors and re-upload.'}
                  </p>
                  {(validationResult.existing_canonical_overlap > 0 || validationResult.prior_import_overlap > 0) && (
                    <p className="text-[11px] font-semibold pt-1">
                      Overlap detected: {validationResult.existing_canonical_overlap} in canonical 1,918 cohort ·{' '}
                      {validationResult.prior_import_overlap} in prior imports.
                    </p>
                  )}
                </div>
              </div>

              {/* Model Readiness (Strictly separate from structural validation) */}
              <div className={`rounded-xl border p-4 text-xs flex items-start gap-3 ${
                validationResult.model_ready
                  ? 'bg-blue-50/70 border-blue-200 text-slate-800'
                  : 'bg-amber-50/80 border-amber-200 text-amber-900'
              }`}>
                <Cpu size={18} className={validationResult.model_ready ? 'text-blue-600 shrink-0 mt-0.5' : 'text-amber-600 shrink-0 mt-0.5'} />
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <p className="font-bold">
                      ML Scoring Compatibility: {validationResult.model_ready ? 'Model-Ready (25/25 Features)' : 'Not Model-Ready'}
                    </p>
                  </div>
                  <p className="leading-relaxed">{validationResult.model_readiness_note}</p>
                  {validationResult.missing_model_features?.length > 0 && (
                    <p className="text-[11px] font-mono pt-1 text-amber-800">
                      Missing ML features: {validationResult.missing_model_features.slice(0, 6).join(', ')}
                      {validationResult.missing_model_features.length > 6 ? ` (+${validationResult.missing_model_features.length - 6} more)` : ''}
                    </p>
                  )}
                </div>
              </div>
            </div>

            {/* Errors & Warnings Inspector */}
            {(validationResult.errors.length > 0 || validationResult.warnings.length > 0) && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {/* Errors List */}
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-xs font-bold text-red-700 uppercase tracking-wider flex items-center gap-1.5">
                      <XCircle size={14} /> Validation Errors ({validationResult.errors.length})
                    </span>
                  </div>
                  {validationResult.errors.length === 0 ? (
                    <p className="text-xs text-slate-500">No blocking validation errors detected.</p>
                  ) : (
                    <div className="max-h-52 overflow-y-auto space-y-2 pr-1">
                      {validationResult.errors.map((err, i) => (
                        <div key={i} className="bg-red-50/80 border border-red-100 rounded-lg px-3 py-2 text-xs text-red-900">
                          <span className="font-bold">
                            {err.row_number ? `Row ${err.row_number}` : 'Header/File'} · {err.column}:
                          </span>{' '}
                          <span>{err.message}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Warnings List */}
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-xs font-bold text-amber-700 uppercase tracking-wider flex items-center gap-1.5">
                      <AlertTriangle size={14} /> Validation Warnings ({validationResult.warnings.length})
                    </span>
                  </div>
                  {validationResult.warnings.length === 0 ? (
                    <p className="text-xs text-slate-500">No schema or data quality warnings.</p>
                  ) : (
                    <div className="max-h-52 overflow-y-auto space-y-2 pr-1">
                      {validationResult.warnings.map((w, i) => (
                        <div key={i} className="bg-amber-50/80 border border-amber-100 rounded-lg px-3 py-2 text-xs text-amber-900">
                          <span className="font-bold">
                            {w.row_number ? `Row ${w.row_number}` : 'File'} · {w.column}:
                          </span>{' '}
                          <span>{w.message}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>

          {/* Section 3: Data Preview Table */}
          <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  3. Data Preview (First {validationResult.preview_rows.length} of {validationResult.total_rows} Records)
                </h2>
                <p className="text-xs text-slate-500">
                  Red cells indicate blocking field errors; amber cells highlight missing optional values or warnings.
                </p>
              </div>
              {validationResult.unexpected_columns.length > 0 && (
                <span className="text-[11px] font-semibold px-2.5 py-1 rounded-lg bg-amber-50 text-amber-800 border border-amber-200">
                  {validationResult.unexpected_columns.length} Unexpected Column(s)
                </span>
              )}
            </div>

            {validationResult.preview_rows.length === 0 ? (
              <p className="p-6 text-xs text-slate-500 text-center">No preview rows available.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead className="bg-[#0F172A] text-slate-200">
                    <tr>
                      <th className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider">Row</th>
                      <th className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider">Status</th>
                      {validationResult.preview_columns.map((col) => (
                        <th key={col} className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider whitespace-nowrap">
                          {col}
                        </th>
                      ))}
                      <th className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wider">Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {validationResult.preview_rows.map((row) => (
                      <tr key={row.row_number} className={row.status === 'invalid' || row.status === 'duplicate' ? 'bg-red-50/30' : ''}>
                        <td className="px-3 py-2.5 font-mono font-bold text-slate-500">{row.row_number}</td>
                        <td className="px-3 py-2.5 whitespace-nowrap">
                          <RowStatusBadge status={row.status} />
                        </td>
                        {validationResult.preview_columns.map((col) => {
                          const cellState = row.cell_statuses?.[col] || 'ok';
                          const cellCls =
                            cellState === 'error'
                              ? 'bg-red-100/80 text-red-900 font-bold border-l-2 border-red-500'
                              : cellState === 'warning'
                                ? 'bg-amber-50 text-amber-900'
                                : 'text-slate-800';
                          const val = row.cells?.[col];
                          return (
                            <td key={col} className={`px-3 py-2.5 whitespace-nowrap ${cellCls}`}>
                              {val !== undefined && val !== '' ? val : <span className="italic text-slate-400">empty</span>}
                            </td>
                          );
                        })}
                        <td className="px-3 py-2.5 text-[11px] max-w-xs">
                          {row.errors.length > 0 && (
                            <div className="text-red-700 font-medium">{row.errors[0]}</div>
                          )}
                          {row.errors.length === 0 && row.warnings.length > 0 && (
                            <div className="text-amber-700">{row.warnings[0]}</div>
                          )}
                          {row.errors.length === 0 && row.warnings.length === 0 && (
                            <span className="text-emerald-600 font-medium">OK</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Section 4: Import Confirmation */}
          <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Database size={17} className="text-blue-600" />
                <div>
                  <h2 className="text-sm font-bold text-slate-900">4. Import Confirmation</h2>
                  <p className="text-xs text-slate-500">
                    Valid records are committed transactionally to isolated storage (<span className="font-mono">backend/data/imports.duckdb</span>).
                  </p>
                </div>
              </div>
            </div>

            {validationResult.duplicate_file_detected && (
              <div className="bg-amber-50 border border-amber-200 rounded-xl p-3.5 text-xs text-amber-900 flex items-start gap-2.5">
                <AlertTriangle size={16} className="text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-bold">Accidental Double-Import Prevention Active</p>
                  <p className="mt-0.5">
                    This exact CSV file was already committed in batch <span className="font-mono font-bold">{validationResult.previous_batch_id}</span>. Duplicate confirmation is blocked.
                  </p>
                </div>
              </div>
            )}

            {confirmedBatch && (
              <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-4 text-xs text-emerald-900 flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <CheckCircle2 size={20} className="text-emerald-600 shrink-0 mt-0.5" />
                  <div className="space-y-1">
                    <p className="text-sm font-bold">
                      Import Confirmed — Batch {confirmedBatch.batch_id}
                    </p>
                    <p>
                      Committed <strong>{confirmedBatch.imported_rows}</strong> record(s) into isolated batch storage
                      {confirmedBatch.skipped_rows > 0 ? ` (${confirmedBatch.skipped_rows} skipped per duplicate policy)` : ''}.
                      Status: <strong>{confirmedBatch.status}</strong>.
                    </p>
                    <p className="text-[11px] text-emerald-700">
                      Canonical 1,918-account cohort and active model remain untouched. No predictions were run.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleInspectBatch(confirmedBatch.batch_id)}
                  className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold shrink-0"
                >
                  Inspect Batch
                </button>
              </div>
            )}

            {confirmError && (
              <div className="bg-red-50 border border-red-200 rounded-xl p-3.5 text-xs text-red-800 flex items-start gap-2.5">
                <AlertCircle size={17} className="text-red-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-bold">Import Confirmation Failed</p>
                  <p className="mt-0.5">{confirmError}</p>
                </div>
              </div>
            )}

            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pt-1">
              <div className="flex flex-col sm:flex-row sm:items-center gap-2 text-xs">
                <label className="font-bold text-slate-700" htmlFor="dup-policy-select">
                  Prior-Import Duplicate Policy:
                </label>
                <select
                  id="dup-policy-select"
                  value={duplicatePolicy}
                  onChange={(e) => setDuplicatePolicy(e.target.value)}
                  disabled={confirming || Boolean(confirmedBatch)}
                  className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs font-medium text-slate-800"
                >
                  <option value="skip">Skip Organization IDs already in prior imports (Recommended)</option>
                  <option value="fail_on_duplicate">Reject entire batch if any Organization ID was previously imported</option>
                </select>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleClearFile}
                  disabled={confirming}
                  className="px-4 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold"
                >
                  {confirmedBatch ? 'Upload Another CSV' : 'Cancel'}
                </button>
                <button
                  type="button"
                  onClick={handleConfirmImport}
                  disabled={!validationResult.can_confirm || confirming || Boolean(confirmedBatch)}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-xs disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  {confirming ? (
                    <>
                      <Loader2 size={14} className="animate-spin" />
                      <span>Importing Batch...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles size={14} />
                      <span>Confirm & Import {validationResult.valid_rows} Valid Record(s)</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </section>
        </>
      )}

      {/* Section 5: Import History */}
      <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <History size={17} className="text-blue-600" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">5. Import History</h2>
              <p className="text-xs text-slate-500">
                Audit log of isolated batch imports ({historyData?.total_batches ?? 0} batches · {historyData?.total_imported_rows ?? 0} total imported rows)
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={loadHistory}
            disabled={historyLoading}
            className="text-xs font-semibold text-blue-600 hover:text-blue-800 self-start sm:self-center"
          >
            Refresh History
          </button>
        </div>

        {historyError && (
          <div className="p-4 text-xs text-red-700 bg-red-50 border-b border-red-100">
            {historyError}
          </div>
        )}

        {historyLoading && batches.length === 0 ? (
          <div className="py-12 flex flex-col items-center justify-center text-slate-500">
            <Loader2 size={24} className="animate-spin text-blue-600 mb-2" />
            <p className="text-xs">Loading import audit log...</p>
          </div>
        ) : batches.length === 0 ? (
          <div className="py-12 px-6 text-center text-xs text-slate-500">
            No CSV batches have been imported yet. Upload and validate a CSV above to create your first isolated batch.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="bg-[#0F172A] text-slate-200">
                <tr>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Batch ID</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Filename</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Upload Date</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Uploaded By</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Total</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Imported</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-right">Failed</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider">Status</th>
                  <th className="px-3 py-3 text-[10px] font-bold uppercase tracking-wider text-center">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {batches.map((b) => (
                  <tr
                    key={b.batch_id}
                    onClick={() => handleInspectBatch(b.batch_id)}
                    className="hover:bg-blue-50/40 cursor-pointer transition-colors"
                  >
                    <td className="px-3 py-3 font-mono font-bold text-slate-900 whitespace-nowrap">{b.batch_id}</td>
                    <td className="px-3 py-3 font-medium text-slate-800 whitespace-nowrap">{b.filename}</td>
                    <td className="px-3 py-3 text-slate-600 whitespace-nowrap">{b.uploaded_at}</td>
                    <td className="px-3 py-3 text-slate-700 whitespace-nowrap">{b.uploaded_by}</td>
                    <td className="px-3 py-3 text-right font-semibold text-slate-800">{b.total_rows}</td>
                    <td className="px-3 py-3 text-right font-bold text-emerald-700">{b.imported_rows}</td>
                    <td className="px-3 py-3 text-right font-bold text-red-600">{b.invalid_rows}</td>
                    <td className="px-3 py-3 whitespace-nowrap">
                      <BatchStatusBadge status={b.status} />
                    </td>
                    <td className="px-3 py-3 text-center whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleInspectBatch(b.batch_id);
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-50 hover:bg-blue-600 text-blue-700 hover:text-white text-[11px] font-semibold transition-colors"
                      >
                        <Eye size={12} />
                        <span>Summary</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Batch Detail Modal */}
      <ImportBatchModal
        batchId={selectedBatchId}
        detail={batchDetail}
        loading={batchDetailLoading}
        error={batchDetailError}
        onClose={() => setSelectedBatchId(null)}
      />
    </div>
  );
}
