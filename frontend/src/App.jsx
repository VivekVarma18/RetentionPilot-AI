import React, { useState, useEffect, useCallback } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import LoginPage from './pages/LoginPage';
import Header from './components/layout/Header';
import Sidebar from './components/layout/Sidebar';
import Breadcrumb from './components/layout/Breadcrumb';

// Existing live pages
import ExecutiveOverview from './pages/ExecutiveOverview';
import ChurnAnalysis from './pages/ChurnAnalysis';
import CustomerRisk from './pages/CustomerRisk';
import ModelPerformance from './pages/ModelPerformance';

// New placeholder pages
import CustomerManagement from './pages/CustomerManagement';
import DataImport from './pages/DataImport';
import ChurnPrediction from './pages/ChurnPrediction';
import RetentionActionCenter from './pages/RetentionActionCenter';
import CustomerValue from './pages/CustomerValue';
import Reports from './pages/Reports';
import UserManagement from './pages/UserManagement';
import SettingsUsers from './pages/SettingsUsers';

import api from './services/api';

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

const LIVE_TABS = new Set(['overview', 'customers', 'import', 'predict', 'churn', 'retention', 'actions', 'value', 'model', 'reports', 'users', 'settings']);

function Dashboard() {
  const { logout } = useAuth();

  const getInitialTab = () => {
    if (typeof window !== 'undefined') {
      const tab = new URLSearchParams(window.location.search).get('tab');
      if (tab && BREADCRUMBS[tab]) return tab;
    }
    return 'overview';
  };

  const [activeTab, setActiveTab]       = useState(getInitialTab);
  const [backendHealth, setBackendHealth] = useState(null);
  const [filterOptions, setFilterOptions] = useState(null);
  const [summaryData, setSummaryData]   = useState(null);
  const [loading, setLoading]           = useState(true);
  const [error, setError]               = useState(null);

  const [filters, setFilters] = useState({
    industry: 'All', plan_tier: 'All', risk_category: 'All', value_tier: 'All',
  });
  const [pendingTaskDraft, setPendingTaskDraft] = useState(null);

  const handleSelectTab = (tab) => {
    setActiveTab(tab);
    if (typeof window !== 'undefined') {
      const url = new URL(window.location);
      url.searchParams.set('tab', tab);
      window.history.pushState({}, '', url);
    }
  };

  const handleStartRetentionTask = (draft) => {
    setPendingTaskDraft(draft);
    handleSelectTab('actions');
  };

  const initApp = useCallback(async () => {
    try {
      const [health, options] = await Promise.all([api.checkHealth(), api.getFilterOptions()]);
      setBackendHealth(health);
      setFilterOptions(options);
    } catch (err) {
      setError('Could not connect to FastAPI backend on http://127.0.0.1:8000. Ensure run.py is active.');
    }
  }, []);

  useEffect(() => { initApp(); }, [initApp]);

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

  useEffect(() => { fetchSummary(); }, [fetchSummary]);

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
            {renderPage()}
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
