import React, { Suspense, lazy, useState, useEffect, useCallback } from 'react';
import { Loader2 } from 'lucide-react';
import { AuthProvider } from './context/AuthContext';
import { useAuth } from './context/useAuth';
import LoginPage from './pages/LoginPage';
import Header from './components/layout/Header';
import Sidebar from './components/layout/Sidebar';
import Breadcrumb from './components/layout/Breadcrumb';
import api from './services/api';

// Lazy-loaded route/tab modules for optimal bundle code splitting (AUD-10)
const ExecutiveOverview     = lazy(() => import('./pages/ExecutiveOverview'));
const ChurnAnalysis         = lazy(() => import('./pages/ChurnAnalysis'));
const CustomerRisk          = lazy(() => import('./pages/CustomerRisk'));
const ModelPerformance      = lazy(() => import('./pages/ModelPerformance'));
const CustomerManagement    = lazy(() => import('./pages/CustomerManagement'));
const DataImport            = lazy(() => import('./pages/DataImport'));
const ChurnPrediction       = lazy(() => import('./pages/ChurnPrediction'));
const RetentionActionCenter = lazy(() => import('./pages/RetentionActionCenter'));
const CustomerValue         = lazy(() => import('./pages/CustomerValue'));
const Reports               = lazy(() => import('./pages/Reports'));
const UserManagement        = lazy(() => import('./pages/UserManagement'));
const SettingsUsers         = lazy(() => import('./pages/SettingsUsers'));

// Map tab ID → breadcrumb trail
const BREADCRUMBS = {
  overview:   ['RetentionPilot AI', 'Workspace', 'Executive Overview'],
  customers:  ['RetentionPilot AI', 'Workspace', 'Customer Management'],
  import:     ['RetentionPilot AI', 'Workspace', 'Data Import'],
  predict:    ['RetentionPilot AI', 'Workspace', 'Churn Prediction'],
  churn:      ['RetentionPilot AI', 'Workspace', 'Churn Analysis'],
  retention:  ['RetentionPilot AI', 'Workspace', 'Customer Risk & Retention'],
  actions:    ['RetentionPilot AI', 'Workspace', 'Retention Action Center'],
  value:      ['RetentionPilot AI', 'Workspace', 'Customer Value & CLV'],
  model:      ['RetentionPilot AI', 'Workspace', 'Model Performance & XAI'],
  reports:    ['RetentionPilot AI', 'Workspace', 'Reports & Analytics'],
  users:      ['RetentionPilot AI', 'Administration', 'User Management'],
  settings:   ['RetentionPilot AI', 'Administration', 'Settings'],
};

const DEFAULT_TAB = 'overview';

function parseTabFromUrl() {
  if (typeof window === 'undefined') return DEFAULT_TAB;
  const tab = new URLSearchParams(window.location.search).get('tab');
  return tab && BREADCRUMBS[tab] ? tab : DEFAULT_TAB;
}

function PageLoader() {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-12 flex flex-col items-center justify-center gap-3 text-slate-500 shadow-xs">
      <Loader2 size={24} className="animate-spin text-blue-600" />
      <span className="text-xs font-medium">Loading analytics view…</span>
    </div>
  );
}

