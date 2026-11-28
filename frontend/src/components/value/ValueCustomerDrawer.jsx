import React, { useEffect } from 'react';
import {
  X,
  DollarSign,
  ShieldAlert,
  Target,
  AlertCircle,
  Loader2,
  TrendingUp,
  Clock,
  Layers,
} from 'lucide-react';

function RiskPill({ risk }) {
  if (!risk) return <span className="text-xs text-slate-400">Not scored</span>;
  const tier = String(risk).trim().replace(/\s*risk$/i, '');
  const cls =
    tier === 'High'
      ? 'bg-red-50 text-red-700 border-red-200'
      : tier === 'Medium'
        ? 'bg-amber-50 text-amber-700 border-amber-200'
        : 'bg-emerald-50 text-emerald-700 border-emerald-200';
  return <span className={`px-2.5 py-1 rounded-full text-xs font-bold border ${cls}`}>{tier} Risk</span>;
}

function ValuePill({ tier }) {
  const cls =
    tier === 'High'
      ? 'bg-blue-50 text-blue-700 border-blue-200'
      : tier === 'Medium'
        ? 'bg-slate-100 text-slate-700 border-slate-200'
        : 'bg-slate-50 text-slate-600 border-slate-200';
  return <span className={`px-2.5 py-1 rounded-full text-xs font-bold border ${cls}`}>{tier} Value</span>;
}

