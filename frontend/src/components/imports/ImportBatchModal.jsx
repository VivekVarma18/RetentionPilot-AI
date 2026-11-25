import React, { useEffect } from 'react';
import {
  X,
  FileSpreadsheet,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  ShieldCheck,
  Database,
  Loader2,
  AlertCircle,
  Cpu,
} from 'lucide-react';

function StatusBadge({ status }) {
  const s = status || '';
  const cls = s === 'Completed'
    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
    : s.startsWith('Completed')
      ? 'bg-amber-50 text-amber-800 border-amber-200'
      : 'bg-red-50 text-red-700 border-red-200';
  const Icon = s === 'Completed' ? CheckCircle2 : s.startsWith('Completed') ? AlertTriangle : XCircle;
  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold border ${cls}`}>
      <Icon size={12} />
      <span>{status}</span>
    </span>
  );
}

export default function ImportBatchModal({ batchId, detail, loading, error, onClose }) {
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  if (!batchId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={`Import Batch ${batchId}`}>
      <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-[2px]" onClick={onClose} />

      <div className="relative z-10 w-full max-w-2xl bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden">
        {/* Header */}
        <div className="bg-[#0F172A] text-white px-6 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-600/20 border border-blue-400/30 flex items-center justify-center text-blue-300">
              <FileSpreadsheet size={20} />
            </div>
            <div>
              <h2 className="text-base font-bold font-mono">{batchId}</h2>
              <p className="text-xs text-slate-400">
                {detail ? `${detail.filename} · Uploaded by ${detail.uploaded_by}` : 'Loading batch audit details...'}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            aria-label="Close batch detail"
          >
            <X size={20} />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5 bg-[#F8FAFC]">
          {loading && (
            <div className="py-20 flex flex-col items-center justify-center text-slate-500">
              <Loader2 size={28} className="animate-spin text-blue-600 mb-3" />
              <p className="text-sm font-medium">Loading batch audit summary...</p>
            </div>
          )}

          {!loading && error && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3 text-red-800 text-xs">
              <AlertCircle size={18} className="text-red-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">Could not load batch details</p>
                <p className="mt-0.5">{error}</p>
              </div>
            </div>
          )}

          {!loading && !error && detail && (
            <>
              {/* Status & Metadata */}
              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
                <StatusBadge status={detail.status} />
                <span className="text-xs text-slate-500">{detail.uploaded_at}</span>
              </div>

              {/* Counts Grid */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {[
                  { label: 'Total Rows', value: detail.total_rows, color: 'text-slate-900' },
                  { label: 'Imported Rows', value: detail.imported_rows, color: 'text-emerald-600' },
                  { label: 'Skipped (Prior)', value: detail.skipped_rows, color: 'text-amber-600' },
                  { label: 'Invalid Rows', value: detail.invalid_rows, color: 'text-red-600' },
                  { label: 'Duplicate Rows', value: detail.duplicate_rows, color: 'text-red-600' },
                  { label: 'Warnings', value: detail.warning_count, color: 'text-amber-600' },
                ].map((m) => (
                  <div key={m.label} className="bg-white rounded-lg border border-slate-200 p-3">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{m.label}</p>
                    <p className={`text-xl font-black mt-1 ${m.color}`}>{m.value.toLocaleString()}</p>
                  </div>
                ))}
              </div>

              {/* Model Readiness & Audit */}
              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 font-bold text-slate-800 uppercase tracking-wider text-[11px]">
                    <Cpu size={14} className="text-blue-600" />
                    Model Schema Compatibility
                  </span>
                  <span className={`px-2 py-0.5 rounded-full font-bold text-[11px] border ${
                    detail.model_ready
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : 'bg-amber-50 text-amber-800 border-amber-200'
                  }`}>
                    {detail.model_ready ? '25/25 Model Features Present' : 'Not Model-Scoring Ready'}
                  </span>
                </div>
                <p className="text-slate-600 leading-relaxed">
                  {detail.validation_summary?.model_readiness_note}
                </p>

                {detail.missing_model_features?.length > 0 && (
                  <div className="pt-2 border-t border-slate-100">
                    <p className="font-semibold text-slate-700 mb-1.5">
                      Missing ML Features ({detail.missing_model_features.length}):
                    </p>
                    <div className="flex flex-wrap gap-1">
                      {detail.missing_model_features.map((f) => (
                        <span key={f} className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]">
                          {f}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {detail.unexpected_columns?.length > 0 && (
                  <div className="pt-2 border-t border-slate-100">
                    <p className="font-semibold text-slate-700 mb-1.5">Unexpected Columns:</p>
                    <div className="flex flex-wrap gap-1">
                      {detail.unexpected_columns.map((c) => (
                        <span key={c} className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 font-mono text-[10px]">
                          {c}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                <div className="pt-2 border-t border-slate-100 grid grid-cols-2 gap-2 text-[11px] text-slate-500">
                  <div>Duplicate Policy: <strong className="text-slate-800">{detail.duplicate_policy}</strong></div>
                  <div>File Size: <strong className="text-slate-800">{(detail.file_size_bytes / 1024).toFixed(1)} KB</strong></div>
                  <div className="col-span-2 truncate">SHA-256: <span className="font-mono text-slate-700">{detail.file_hash}</span></div>
                </div>
              </div>

              {/* Sample Imported Records */}
              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-xs">
                <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-800 uppercase tracking-wider">
                    Imported Records Sample ({detail.sample_records.length} shown)
                  </span>
                  <span className="text-[11px] text-slate-400">Stored in imports.duckdb</span>
                </div>
                {detail.sample_records.length === 0 ? (
                  <p className="p-4 text-xs text-slate-500">No new rows were inserted in this batch (all candidate rows were skipped).</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs border-collapse">
                      <thead className="bg-slate-50 text-slate-500 uppercase text-[10px]">
                        <tr>
                          <th className="px-3 py-2">Org ID</th>
                          <th className="px-3 py-2">Industry</th>
                          <th className="px-3 py-2">Plan</th>
                          <th className="px-3 py-2">Country</th>
                          <th className="px-3 py-2 text-right">Hist. Revenue</th>
                          <th className="px-3 py-2 text-right">Tenure</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {detail.sample_records.map((rec) => (
                          <tr key={rec.import_record_id}>
                            <td className="px-3 py-2 font-mono font-bold text-slate-900">#{rec.organization_id}</td>
                            <td className="px-3 py-2 text-slate-700 capitalize">{rec.industry || '—'}</td>
                            <td className="px-3 py-2 text-slate-700 capitalize">{rec.plan_tier || '—'}</td>
                            <td className="px-3 py-2 text-slate-700">{rec.country || '—'}</td>
                            <td className="px-3 py-2 text-right font-semibold text-slate-800">
                              {rec.historical_paid_revenue !== null ? `$${rec.historical_paid_revenue.toLocaleString()}` : '—'}
                            </td>
                            <td className="px-3 py-2 text-right text-slate-600">
                              {rec.customer_tenure_days !== null ? `${rec.customer_tenure_days}d` : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Isolation Note */}
              <div className="bg-emerald-50/70 border border-emerald-200 rounded-xl p-3.5 flex items-start gap-2.5 text-xs text-emerald-900">
                <Database size={16} className="text-emerald-600 shrink-0 mt-0.5" />
                <p className="leading-relaxed">{detail.isolation_note}</p>
              </div>
            </>
          )}
        </div>

        <div className="px-6 py-3 bg-white border-t border-slate-200 flex justify-between items-center text-xs text-slate-500 shrink-0">
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck size={14} className="text-emerald-600" />
            Canonical 1,918 cohort isolated & preserved
          </span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
