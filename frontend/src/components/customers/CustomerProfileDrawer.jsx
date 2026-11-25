import React, { useEffect } from 'react';
import {
  X,
  Building2,
  CreditCard,
  Users,
  Activity,
  ShieldAlert,
  DollarSign,
  Calendar,
  Clock,
  AlertCircle,
  Info,
  Globe,
  Layers,
  CheckCircle2,
  Loader2,
  Sparkles,
  Target,
} from 'lucide-react';

function RiskBadge({ risk }) {
  const styles = {
    High: 'bg-red-50 text-red-700 border-red-200',
    Medium: 'bg-amber-50 text-amber-700 border-amber-200',
    Low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  };
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${styles[risk] || styles.Low}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${risk === 'High' ? 'bg-red-500' : risk === 'Medium' ? 'bg-amber-500' : 'bg-emerald-500'}`} />
      {risk} Risk
    </span>
  );
}

function ValueBadge({ tier }) {
  const styles = {
    High: 'bg-blue-50 text-blue-700 border-blue-200',
    Medium: 'bg-slate-100 text-slate-700 border-slate-200',
    Low: 'bg-slate-50 text-slate-600 border-slate-200',
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold border ${styles[tier] || styles.Low}`}>
      {tier} Value
    </span>
  );
}

function PriorityBadge({ group }) {
  const isP1 = group?.startsWith('Priority 1');
  const isP2 = group?.startsWith('Priority 2');
  const cls = isP1
    ? 'bg-red-100 text-red-800 border-red-200'
    : isP2
      ? 'bg-amber-50 text-amber-800 border-amber-200'
      : 'bg-emerald-50 text-emerald-800 border-emerald-200';
  return (
    <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-bold border ${cls}`}>
      {group}
    </span>
  );
}

function MetricBox({ label, value, subtext, accentColor }) {
  return (
    <div className="bg-slate-50/80 border border-slate-200/80 rounded-lg p-3">
      <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mt-1 text-lg font-extrabold text-slate-900" style={accentColor ? { color: accentColor } : undefined}>
        {value ?? '—'}
      </p>
      {subtext && <p className="mt-0.5 text-[11px] text-slate-500">{subtext}</p>}
    </div>
  );
}

export default function CustomerProfileDrawer({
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

  const probPct = profile ? (profile.predicted_churn_probability * 100) : 0;
  const probBarColor =
    profile?.risk_category === 'High'
      ? '#EF4444'
      : profile?.risk_category === 'Medium'
        ? '#F59E0B'
        : '#10B981';

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={`Customer Profile #${organizationId}`}>
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-slate-900/50 backdrop-blur-[2px] transition-opacity"
        onClick={onClose}
      />

      {/* Drawer Panel */}
      <div className="relative z-10 w-full max-w-2xl bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden">
        {/* Top Navy Header */}
        <div className="bg-[#0F172A] text-white px-6 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-600/20 border border-blue-400/30 flex items-center justify-center text-blue-300">
              <Building2 size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-bold tracking-tight">Organization #{organizationId}</h2>
                {profile && (
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    profile.actual_churn === 1
                      ? 'bg-red-500/20 text-red-200 border border-red-400/30'
                      : 'bg-emerald-500/20 text-emerald-200 border border-emerald-400/30'
                  }`}>
                    Snapshot: {profile.observed_status}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-400 mt-0.5">
                {profile ? `${profile.industry} · ${profile.plan_name || profile.plan_tier} · ${profile.country}` : 'Loading canonical organization profile...'}
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            aria-label="Close customer profile"
          >
            <X size={20} />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 bg-[#F8FAFC]">
          {loading && (
            <div className="flex flex-col items-center justify-center py-20 text-slate-500">
              <Loader2 size={28} className="animate-spin text-blue-600 mb-3" />
              <p className="text-sm font-medium">Loading customer profile from DuckDB & cohort store...</p>
            </div>
          )}

          {!loading && error && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-5 text-red-800">
              <div className="flex items-start gap-3">
                <AlertCircle size={20} className="text-red-600 shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-sm font-bold">Failed to load customer profile</h3>
                  <p className="text-xs text-red-700 mt-1">{error}</p>
                  {onRetry && (
                    <button
                      onClick={onRetry}
                      className="mt-3 px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white text-xs font-semibold rounded-lg transition-colors"
                    >
                      Retry
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}

          {!loading && !error && profile && (
            <>
              {/* Badges Summary Bar */}
              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <RiskBadge risk={profile.risk_category} />
                  <ValueBadge tier={profile.value_tier} />
                  <PriorityBadge group={profile.priority_group} />
                </div>
                <div className="text-right">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">Snapshot Reference</span>
                  <span className="text-xs font-semibold text-slate-700">30-Sep-2025 Cohort</span>
                </div>
              </div>

              {/* Risk & Prioritization Card */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
                  <ShieldAlert size={16} className="text-blue-600" />
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                    Churn Risk Prediction & Prioritization
                  </h3>
                </div>

                <div>
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="text-xs font-semibold text-slate-600">Predicted Churn Probability (Gradient Boosting)</span>
                    <span className="text-xl font-black" style={{ color: probBarColor }}>
                      {profile.churn_probability_pct}
                    </span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${Math.min(100, Math.max(0, probPct))}%`, backgroundColor: probBarColor }}
                    />
                  </div>
                  <div className="flex justify-between text-[10px] text-slate-400 mt-1">
                    <span>0% (Low &lt;30%)</span>
                    <span>30% (Medium 30–60%)</span>
                    <span>60%+ (High Risk)</span>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-1">
                  <MetricBox
                    label="Risk Category"
                    value={profile.risk_category}
                    subtext="Threshold: <30% / 30-60% / ≥60%"
                    accentColor={probBarColor}
                  />
                  <MetricBox
                    label="Priority Classification"
                    value={profile.priority_group.split(' - ')[0]}
                    subtext={profile.priority_group.split(' - ')[1] || 'Triage Matrix'}
                  />
                  <MetricBox
                    label="Observed 90d Status"
                    value={profile.observed_status}
                    subtext="Ground-truth snapshot label"
                    accentColor={profile.actual_churn === 1 ? '#EF4444' : '#10B981'}
                  />
                </div>

                <div className="bg-blue-50/70 border border-blue-100 rounded-lg p-3 flex items-start gap-2.5 text-xs text-slate-700">
                  <Info size={15} className="text-blue-600 shrink-0 mt-0.5" />
                  <p className="leading-relaxed">{profile.prediction_note}</p>
                </div>
              </section>

              {/* Historical Paid Revenue vs Future CLV */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <DollarSign size={16} className="text-emerald-600" />
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                      Historical Paid Revenue & Billing
                    </h3>
                  </div>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200">
                    Past Collections Only
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  <MetricBox
                    label="Historical Paid Revenue"
                    value={profile.historical_paid_revenue_formatted}
                    subtext={`${profile.paid_invoice_count} cumulative paid invoices`}
                    accentColor="#0F172A"
                  />
                  <MetricBox
                    label="Economic Value Tier"
                    value={profile.value_tier}
                    subtext="High Value ≥ $13,196 (75th pct)"
                    accentColor={profile.value_tier === 'High' ? '#1E3A8A' : undefined}
                  />
                  <MetricBox
                    label="90-Day Paid Revenue"
                    value={profile.paid_revenue_90d_formatted ?? '—'}
                    subtext={profile.paid_invoice_count_90d !== null ? `${profile.paid_invoice_count_90d} paid invoices (90d)` : undefined}
                  />
                  <MetricBox
                    label="90-Day Total Invoices"
                    value={profile.total_invoices_90d ?? '—'}
                    subtext={profile.failed_invoice_count_90d !== null ? `${profile.failed_invoice_count_90d} failed · ${profile.open_invoice_count_90d ?? 0} open` : undefined}
                  />
                  <MetricBox
                    label="90-Day Refunded"
                    value={profile.refunded_amount_90d_formatted ?? '—'}
                    subtext={profile.refunded_invoice_count_90d !== null ? `${profile.refunded_invoice_count_90d} refunded invoices` : undefined}
                  />
                  <MetricBox
                    label="Payment Failure Rate (90d)"
                    value={profile.payment_failure_rate_90d_pct ?? '—'}
                    subtext="Failed / total 90d invoices"
                    accentColor={(profile.payment_failure_rate_90d ?? 0) > 0 ? '#F59E0B' : undefined}
                  />
                </div>

                {/* Validated Future Value & 12M Survival Scenario (Phase 6) */}
                {profile.estimated_future_rev_90d != null && (
                  <div className="pt-2 border-t border-slate-100 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-blue-800">
                        Forward-Looking Value Estimates
                      </span>
                      <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200">
                        {profile.clv_methodology_label || '90d ML + 12M Survival Scenario'}
                      </span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <MetricBox
                        label="Est. 90-Day Future Rev"
                        value={profile.estimated_future_rev_90d_formatted}
                        subtext="Validated 5-fold OOF GBR"
                        accentColor="#1E3A8A"
                      />
                      <MetricBox
                        label="12M CLV Scenario"
                        value={profile.projected_clv_12m_scenario_formatted}
                        subtext="Survival-adjusted projection"
                        accentColor="#10B981"
                      />
                      <MetricBox
                        label="12M Churn Exposure"
                        value={profile.revenue_at_risk_12m != null ? `$${profile.revenue_at_risk_12m.toLocaleString(undefined, { maximumFractionDigits: 0 })}` : '—'}
                        subtext="Expected churn loss (12M)"
                        accentColor={(profile.revenue_at_risk_12m ?? 0) > 1000 ? '#EF4444' : undefined}
                      />
                    </div>
                  </div>
                )}

                {/* Explicit Historical Revenue vs Predicted CLV distinction */}
                <div className="bg-amber-50/80 border border-amber-200/80 rounded-lg p-3 flex items-start gap-2.5 text-xs text-amber-900">
                  <AlertCircle size={15} className="text-amber-600 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-bold">Historical Revenue vs. Predicted CLV: </span>
                    {profile.revenue_vs_clv_note}
                  </div>
                </div>
              </section>

              {/* Organization & Subscription Profile */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
                  <CreditCard size={16} className="text-blue-600" />
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                    Organization & Subscription Lifecycle
                  </h3>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-y-3.5 gap-x-4 text-xs">
                  <div>
                    <span className="text-slate-400 font-medium block">Industry Vertical</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block">{profile.industry}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Country</span>
                    <span className="font-semibold text-slate-900 mt-0.5 inline-flex items-center gap-1">
                      <Globe size={12} className="text-slate-400" /> {profile.country}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Company Size</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block">{profile.employee_band} employees</span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Subscription Plan</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block">
                      {profile.plan_name || profile.plan_tier}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Plan Tier</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block">{profile.plan_tier}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Provisioned Seats</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block">{profile.seats ?? '—'}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Customer Tenure</span>
                    <span className="font-semibold text-slate-900 mt-0.5 inline-flex items-center gap-1">
                      <Calendar size={12} className="text-slate-400" /> {profile.customer_tenure_days} days
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Subscription Age</span>
                    <span className="font-semibold text-slate-900 mt-0.5 inline-flex items-center gap-1">
                      <Clock size={12} className="text-slate-400" /> {profile.subscription_age_days} days
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 font-medium block">Acquisition Channel</span>
                    <span className="font-semibold text-slate-900 mt-0.5 block capitalize">
                      {profile.acquisition_channel || 'Not recorded'}
                    </span>
                  </div>
                  {profile.signed_up_on && (
                    <div>
                      <span className="text-slate-400 font-medium block">Signed Up On</span>
                      <span className="font-semibold text-slate-900 mt-0.5 block">{profile.signed_up_on}</span>
                    </div>
                  )}
                  {profile.subscription_id && (
                    <div>
                      <span className="text-slate-400 font-medium block">Subscription ID</span>
                      <span className="font-mono font-semibold text-slate-700 mt-0.5 block">#{profile.subscription_id}</span>
                    </div>
                  )}
                </div>
              </section>

              {/* Users & Engagement Metrics */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
                  <Activity size={16} className="text-blue-600" />
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                    User Provisioning & Product Engagement
                  </h3>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <MetricBox
                    label="Total Users"
                    value={profile.total_users ?? '—'}
                    subtext="Provisioned users"
                  />
                  <MetricBox
                    label="Active Users"
                    value={profile.active_users ?? '—'}
                    subtext={`${profile.deactivated_users ?? 0} deactivated`}
                    accentColor="#10B981"
                  />
                  <MetricBox
                    label="Active User Ratio"
                    value={profile.active_user_ratio_pct}
                    subtext="Active / total ratio"
                    accentColor={profile.active_user_ratio < 0.5 ? '#EF4444' : '#1E3A8A'}
                  />
                  <MetricBox
                    label="Days Since Activity"
                    value={profile.days_since_last_activity !== null ? `${profile.days_since_last_activity}d` : '—'}
                    subtext={profile.last_activity ? `Last: ${profile.last_activity}` : 'Snapshot recency'}
                  />
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <MetricBox label="Usage Events (30d)" value={profile.usage_events_30d?.toLocaleString() ?? '—'} />
                  <MetricBox label="Usage Events (60d)" value={profile.usage_events_60d?.toLocaleString() ?? '—'} />
                  <MetricBox label="Usage Events (90d)" value={profile.usage_events_90d?.toLocaleString() ?? '—'} />
                </div>
              </section>

              {/* Explainability Availability Transparency Notice */}
              <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
                <div className="flex items-start gap-2.5 text-xs text-slate-600">
                  <Sparkles size={16} className="text-slate-400 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-bold text-slate-800 block mb-0.5">
                      Explainability & Account Audit Scope
                    </span>
                    <p className="leading-relaxed">{profile.shap_availability_note}</p>
                  </div>
                </div>
              </section>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3 bg-white border-t border-slate-200 flex items-center justify-between gap-3 text-xs text-slate-500 shrink-0">
          <span>Read-only snapshot record · Canonical 1,918-account cohort</span>
          <div className="flex items-center gap-2">
            {profile && onCreateTask && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onCreateTask({
                    source_type: 'baseline',
                    organization_id: profile.organization_id,
                    industry: profile.industry,
                    plan_tier: profile.plan_tier,
                    historical_paid_revenue_formatted: profile.historical_paid_revenue_formatted,
                    churn_probability_pct: profile.churn_probability_pct,
                    risk_category: profile.risk_category,
                    priority: profile.risk_category === 'High' ? 'High' : 'Medium',
                  });
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white font-semibold transition-colors"
              >
                <Target size={13} />
                <span>Create Retention Task</span>
              </button>
            )}
            <button
              onClick={onClose}
              className="px-4 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold transition-colors"
            >
              Close Profile
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
