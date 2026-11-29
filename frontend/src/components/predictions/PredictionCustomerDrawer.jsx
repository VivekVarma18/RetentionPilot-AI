import React, { useEffect } from 'react';
import {
  X,
  Building2,
  ShieldAlert,
  Calendar,
  Clock,
  DollarSign,
  Info,
  AlertCircle,
  Hash,
  Target,
} from 'lucide-react';

function RiskBadge({ risk }) {
  const cls =
    risk === 'High Risk'
      ? 'bg-red-50 text-red-700 border-red-200'
      : risk === 'Medium Risk'
        ? 'bg-amber-50 text-amber-800 border-amber-200'
        : 'bg-emerald-50 text-emerald-700 border-emerald-200';
  const dotCls =
    risk === 'High Risk' ? 'bg-red-500' : risk === 'Medium Risk' ? 'bg-amber-500' : 'bg-emerald-500';
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${cls}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dotCls}`} />
      <span>{risk}</span>
    </span>
  );
}

export default function PredictionCustomerDrawer({ record, onClose, onCreateTask }) {
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  if (!record) return null;

  const probPct = Number(record.predicted_churn_probability || 0) * 100;
  const barColor =
    record.risk_category === 'High Risk'
      ? '#EF4444'
      : record.risk_category === 'Medium Risk'
        ? '#F59E0B'
        : '#10B981';

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label={`Prediction Detail #${record.organization_id}`}
    >
      <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-[2px]" onClick={onClose} />

      <div className="relative z-10 w-full max-w-xl bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden">
        {/* Top Navy Header */}
        <div className="bg-[#0F172A] text-white px-6 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-600/20 border border-blue-400/30 flex items-center justify-center text-blue-300">
              <Building2 size={20} />
            </div>
            <div>
              <h2 className="text-base font-bold">Organization #{record.organization_id}</h2>
              <p className="text-xs text-slate-400">
                {[record.industry, record.plan_tier, record.country].filter(Boolean).join(' · ') ||
                  (record.source_type === 'canonical' ? 'Canonical 1,918 Cohort Record' : 'Imported Organization Record')}
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            aria-label="Close prediction detail"
          >
            <X size={20} />
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5 bg-[#F8FAFC]">
          {/* Risk & Audit Header */}
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
            <RiskBadge risk={record.risk_category} />
            <div className="text-right text-xs">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                Stored Prediction Run
              </span>
              <span className="font-mono font-bold text-slate-800">{record.run_id}</span>
            </div>
          </div>

          {/* Model Probability Output */}
          <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
            <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
              <ShieldAlert size={16} className="text-blue-600" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                Stored Churn Probability Estimate
              </h3>
            </div>

            <div>
              <div className="flex items-baseline justify-between mb-1.5">
                <span className="text-xs font-semibold text-slate-600">
                  Predicted Churn Probability (gradient_boosting_initial.pkl)
                </span>
                <span className="text-2xl font-black" style={{ color: barColor }}>
                  {record.churn_probability_pct}
                </span>
              </div>
              <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all"
                  style={{ width: `${Math.min(100, Math.max(0, probPct))}%`, backgroundColor: barColor }}
                />
              </div>
              <div className="flex justify-between text-[10px] text-slate-400 mt-1">
                <span>Low Risk (&lt;30%)</span>
                <span>Medium Risk (30–60%)</span>
                <span>High Risk (≥60%)</span>
              </div>
            </div>

            <div className="bg-blue-50/70 border border-blue-100 rounded-lg p-3 flex items-start gap-2.5 text-xs text-slate-700">
              <Info size={15} className="text-blue-600 shrink-0 mt-0.5" />
              <p className="leading-relaxed">
                This value is a stored statistical model estimate from run{' '}
                <span className="font-mono font-semibold">{record.run_id}</span>, not a guaranteed future cancellation.
                Inspecting this customer displays persisted run results and does not trigger new inference.
              </p>
            </div>
          </section>

          {/* Organization Attributes */}
          <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800 border-b border-slate-100 pb-3">
              Organization & Lifecycle Telemetry
            </h3>

            <div className="grid grid-cols-2 gap-4 text-xs">
              <div>
                <span className="text-slate-400 block">Organization ID</span>
                <span className="font-mono font-bold text-slate-900 mt-0.5 block">#{record.organization_id}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Industry</span>
                <span className="font-semibold text-slate-900 mt-0.5 block">{record.industry || 'Not provided'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Subscription Plan</span>
                <span className="font-semibold text-slate-900 mt-0.5 block">{record.plan_tier || 'Not provided'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Country / Company Size</span>
                <span className="font-semibold text-slate-900 mt-0.5 block">
                  {[record.country, record.employee_band].filter(Boolean).join(' · ') || 'Not provided'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Customer Tenure</span>
                <span className="font-semibold text-slate-900 mt-0.5 inline-flex items-center gap-1">
                  <Calendar size={12} className="text-slate-400" />
                  {record.customer_tenure_days !== null && record.customer_tenure_days !== undefined
                    ? `${record.customer_tenure_days} days`
                    : 'Not provided'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Subscription Age</span>
                <span className="font-semibold text-slate-900 mt-0.5 inline-flex items-center gap-1">
                  <Clock size={12} className="text-slate-400" />
                  {record.subscription_age_days !== null && record.subscription_age_days !== undefined
                    ? `${record.subscription_age_days} days`
                    : 'Not provided'}
                </span>
              </div>
            </div>
          </section>

          {/* Historical Paid Revenue (Strict separation from CLV) */}
          <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-3">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-800">
                <DollarSign size={15} className="text-emerald-600" />
                Historical Paid Revenue
              </span>
              <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                Past Collections Only
              </span>
            </div>

            <p className="text-xl font-black text-slate-900">
              {record.historical_paid_revenue_formatted || 'Not included in uploaded CSV'}
            </p>

            <div className="bg-amber-50/80 border border-amber-200/80 rounded-lg p-3 flex items-start gap-2 text-xs text-amber-900">
              <AlertCircle size={15} className="text-amber-600 shrink-0 mt-0.5" />
              <p className="leading-relaxed">
                <strong>Historical Paid Revenue vs. Future CLV:</strong> This figure reflects historical paid invoices and is not predicted Customer Lifetime Value (CLV).{' '}
                {record.source_type === 'canonical'
                  ? 'Predicted from customer_churn_features (customer_churn.duckdb).'
                  : 'Priority groups (P1/P2/P3) are not assigned to external imports.'}
              </p>
            </div>
          </section>

          {/* Audit Metadata */}
          <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs text-xs text-slate-600 space-y-1.5">
            <div className="flex items-center gap-1.5 font-bold text-slate-800">
              <Hash size={13} className="text-slate-400" />
              <span>Run Audit Reference</span>
            </div>
            <div>Dataset Source: <span className="font-semibold text-slate-900">{record.source_type === 'canonical' ? 'Canonical Cohort (1,918)' : 'Imported Batch'}</span></div>
            <div>Prediction Run ID: <span className="font-mono text-slate-900">{record.run_id}</span></div>
            <div>Batch / Source ID: <span className="font-mono text-slate-900">{record.batch_id}</span></div>
            <div>Prediction Timestamp: <span className="text-slate-900">{record.predicted_at}</span></div>
          </section>
        </div>

        <div className="px-6 py-3 bg-white border-t border-slate-200 flex items-center justify-between gap-3 text-xs text-slate-500 shrink-0">
          <span>
            {record.source_type === 'canonical' ? 'Canonical cohort prediction · Read-only view' : 'Stored batch prediction · Read-only view'}
          </span>
          <div className="flex items-center gap-2">
            {onCreateTask && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  const isCanonical = record.source_type === 'canonical';
                  onCreateTask({
                    source_type: isCanonical ? 'baseline' : 'imported',
                    organization_id: record.organization_id,
                    ...(isCanonical ? {} : { batch_id: record.batch_id, prediction_run_id: record.run_id }),
                    industry: record.industry,
                    plan_tier: record.plan_tier,
                    historical_paid_revenue_formatted: record.historical_paid_revenue_formatted,
                    churn_probability_pct: record.churn_probability_pct,
                    risk_category: record.risk_category,
                    priority: record.risk_category === 'High Risk' ? 'High' : 'Medium',
                  });
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white font-semibold"
              >
                <Target size={13} />
                <span>Create Retention Task</span>
              </button>
            )}
            <button
              onClick={onClose}
              className="px-4 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
