import React from 'react';
import { 
  LayoutDashboard, 
  TrendingDown, 
  ShieldAlert, 
  BrainCircuit, 
  ChevronRight,
  Database,
  Layers
} from 'lucide-react';

export const NAV_ITEMS = [
  {
    id: 'overview',
    label: 'Executive Overview',
    subtitle: 'High-level business & priority overview',
    icon: LayoutDashboard,
    badge: 'Page 1'
  },
  {
    id: 'churn',
    label: 'Churn Analysis',
    subtitle: 'Observed churn & cohort drivers',
    icon: TrendingDown,
    badge: 'Page 2'
  },
  {
    id: 'retention',
    label: 'Customer Risk & Retention',
    subtitle: 'Prioritization & account directory',
    icon: ShieldAlert,
    badge: 'Page 3'
  },
  {
    id: 'model',
    label: 'Model Performance & XAI',
    subtitle: 'GBM metrics & SHAP interpretability',
    icon: BrainCircuit,
    badge: 'Page 4'
  }
];

export default function Sidebar({ activeTab, onSelectTab }) {
  return (
    <aside className="w-64 bg-white border-r border-slate-200 shrink-0 flex flex-col justify-between h-full min-h-[calc(100vh-73px)]">
      <div className="p-4">
        {/* Navigation Section */}
        <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 px-3 mb-2">
          Dashboard Navigation
        </p>
        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectTab(item.id)}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-left text-xs font-medium transition-all ${
                  isActive
                    ? 'bg-blue-50 text-blue-800 font-semibold border-l-4 border-blue-600 shadow-xs'
                    : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <Icon 
                    size={18} 
                    className={isActive ? 'text-blue-600' : 'text-slate-400'} 
                  />
                  <div>
                    <span className="block">{item.label}</span>
                  </div>
                </div>
                <ChevronRight 
                  size={14} 
                  className={`transition-transform ${isActive ? 'text-blue-600 translate-x-0.5' : 'text-slate-300'}`} 
                />
              </button>
            );
          })}
        </nav>

        {/* Model Spec Box */}
        <div className="mt-8 p-3 rounded-lg bg-slate-50 border border-slate-200/80 text-[11px] text-slate-600">
          <div className="flex items-center gap-1.5 font-bold text-slate-800 mb-1">
            <Layers size={13} className="text-blue-600" />
            <span>Active Model Specification</span>
          </div>
          <p className="text-slate-500 text-[10px] leading-relaxed">
            Gradient Boosting Classifier (<span className="font-mono">depth=2, lr=0.05</span>) trained on 63 behavioral and firmographic features.
          </p>
          <div className="mt-2 pt-2 border-t border-slate-200/60 flex items-center justify-between text-[10px] text-slate-500">
            <span>Recall: <strong className="text-slate-800">62.34%</strong></span>
            <span>ROC-AUC: <strong className="text-slate-800">0.6988</strong></span>
          </div>
        </div>
      </div>

      {/* Footer Info */}
      <div className="p-4 border-t border-slate-200 text-[11px] text-slate-400 bg-slate-50/50">
        <div className="flex items-center gap-1.5">
          <Database size={12} className="text-slate-400" />
          <span>DuckDB & Scikit-Learn Engine</span>
        </div>
        <p className="mt-0.5 text-[10px]">Read-Only Enterprise Mode</p>
      </div>
    </aside>
  );
}
