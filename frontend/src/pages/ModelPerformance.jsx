import React, { useState, useEffect, useCallback } from 'react';
import {
  Brain,
  BarChart3,
  Target,
  CheckCircle2,
  AlertTriangle,
  TrendingUp,
  Layers,
  Info,
  Sparkles,
  FileText,
  ChevronDown,
  ChevronRight,
  Eye,
  ShieldCheck,
  Settings,
  Cpu
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar
} from 'recharts';
import KPICard from '../components/common/KPICard';
import ChartCard from '../components/common/ChartCard';
import api from '../services/api';

// ─── Brand Palette ─────────────────────────────────────────────────────────
const PALETTE = {
  navy:   '#0F172A',
  royal:  '#1E3A8A',
  blue:   '#3B82F6',
  teal:   '#10B981',
  amber:  '#F59E0B',
  red:    '#EF4444',
  slate:  '#64748B',
  purple: '#8B5CF6'
};

// ─── Confusion Matrix Cell ──────────────────────────────────────────────────
function CMCell({ label, sublabel, value, pct, bg, textColor, border }) {
  return (
    <div className={`flex flex-col items-center justify-center p-4 rounded-xl border-2 ${border} ${bg}`}>
      <span className={`text-2xl font-black tracking-tight ${textColor}`}>{value}</span>
      <span className={`text-xs font-bold mt-0.5 ${textColor}`}>{label}</span>
      <span className="text-[10px] text-slate-500 mt-0.5">{sublabel}</span>
      <span className={`text-[11px] font-semibold mt-1 px-2 py-0.5 rounded-full bg-white/70 ${textColor}`}>
        {pct} of test
      </span>
    </div>
  );
}

// ─── Feature Importance Bar ─────────────────────────────────────────────────
function FeatureRow({ item, maxImportance }) {
  const catColors = {
    'Tenure & Lifecycle':  { bar: '#1E3A8A', badge: 'bg-blue-50 text-blue-700 border-blue-200' },
    'Product Engagement':  { bar: '#10B981', badge: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
    'Firmographic':        { bar: '#8B5CF6', badge: 'bg-violet-50 text-violet-700 border-violet-200' },
    'Billing & Invoicing': { bar: '#F59E0B', badge: 'bg-amber-50 text-amber-700 border-amber-200' },
    'Account Scale':       { bar: '#64748B', badge: 'bg-slate-100 text-slate-700 border-slate-200' },
    'Monetary Value':      { bar: '#EF4444', badge: 'bg-rose-50 text-rose-700 border-rose-200' },
    'Contract & Plan':     { bar: '#0EA5E9', badge: 'bg-sky-50 text-sky-700 border-sky-200' }
  };
  const colors = catColors[item.category] || { bar: '#64748B', badge: 'bg-slate-100 text-slate-700 border-slate-200' };
  const widthPct = Math.max(4, (item.importance / maxImportance) * 100);

  return (
    <div className="flex items-center gap-3 py-2 hover:bg-slate-50 rounded-lg px-2 transition-colors">
      <span className="text-xs font-mono font-bold text-slate-400 w-5 text-right shrink-0">
        {item.rank}
      </span>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1">
          <span className="text-xs font-semibold text-slate-800 truncate">{item.display_name}</span>
          <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-full border shrink-0 ${colors.badge}`}>
            {item.category}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all"
              style={{ width: `${widthPct}%`, backgroundColor: colors.bar }}
            />
          </div>
          <span className="text-xs font-mono font-bold text-slate-700 w-12 text-right shrink-0">
            {item.importance_pct}
          </span>
        </div>
      </div>
    </div>
  );
}

// ─── Expandable Detail Card ─────────────────────────────────────────────────
function DetailCard({ icon: Icon, title, children, defaultOpen = false, accentColor = '#1E3A8A' }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between p-4 hover:bg-slate-50 transition-colors cursor-pointer"
      >
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${accentColor}15` }}>
            <Icon size={16} style={{ color: accentColor }} />
          </div>
          <span className="text-sm font-bold text-slate-900">{title}</span>
        </div>
        {open ? <ChevronDown size={16} className="text-slate-400" /> : <ChevronRight size={16} className="text-slate-400" />}
      </button>
      {open && <div className="px-4 pb-4 border-t border-slate-100 pt-3">{children}</div>}
    </div>
  );
}

