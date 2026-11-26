/**
 * Sidebar navigation for RetentionPilot AI.
 * Two sections: WORKSPACE (10 items) + ADMINISTRATION (2 items).
 */
import React, { useState } from 'react';
import {
  LayoutDashboard, Users, Upload, Zap, TrendingDown,
  ShieldAlert, Target, DollarSign, BrainCircuit, FileBarChart2,
  Settings, UserCog, ChevronRight, Database, Layers, Menu, X
} from 'lucide-react';
import { useAuth } from '../../context/useAuth';

const NAV_SECTIONS = [
  {
    label: 'Workspace',
    items: [
      { id: 'overview',   label: 'Executive Overview',        icon: LayoutDashboard, badge: 'Live' },
      { id: 'customers',  label: 'Customer Management',       icon: Users,           badge: 'Live' },
      { id: 'import',     label: 'Data Import',               icon: Upload,          badge: 'Live' },
      { id: 'predict',    label: 'Churn Prediction',          icon: Zap,             badge: 'Live' },
      { id: 'churn',      label: 'Churn Analysis',            icon: TrendingDown,    badge: 'Live' },
      { id: 'retention',  label: 'Customer Risk & Retention', icon: ShieldAlert,     badge: 'Live' },
      { id: 'actions',    label: 'Retention Action Center',   icon: Target,          badge: 'Live' },
      { id: 'value',      label: 'Customer Value & CLV',      icon: DollarSign,      badge: 'Live' },
      { id: 'model',      label: 'Model Performance & XAI',   icon: BrainCircuit,    badge: 'Live' },
      { id: 'reports',    label: 'Reports & Analytics',       icon: FileBarChart2,   badge: 'Live' },
    ],
  },
  {
    label: 'Administration',
    items: [
      { id: 'users',      label: 'User Management',           icon: UserCog,         badge: 'Live', adminOnly: true },
      { id: 'settings',   label: 'Settings',                  icon: Settings,        badge: 'Live' },
    ],
  },
];

const LIVE_BADGES  = new Set(['Live']);
const badgeColors  = {
  Live: 'bg-emerald-100 text-emerald-700',
  Soon: 'bg-slate-100 text-slate-500',
};

function SidebarNavContent({ activeTab, onSelectTab, isAdmin, onCloseMobile }) {
  return (
    <div className="flex flex-col h-full">
      {/* Brand (mobile only shows in drawer) */}
      <div className="lg:hidden px-4 py-4 border-b border-slate-200 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center">
            <TrendingDown size={16} className="text-white" />
          </div>
          <span className="font-bold text-slate-900 text-sm">RetentionPilot AI</span>
        </div>
        <button onClick={onCloseMobile} className="text-slate-400 hover:text-slate-600">
          <X size={20} />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        {NAV_SECTIONS.map(section => (
          <div key={section.label}>
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 px-3 mb-2">
              {section.label}
            </p>
            <nav className="space-y-0.5">
              {section.items
                .filter((item) => !item.adminOnly || isAdmin)
                .map(item => {
                const Icon    = item.icon;
                const isActive = activeTab === item.id;
                const isLive  = LIVE_BADGES.has(item.badge);
                return (
                  <button
                    key={item.id}
                    onClick={() => { onSelectTab(item.id); onCloseMobile(); }}
                    className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-left text-xs font-medium transition-all ${
                      isActive
                        ? 'bg-blue-50 text-blue-800 font-semibold border-l-4 border-blue-600 shadow-xs'
                        : isLive
                          ? 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                          : 'text-slate-400 hover:bg-slate-50/60 hover:text-slate-600 cursor-not-allowed'
                    }`}
                    disabled={!isLive && !isActive}
                    title={!isLive ? 'Coming in a future phase' : item.label}
                  >
                    <div className="flex items-center gap-2.5">
                      <Icon size={16} className={isActive ? 'text-blue-600' : isLive ? 'text-slate-400' : 'text-slate-300'} />
                      <span>{item.label}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded-full ${badgeColors[item.badge] || badgeColors.Soon}`}>
                        {item.badge}
                      </span>
                      {isLive && (
                        <ChevronRight size={12} className={`transition-transform ${isActive ? 'text-blue-600 translate-x-0.5' : 'text-slate-300'}`} />
                      )}
                    </div>
                  </button>
                );
              })}
            </nav>
          </div>
        ))}
      </div>

      {/* Model Spec Box */}
      <div className="px-4 pb-2">
        <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/80 text-[11px] text-slate-600">
          <div className="flex items-center gap-1.5 font-bold text-slate-800 mb-1">
            <Layers size={12} className="text-blue-600" />
            <span>Active Model</span>
          </div>
          <p className="text-slate-500 text-[10px] leading-relaxed">
            Gradient Boosting Classifier (<span className="font-mono">depth=2, lr=0.05</span>) · 63 features
          </p>
          <div className="mt-2 pt-2 border-t border-slate-200/60 flex items-center justify-between text-[10px] text-slate-500">
            <span>Recall: <strong className="text-slate-800">62.34%</strong></span>
            <span>ROC-AUC: <strong className="text-slate-800">0.6988</strong></span>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="p-4 border-t border-slate-200 text-[11px] text-slate-400 bg-slate-50/50">
        <div className="flex items-center gap-1.5">
          <Database size={12} className="text-slate-400" />
          <span>DuckDB & Scikit-Learn Engine</span>
        </div>
        <p className="mt-0.5 text-[10px]">Read-Only Analytics Mode</p>
      </div>
    </div>
  );
}

export default function Sidebar({ activeTab, onSelectTab }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { isAdmin } = useAuth();
  const closeMobile = () => setMobileOpen(false);

  return (
    <>
      {/* Mobile hamburger button */}
      <button
        className="lg:hidden fixed top-4 left-4 z-50 w-9 h-9 flex items-center justify-center rounded-lg bg-[#0F172A] text-white shadow-lg"
        onClick={() => setMobileOpen(true)}
        aria-label="Open navigation"
      >
        <Menu size={18} />
      </button>

      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="lg:hidden fixed inset-0 z-40 bg-black/50 backdrop-blur-sm"
          onClick={closeMobile}
        />
      )}

      {/* Mobile drawer */}
      <aside className={`lg:hidden fixed top-0 left-0 z-50 h-full w-72 bg-white shadow-2xl transition-transform duration-300 ${
        mobileOpen ? 'translate-x-0' : '-translate-x-full'
      }`}>
        <SidebarNavContent
          activeTab={activeTab}
          onSelectTab={onSelectTab}
          isAdmin={isAdmin}
          onCloseMobile={closeMobile}
        />
      </aside>

      {/* Desktop sidebar */}
      <aside className="hidden lg:flex flex-col w-64 bg-white border-r border-slate-200 shrink-0 h-full min-h-[calc(100vh-65px)]">
        <SidebarNavContent
          activeTab={activeTab}
          onSelectTab={onSelectTab}
          isAdmin={isAdmin}
          onCloseMobile={closeMobile}
        />
      </aside>
    </>
  );
}