export default function ValueCustomerDrawer({
  organizationId,
  profile,
  loading,
  error,
  onClose,
  onRetry,
  onCreateTask,
}) {
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  if (!organizationId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/50 backdrop-blur-[1px]" role="dialog" aria-modal="true">
      <div className="fixed inset-0" onClick={onClose} />
      <aside className="relative w-full max-w-2xl bg-[#F8FAFC] h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden">
        <div className="px-6 py-4 bg-[#0F172A] text-white flex items-center justify-between">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-blue-300">
              Customer Value & CLV Dossier
            </p>
            <h2 className="text-lg font-extrabold tracking-tight mt-0.5">
              Organization #{organizationId}
              {profile && (
                <span className="ml-2 text-xs font-semibold text-slate-300">
                  · {profile.source_type === 'baseline' ? 'Baseline Cohort' : `Imported Batch (${profile.batch_id})`}
                </span>
              )}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10"
            aria-label="Close value drawer"
          >
            <X size={20} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {loading ? (
            <div className="py-20 flex flex-col items-center justify-center text-slate-500">
              <Loader2 size={28} className="animate-spin text-blue-600 mb-3" />
              <p className="text-sm font-medium">Loading valuation profile...</p>
            </div>
          ) : error ? (
            <div className="bg-red-50 border border-red-200 rounded-xl p-5 text-red-800 space-y-3">
              <p className="text-sm font-bold flex items-center gap-2">
                <AlertCircle size={16} /> Unable to load customer value profile
              </p>
              <p className="text-xs">{error}</p>
              <button
                type="button"
                onClick={onRetry}
                className="px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-semibold"
              >
                Retry
              </button>
            </div>
          ) : profile && (
            <>
              <div className="bg-white rounded-xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <ValuePill tier={profile.value_tier} />
                  <RiskPill risk={profile.risk_category} />
                  {profile.priority_group && (
                    <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">
                      {profile.priority_group}
                    </span>
                  )}
                </div>
                {onCreateTask && (
                  <button
                    type="button"
                    onClick={() => {
                      onCreateTask({
                        source_type: profile.source_type,
                        organization_id: profile.organization_id,
                        batch_id: profile.batch_id || null,
                        title: `Value protection outreach for Org #${profile.organization_id} (${profile.value_tier} Value)`,
                        priority: profile.risk_category === 'High' ? 'High' : 'Medium',
                        task_type: 'Renewal Discussion',
                      });
                    }}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold"
                  >
                    <Target size={13} />
                    <span>Create Retention Task</span>
                  </button>
                )}
              </div>

              {/* Historical Revenue Card */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                  <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-800">
                    <DollarSign size={15} className="text-emerald-600" />
                    Historical Paid Revenue (Verified Past Collections)
                  </span>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                    Observed As Of Snapshot
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                    <p className="text-[10px] font-bold uppercase text-slate-500">Historical Paid Revenue</p>
                    <p className="text-lg font-extrabold text-slate-900 mt-0.5">{profile.historical_paid_revenue_formatted}</p>
                    <p className="text-[11px] text-slate-500">
                      {profile.paid_invoice_count != null ? `${profile.paid_invoice_count} paid invoices` : 'Verified historical ledger'}
                    </p>
                  </div>
                  <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                    <p className="text-[10px] font-bold uppercase text-slate-500">Value Segment</p>
                    <p className="text-lg font-extrabold text-[#1E3A8A] mt-0.5">{profile.value_tier}</p>
                    <p className="text-[11px] text-slate-500">High Value &ge; $13,196</p>
                  </div>
                  <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                    <p className="text-[10px] font-bold uppercase text-slate-500">Prior 90d Revenue</p>
                    <p className="text-lg font-extrabold text-slate-900 mt-0.5">
                      {profile.paid_revenue_90d != null ? `$${profile.paid_revenue_90d.toLocaleString()}` : '—'}
                    </p>
                    <p className="text-[11px] text-slate-500">Trailing billing run-rate</p>
                  </div>
                </div>
              </section>

              {/* Estimated Future CLV Card */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                  <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-800">
                    <TrendingUp size={15} className="text-blue-600" />
                    Forward-Looking CLV & Retention Risk Exposure
                  </span>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200">
                    {profile.clv_source}
                  </span>
                </div>

                {profile.estimated_future_rev_90d != null ? (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="bg-blue-50/50 border border-blue-200 rounded-lg p-3">
                      <p className="text-[10px] font-bold uppercase text-blue-800">Est. 90-Day Future Rev</p>
                      <p className="text-lg font-extrabold text-[#1E3A8A] mt-0.5">{profile.estimated_future_rev_90d_formatted}</p>
                      <p className="text-[11px] text-blue-700">Validated ML Regression</p>
                    </div>
                    <div className="bg-emerald-50/50 border border-emerald-200 rounded-lg p-3">
                      <p className="text-[10px] font-bold uppercase text-emerald-800">12M CLV Scenario</p>
                      <p className="text-lg font-extrabold text-emerald-700 mt-0.5">
                        {profile.projected_clv_12m_scenario_formatted || 'Pending Prediction'}
                      </p>
                      <p className="text-[11px] text-emerald-700">Survival-adjusted (non-ML)</p>
                    </div>
                    <div className="bg-red-50/50 border border-red-200 rounded-lg p-3">
                      <p className="text-[10px] font-bold uppercase text-red-800">12M Churn Exposure</p>
                      <p className="text-lg font-extrabold text-red-600 mt-0.5">
                        {profile.revenue_at_risk_12m != null ? `$${profile.revenue_at_risk_12m.toLocaleString(undefined, { maximumFractionDigits: 2 })}` : '—'}
                      </p>
                      <p className="text-[11px] text-red-700">
                        {profile.churn_probability_pct ? `At ${profile.churn_probability_pct} churn prob` : 'Requires churn score'}
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-700">
                    {profile.clv_status_note}
                  </div>
                )}

                <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900 flex items-start gap-2">
                  <AlertCircle size={15} className="text-amber-600 shrink-0 mt-0.5" />
                  <div>
                    <strong>Historical Revenue vs. Estimated CLV: </strong>
                    {profile.historical_vs_clv_distinction}
                  </div>
                </div>
              </section>

              {/* Firmographics & Methodology */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 grid grid-cols-2 sm:grid-cols-3 gap-4 text-xs">
                <div>
                  <span className="text-slate-400 block">Industry</span>
                  <span className="font-semibold text-slate-900">{profile.industry}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Plan</span>
                  <span className="font-semibold text-slate-900">{profile.plan_name || profile.plan_tier}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Country</span>
                  <span className="font-semibold text-slate-900">{profile.country || '—'}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Tenure</span>
                  <span className="font-semibold text-slate-900 inline-flex items-center gap-1">
                    <Clock size={12} className="text-slate-400" />
                    {profile.customer_tenure_days != null ? `${profile.customer_tenure_days} days` : '—'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block">Subscription Age</span>
                  <span className="font-semibold text-slate-900">
                    {profile.subscription_age_days != null ? `${profile.subscription_age_days} days` : '—'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block">Churn Probability</span>
                  <span className="font-semibold text-slate-900 inline-flex items-center gap-1">
                    <ShieldAlert size={12} className="text-slate-400" />
                    {profile.churn_probability_pct || 'Not scored'}
                  </span>
                </div>
                <div className="col-span-2 sm:col-span-3 pt-2 border-t border-slate-100 text-[11px] text-slate-600 flex items-start gap-2">
                  <Layers size={14} className="text-blue-600 shrink-0 mt-0.5" />
                  <span><strong>Methodology Note:</strong> {profile.clv_status_note}</span>
                </div>
              </section>
            </>
          )}
        </div>
      </aside>
    </div>
  );
}