// ─── Page 4: Model Performance & Explainable AI ─────────────────────────────
export default function ModelPerformance() {
  const [modelData, setModelData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [shapTab, setShapTab] = useState('importance'); // 'importance' | 'summary'
  const [shapUrls, setShapUrls] = useState({ importance: null, summary: null });

  const fetchModelData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getModelPerformance();
      setModelData(data);
      setError(null);
      try {
        const [impUrl, sumUrl] = await Promise.all([
          api.fetchModelShapImageUrl(data?.shap_images?.feature_importance || 'shap_feature_importance.png'),
          api.fetchModelShapImageUrl(data?.shap_images?.summary || 'shap_summary.png'),
        ]);
        setShapUrls((prev) => {
          if (prev.importance) window.URL.revokeObjectURL(prev.importance);
          if (prev.summary) window.URL.revokeObjectURL(prev.summary);
          return { importance: impUrl, summary: sumUrl };
        });
      } catch (imgErr) {
        console.warn('SHAP visualizations could not be loaded:', imgErr);
      }
    } catch (err) {
      console.error('Failed to fetch model performance:', err);
      setError('Failed to load model performance data from backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) fetchModelData();
    });
    return () => { active = false; };
  }, [fetchModelData]);

  useEffect(() => {
    return () => {
      if (shapUrls.importance) window.URL.revokeObjectURL(shapUrls.importance);
      if (shapUrls.summary) window.URL.revokeObjectURL(shapUrls.summary);
    };
  }, [shapUrls]);

  const kpis   = modelData?.kpis;
  const cm     = modelData?.confusion_matrix;
  const config = modelData?.config;
  const feats  = modelData?.top_features || [];
  const maxImp = feats.length > 0 ? feats[0].importance : 1;

  // Radar data for 5 KPIs
  const radarData = kpis ? [
    { metric: 'Accuracy',  value: Math.round(kpis.accuracy * 100), fullMark: 100 },
    { metric: 'Precision', value: Math.round(kpis.precision * 100), fullMark: 100 },
    { metric: 'Recall',    value: Math.round(kpis.recall * 100), fullMark: 100 },
    { metric: 'F1-Score',  value: Math.round(kpis.f1_score * 100), fullMark: 100 },
    { metric: 'ROC-AUC',  value: Math.round(kpis.roc_auc * 100), fullMark: 100 }
  ] : [];

  // Top 10 features for bar chart
  const featChartData = feats.slice(0, 10).map(f => ({
    name: f.display_name.replace('(Days)', '').replace('(Last 90 Days)', '(90d)').replace('(Last 30 Days)', '(30d)').trim(),
    value: parseFloat((f.importance * 100).toFixed(2)),
    category: f.category,
    pct: f.importance_pct
  }));

  const catColorMap = {
    'Tenure & Lifecycle':  '#1E3A8A',
    'Product Engagement':  '#10B981',
    'Firmographic':        '#8B5CF6',
    'Billing & Invoicing': '#F59E0B',
    'Account Scale':       '#64748B',
    'Monetary Value':      '#EF4444',
    'Contract & Plan':     '#0EA5E9'
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-96">
        <div className="text-center space-y-3">
          <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="text-sm text-slate-500 font-medium">Loading model analysis...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-8 text-center">
        <AlertTriangle className="text-red-500 mx-auto mb-3" size={28} />
        <p className="text-sm font-semibold text-red-700">{error}</p>
        <button onClick={fetchModelData} className="mt-4 text-xs text-red-600 underline cursor-pointer">
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-12">

      {/* ── 1. Header Banner ───────────────────────────────────────────────── */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-[11px] font-bold tracking-wider uppercase px-2.5 py-0.5 rounded-full bg-purple-50 text-purple-700 border border-purple-200">
                Machine Learning &amp; XAI
              </span>
              <span className="text-slate-400 text-xs">•</span>
              <span className="text-xs text-slate-500 font-medium">Active Model: gradient_boosting_initial.pkl</span>
            </div>
            <h1 className="text-2xl font-black text-slate-900 tracking-tight">
              Model Performance &amp; Explainable AI
            </h1>
            <p className="text-xs text-slate-500 mt-1 max-w-2xl leading-relaxed">
              Evaluation of the active Gradient Boosting Classifier on the held-out test cohort (n=384). 
              Feature attributions computed via SHAP TreeExplainer on a 300-account random sample.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <span className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-purple-50 text-purple-700 border border-purple-200 flex items-center gap-1.5">
              <Cpu size={13} /> GradientBoostingClassifier
            </span>
            <span className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-blue-50 text-blue-700 border border-blue-200 flex items-center gap-1.5">
              <Layers size={13} /> n={config?.n_estimators} · lr={config?.learning_rate} · depth={config?.max_depth}
            </span>
          </div>
        </div>
      </div>

      {/* ── 2. Performance KPI Cards ───────────────────────────────────────── */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
        <KPICard
          title="Accuracy"
          value={kpis?.accuracy_pct || '...'}
          subtext="Overall correct predictions"
          color={PALETTE.navy}
          badgeText="Test Cohort"
          icon={Target}
        />
        <KPICard
          title="Precision"
          value={kpis?.precision_pct || '...'}
          subtext="Churn flags that are correct"
          color={PALETTE.amber}
          badgeText="Churned Class"
          icon={CheckCircle2}
        />
        <KPICard
          title="Recall"
          value={kpis?.recall_pct || '...'}
          subtext="Actual churners captured"
          color={PALETTE.teal}
          badgeText="Priority Metric"
          icon={TrendingUp}
        />
        <KPICard
          title="F1-Score"
          value={kpis?.f1_score_pct || '...'}
          subtext="Harmonic mean (P/R balance)"
          color={PALETTE.blue}
          badgeText="Harmonic Mean"
          icon={BarChart3}
        />
        <KPICard
          title="ROC-AUC"
          value={kpis?.roc_auc_pct || '...'}
          subtext="Discriminative power"
          color={PALETTE.purple}
          badgeText="Ranking Quality"
          icon={Brain}
        />
      </div>

      {/* ── 3. Confusion Matrix + Radar Chart ─────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

        {/* Confusion Matrix */}
        <ChartCard
          title="Confusion Matrix"
          subtitle={`Held-out test set: ${cm?.total_test_samples ?? 384} accounts (${cm?.test_churn_rate_pct ?? '20.05%'} actual churn rate)`}
        >
          <div className="space-y-3">
            {/* Legend bar */}
            <div className="flex items-center justify-between text-[11px] text-slate-500 px-1 pb-1 border-b border-slate-100">
              <span className="font-semibold">← PREDICTED RETAINED &nbsp;|&nbsp; PREDICTED CHURNED →</span>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <CMCell
                label="True Negative"
                sublabel="Predicted: Retained / Actual: Retained"
                value={cm?.true_negative ?? 217}
                pct={`${cm ? ((cm.true_negative / cm.total_test_samples) * 100).toFixed(1) : '56.5'}%`}
                bg="bg-emerald-50"
                textColor="text-emerald-800"
                border="border-emerald-300"
              />
              <CMCell
                label="False Positive"
                sublabel="Predicted: Churned / Actual: Retained"
                value={cm?.false_positive ?? 90}
                pct={`${cm ? ((cm.false_positive / cm.total_test_samples) * 100).toFixed(1) : '23.4'}%`}
                bg="bg-amber-50"
                textColor="text-amber-800"
                border="border-amber-300"
              />
              <CMCell
                label="False Negative"
                sublabel="Predicted: Retained / Actual: Churned"
                value={cm?.false_negative ?? 29}
                pct={`${cm ? ((cm.false_negative / cm.total_test_samples) * 100).toFixed(1) : '7.6'}%`}
                bg="bg-rose-50"
                textColor="text-rose-800"
                border="border-rose-300"
              />
              <CMCell
                label="True Positive"
                sublabel="Predicted: Churned / Actual: Churned"
                value={cm?.true_positive ?? 48}
                pct={`${cm ? ((cm.true_positive / cm.total_test_samples) * 100).toFixed(1) : '12.5'}%`}
                bg="bg-blue-50"
                textColor="text-blue-800"
                border="border-blue-300"
              />
            </div>
            {/* Totals row */}
            <div className="grid grid-cols-2 gap-3 pt-1">
              <div className="text-center bg-slate-50 rounded-lg py-2 border border-slate-200">
                <p className="text-xs font-bold text-slate-700">Actual Retained</p>
                <p className="text-sm font-black text-slate-900">{cm ? cm.true_negative + cm.false_positive : 307} accounts</p>
              </div>
              <div className="text-center bg-slate-50 rounded-lg py-2 border border-slate-200">
                <p className="text-xs font-bold text-slate-700">Actual Churned</p>
                <p className="text-sm font-black text-slate-900">{cm ? cm.false_negative + cm.true_positive : 77} accounts</p>
              </div>
            </div>
          </div>
        </ChartCard>

        {/* Performance Radar */}
        <ChartCard
          title="Performance Profile Radar"
          subtitle="5-metric radar across test cohort (higher = better for all metrics)"
        >
          <div style={{ width: '100%', height: 280, minHeight: 280 }}>
            <ResponsiveContainer width="100%" height={280} initialDimension={{ width: 420, height: 280 }}>
              <RadarChart cx="50%" cy="50%" outerRadius="75%" data={radarData}>
                <PolarGrid stroke="#E2E8F0" />
                <PolarAngleAxis
                  dataKey="metric"
                  tick={{ fontSize: 11, fontWeight: 600, fill: '#1E293B' }}
                />
                <PolarRadiusAxis
                  angle={90}
                  domain={[0, 100]}
                  tick={{ fontSize: 9, fill: '#94A3B8' }}
                  tickCount={4}
                />
                <Radar
                  name="Score"
                  dataKey="value"
                  stroke={PALETTE.royal}
                  fill={PALETTE.royal}
                  fillOpacity={0.18}
                  strokeWidth={2}
                  isAnimationActive={false}
                />
                <Tooltip
                  formatter={(value) => [`${value}%`, 'Score']}
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: 'none',
                    borderRadius: '8px',
                    color: '#F8FAFC',
                    fontSize: '12px'
                  }}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-5 gap-1 mt-2 pt-2 border-t border-slate-100">
            {radarData.map(d => (
              <div key={d.metric} className="text-center">
                <p className="text-[10px] text-slate-500 font-medium">{d.metric}</p>
                <p className="text-xs font-black text-slate-900">{d.value}%</p>
              </div>
            ))}
          </div>
        </ChartCard>
      </div>

      {/* ── 4. SHAP Explainability ─────────────────────────────────────────── */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-5 border-b border-slate-200">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-purple-50 flex items-center justify-center">
                <Sparkles size={18} className="text-purple-600" />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-900">SHAP Explainability Analysis</h2>
                <p className="text-xs text-slate-500">TreeExplainer on 300-account random sample · Association, not causation</p>
              </div>
            </div>
            <div className="flex items-center gap-2 bg-slate-100 rounded-lg p-1">
              {[
                { id: 'importance', label: 'Feature Importance (Bar)', icon: BarChart3 },
                { id: 'summary', label: 'SHAP Value Distribution', icon: Eye }
              ].map(tab => (
                <button
                  key={tab.id}
                  onClick={() => setShapTab(tab.id)}
                  className={`flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-md transition-all cursor-pointer ${
                    shapTab === tab.id
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'text-slate-500 hover:text-slate-700'
                  }`}
                >
                  <tab.icon size={13} />
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="p-5">
          {shapTab === 'importance' ? (
            <div className="space-y-3">
              <div className="bg-blue-50 border border-blue-200 rounded-lg px-4 py-2.5 flex items-start gap-2 text-xs text-blue-800">
                <Info size={14} className="shrink-0 mt-0.5" />
                <span>
                  <strong>SHAP Feature Importance (Bar Chart):</strong> Shows mean absolute SHAP values
                  — the average magnitude of each feature's contribution to the model's output probability,
                  averaged across the sample. Longer bars indicate stronger overall influence.
                  This measures statistical association within the trained model, not causal mechanisms.
                </span>
              </div>
              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-50 flex items-center justify-center">
                {shapUrls.importance ? (
                  <img
                    src={shapUrls.importance}
                    alt="SHAP Feature Importance — Mean Absolute SHAP values for top 15 features"
                    className="max-w-full h-auto"
                    style={{ maxHeight: 480 }}
                  />
                ) : (
                  <div className="w-full h-48 flex flex-col items-center justify-center gap-2 text-slate-400">
                    <BarChart3 size={28} />
                    <span className="text-xs">SHAP feature importance image not available</span>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="bg-purple-50 border border-purple-200 rounded-lg px-4 py-2.5 flex items-start gap-2 text-xs text-purple-800">
                <Info size={14} className="shrink-0 mt-0.5" />
                <span>
                  <strong>SHAP Summary Plot (Bee-swarm):</strong> Each dot is one customer
                  observation. Horizontal position shows whether the feature pushed the prediction
                  towards churn (right, positive SHAP) or retention (left, negative SHAP).
                  Dot colour reflects the raw feature value: <strong>red = high, blue = low</strong>.
                </span>
              </div>
              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-50 flex items-center justify-center">
                {shapUrls.summary ? (
                  <img
                    src={shapUrls.summary}
                    alt="SHAP Summary Bee-swarm — per-observation SHAP values for top 15 features"
                    className="max-w-full h-auto"
                    style={{ maxHeight: 480 }}
                  />
                ) : (
                  <div className="w-full h-48 flex flex-col items-center justify-center gap-2 text-slate-400">
                    <Eye size={28} />
                    <span className="text-xs">SHAP summary image not available</span>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ── 5. Feature Importance Table + Bar Chart ────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

        {/* Feature Bar Chart */}
        <ChartCard
          title="Top 10 Predictive Features"
          subtitle="GradientBoosting tree Gini/gain importance (% of total)"
        >
          <div style={{ width: '100%', height: 300, minHeight: 300 }}>
            <ResponsiveContainer width="100%" height={300} initialDimension={{ width: 420, height: 300 }}>
              <BarChart
                data={featChartData}
                layout="vertical"
                margin={{ top: 5, right: 55, left: 10, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E2E8F0" />
                <XAxis
                  type="number"
                  tick={{ fontSize: 10, fill: '#64748B' }}
                  tickFormatter={v => `${v}%`}
                />
                <YAxis
                  dataKey="name"
                  type="category"
                  width={130}
                  tick={{ fontSize: 10, fill: '#1E293B' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  formatter={(val, _, props) => [
                    `${val}%  (${props.payload.category})`,
                    'Tree Importance'
                  ]}
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: 'none',
                    borderRadius: '8px',
                    color: '#F8FAFC',
                    fontSize: '11px'
                  }}
                />
                <Bar dataKey="value" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                  {featChartData.map((entry, idx) => (
                    <Cell
                      key={`bar-${idx}`}
                      fill={catColorMap[entry.category] || '#64748B'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        {/* Feature Ranked List */}
        <ChartCard
          title="Feature Attribution Details (All 15)"
          subtitle="Ranked by tree Gini/gain importance with business context"
        >
          <div className="space-y-0.5 max-h-80 overflow-y-auto pr-1">
            {feats.map(item => (
              <FeatureRow key={item.rank} item={item} maxImportance={maxImp} />
            ))}
          </div>
        </ChartCard>
      </div>

      {/* ── 6. Feature Insights Accordion ─────────────────────────────────── */}
      <div className="space-y-3">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Brain size={18} className="text-purple-600" />
          Top Predictive Feature Interpretations
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {feats.slice(0, 6).map(item => (
            <div key={item.rank} className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs hover:shadow-sm transition-shadow">
              <div className="flex items-start justify-between gap-2 mb-2">
                <div>
                  <span className="text-xs font-mono text-slate-400 mr-1">#{item.rank}</span>
                  <span className="text-sm font-bold text-slate-900">{item.display_name}</span>
                </div>
                <span className="text-xs font-black text-slate-700 bg-slate-100 px-2 py-0.5 rounded-full shrink-0">
                  {item.importance_pct}
                </span>
              </div>
              <div className="flex items-center gap-1.5 mb-2">
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${
                  item.direction_of_impact.startsWith('Negative')
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-rose-50 text-rose-700 border-rose-200'
                }`}>
                  {item.direction_of_impact.startsWith('Negative') ? '↓ Lowers Churn Risk' : '↑ Elevates Churn Risk'}
                </span>
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">{item.business_meaning}</p>
            </div>
          ))}
        </div>
      </div>

      {/* ── 7. Business Interpretation ────────────────────────────────────── */}
      <div className="space-y-3">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <BarChart3 size={18} className="text-blue-600" />
          Business Interpretation &amp; Operational Context
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
            <div className="flex items-center gap-2 mb-2">
              <AlertTriangle size={16} className="text-amber-700" />
              <h3 className="text-xs font-bold text-amber-900">False Positives (90)</h3>
            </div>
            <p className="text-xs text-amber-800 leading-relaxed">
              90 retained accounts were flagged as at-risk. The business cost is low: CSM outreach,
              feature walkthroughs, and renewal check-ins — often improving satisfaction regardless.
              False positives are strategically preferable to missed churners.
            </p>
          </div>
          <div className="bg-rose-50 border border-rose-200 rounded-xl p-4">
            <div className="flex items-center gap-2 mb-2">
              <AlertTriangle size={16} className="text-rose-700" />
              <h3 className="text-xs font-bold text-rose-900">False Negatives (29)</h3>
            </div>
            <p className="text-xs text-rose-800 leading-relaxed">
              29 churned accounts were not flagged above the 50% threshold. Each represents lost revenue
              with no retention intervention opportunity. This underscores the need for the
              composite Priority 1–3 matrix, which captures risk beyond the binary threshold.
            </p>
          </div>
          <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
            <div className="flex items-center gap-2 mb-2">
              <TrendingUp size={16} className="text-blue-700" />
              <h3 className="text-xs font-bold text-blue-900">Recall-Optimised Design</h3>
            </div>
            <p className="text-xs text-blue-800 leading-relaxed">
              The model was trained with class-balanced sample weights, deliberately optimising for 
              recall (62.34%) over precision (34.78%). In SaaS retention, missing a churner is
              costlier than triggering an unnecessary outreach.
            </p>
          </div>
        </div>
      </div>

      {/* ── 8. Model Config Accordion ─────────────────────────────────────── */}
      <div className="space-y-3">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Settings size={18} className="text-slate-600" />
          Model Configuration &amp; Pipeline Details
        </h2>
        <div className="space-y-2">
          <DetailCard icon={Cpu} title="Model Architecture & Hyperparameters" defaultOpen={true} accentColor={PALETTE.royal}>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
              {[
                { label: 'Algorithm', value: 'GradientBoostingClassifier' },
                { label: 'Estimators (Trees)', value: config ? String(config.n_estimators) : '100' },
                { label: 'Learning Rate', value: config ? String(config.learning_rate) : '0.05' },
                { label: 'Max Tree Depth', value: config ? String(config.max_depth) : '2' },
                { label: 'Random State', value: config ? String(config.random_state) : '42' },
                { label: 'Class Weighting', value: 'Balanced (sample_weight)' },
                { label: 'Train Split', value: config?.train_split_pct ?? '80.0%' },
                { label: 'Test Split', value: config?.test_split_pct ?? '20.0%' }
              ].map(item => (
                <div key={item.label} className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
                  <p className="text-[10px] text-slate-500 font-semibold uppercase tracking-wide">{item.label}</p>
                  <p className="text-xs font-bold text-slate-900 mt-0.5">{item.value}</p>
                </div>
              ))}
            </div>
          </DetailCard>

          <DetailCard icon={Layers} title="Feature Preprocessing Pipeline" accentColor={PALETTE.purple}>
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="bg-slate-50 rounded-lg p-3 border border-slate-200">
                  <p className="text-[10px] font-bold text-slate-500 uppercase mb-1.5">
                    Categorical Features → One-Hot Encoded
                  </p>
                  <div className="flex flex-wrap gap-1">
                    {(config?.categorical_features ?? ['industry', 'plan_tier', 'country', 'employee_band', 'acquisition_channel']).map(f => (
                      <span key={f} className="px-1.5 py-0.5 bg-purple-100 text-purple-700 rounded text-[10px] font-mono">
                        {f}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="bg-slate-50 rounded-lg p-3 border border-slate-200">
                  <p className="text-[10px] font-bold text-slate-500 uppercase mb-1.5">
                    Numeric Features → Passthrough (no scaling required by GB)
                  </p>
                  <p className="text-[11px] text-slate-700">
                    {config?.total_features_raw ?? 25} raw features → {config?.total_features_processed ?? 63} transformed features after one-hot expansion.
                  </p>
                  <p className="text-[10px] text-slate-500 mt-1">
                    Stratified 80/20 train-test split with churn class stratification.
                  </p>
                </div>
              </div>
            </div>
          </DetailCard>

          <DetailCard icon={ShieldCheck} title="Tradeoff Analysis: Precision vs. Recall" accentColor={PALETTE.teal}>
            <div className="space-y-2 text-xs text-slate-700 leading-relaxed">
              <p><strong className="text-slate-900">Recall Priority Rationale:</strong> {modelData?.tradeoff_analysis?.recall_priority}</p>
              <p><strong className="text-slate-900">Operational Strategy:</strong> {modelData?.tradeoff_analysis?.optimal_operational_strategy}</p>
            </div>
          </DetailCard>
        </div>
      </div>

      {/* ── 9. Methodological Disclaimers ─────────────────────────────────── */}
      <div className="bg-slate-50 rounded-xl border border-slate-200 p-5 text-xs text-slate-600 space-y-3">
        <div className="flex items-center gap-2 text-slate-800 font-bold">
          <FileText size={16} className="text-slate-600" />
          <span>Model Evaluation Methodology &amp; Transparency Disclaimers</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-1">
          <div className="space-y-1">
            <p className="font-semibold text-slate-700">1. Association vs. Causation</p>
            <p className="text-slate-500 text-[11px] leading-relaxed">
              {modelData?.interpretations?.methodology_disclaimer}
            </p>
          </div>
          <div className="space-y-1">
            <p className="font-semibold text-slate-700">2. Probability vs. Outcome</p>
            <p className="text-slate-500 text-[11px] leading-relaxed">
              {modelData?.interpretations?.probability_vs_outcome}
            </p>
          </div>
          <div className="space-y-1">
            <p className="font-semibold text-slate-700">3. Operational Value</p>
            <p className="text-slate-500 text-[11px] leading-relaxed">
              {modelData?.interpretations?.operational_value}
            </p>
          </div>
        </div>
      </div>

    </div>
  );
}