function Dashboard() {
  const [activeTab, setActiveTab]       = useState(parseTabFromUrl);
  const [backendHealth, setBackendHealth] = useState(null);
  const [filterOptions, setFilterOptions] = useState(null);
  const [summaryData, setSummaryData]   = useState(null);
  const [loading, setLoading]           = useState(true);
  const [error, setError]               = useState(null);

  const [filters, setFilters] = useState({
    industry: 'All', plan_tier: 'All', risk_category: 'All', value_tier: 'All',
  });
  const [pendingTaskDraft, setPendingTaskDraft] = useState(null);

  // Sync browser Back / Forward (?tab=) cleanly without creating duplicate history entries (AUD-14)
  useEffect(() => {
    if (typeof window === 'undefined') return undefined;

    const currentUrl = new URL(window.location.href);
    const currentParam = currentUrl.searchParams.get('tab');
    const validTab = currentParam && BREADCRUMBS[currentParam] ? currentParam : DEFAULT_TAB;
    if (currentParam !== validTab) {
      currentUrl.searchParams.set('tab', validTab);
      window.history.replaceState({ tab: validTab }, '', currentUrl.toString());
    }

    const handlePopState = () => {
      setActiveTab(parseTabFromUrl());
    };
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const handleSelectTab = useCallback((tab) => {
    const nextTab = BREADCRUMBS[tab] ? tab : DEFAULT_TAB;
    setActiveTab((prev) => {
      if (typeof window !== 'undefined') {
        const url = new URL(window.location.href);
        const urlTab = url.searchParams.get('tab');
        if (prev !== nextTab || urlTab !== nextTab) {
          url.searchParams.set('tab', nextTab);
          window.history.pushState({ tab: nextTab }, '', url.toString());
        }
      }
      return nextTab;
    });
  }, []);

  const handleStartRetentionTask = useCallback((draft) => {
    setPendingTaskDraft(draft);
    handleSelectTab('actions');
  }, [handleSelectTab]);

  const initApp = useCallback(async () => {
    try {
      const [health, options] = await Promise.all([api.checkHealth(), api.getFilterOptions()]);
      setBackendHealth(health);
      setFilterOptions(options);
    } catch {
      setError('Could not connect to RetentionPilot AI backend API. Verify the API server is running.');
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) initApp();
    });
    return () => { active = false; };
  }, [initApp]);

  const fetchSummary = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getExecutiveSummary(filters);
      setSummaryData(data);
      setError(null);
    } catch (err) {
      setError(`Failed to retrieve summary data: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) fetchSummary();
    });
    return () => { active = false; };
  }, [fetchSummary]);

  const handleFilterChange = (key, value) => setFilters(prev => ({ ...prev, [key]: value }));
  const handleResetFilters = () => setFilters({ industry: 'All', plan_tier: 'All', risk_category: 'All', value_tier: 'All' });

  const cohortCount = summaryData?.kpis?.total_customers ?? 1918;

  const renderPage = () => {
    switch (activeTab) {
      case 'overview':
        return (
          <ExecutiveOverview
            filters={filters} filterOptions={filterOptions}
            onFilterChange={handleFilterChange} onResetFilters={handleResetFilters}
            summaryData={summaryData} loading={loading} error={error} onRetry={fetchSummary}
          />
        );
      case 'churn':     return <ChurnAnalysis filterOptions={filterOptions} />;
      case 'retention': return <CustomerRisk filterOptions={filterOptions} />;
      case 'model':     return <ModelPerformance />;
      case 'customers': return <CustomerManagement filterOptions={filterOptions} onCreateTask={handleStartRetentionTask} />;
      case 'import':    return <DataImport />;
      case 'predict':   return <ChurnPrediction onCreateTask={handleStartRetentionTask} />;
      case 'actions':
        return (
          <RetentionActionCenter
            initialTaskDraft={pendingTaskDraft}
            onConsumeDraft={() => setPendingTaskDraft(null)}
          />
        );
      case 'value':     return <CustomerValue onCreateTask={handleStartRetentionTask} />;
      case 'reports':   return <Reports />;
      case 'users':     return <UserManagement />;
      case 'settings':  return <SettingsUsers />;
      default:          return null;
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] flex flex-col font-sans">
      <Header backendConnected={Boolean(backendHealth?.status === 'healthy')} cohortCount={cohortCount} />
      <div className="flex-1 flex overflow-hidden">
        <Sidebar activeTab={activeTab} onSelectTab={handleSelectTab} />
        <main className="flex-1 p-5 md:p-7 overflow-y-auto">
          <div className="max-w-7xl mx-auto">
            <Breadcrumb items={BREADCRUMBS[activeTab] || []} />
            <Suspense fallback={<PageLoader />}>
              {renderPage()}
            </Suspense>
          </div>
        </main>
      </div>
    </div>
  );
}

function AppShell() {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) return <LoginPage />;
  return <Dashboard />;
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
