import React, { useState, useEffect, useCallback } from 'react';
import Header from './components/layout/Header';
import Sidebar from './components/layout/Sidebar';
import ExecutiveOverview from './pages/ExecutiveOverview';
import ChurnAnalysis from './pages/ChurnAnalysis';
import CustomerRisk from './pages/CustomerRisk';
import ModelPerformance from './pages/ModelPerformance';
import api from './services/api';


export default function App() {
  const getInitialTab = () => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const tab = params.get('tab');
      if (['overview', 'churn', 'retention', 'model'].includes(tab)) {
        return tab;
      }
    }
    return 'overview';
  };

  const [activeTab, setActiveTab] = useState(getInitialTab);
  const [backendHealth, setBackendHealth] = useState(null);
  const [filterOptions, setFilterOptions] = useState(null);
  const [summaryData, setSummaryData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const handleSelectTab = (tab) => {
    setActiveTab(tab);
    if (typeof window !== 'undefined') {
      const url = new URL(window.location);
      url.searchParams.set('tab', tab);
      window.history.pushState({}, '', url);
    }
  };

  // Global Slicers State for Executive Overview
  const [filters, setFilters] = useState({
    industry: 'All',
    plan_tier: 'All',
    risk_category: 'All',
    value_tier: 'All'
  });

  // Load initial health & filter options
  const initApp = useCallback(async () => {
    try {
      const [health, options] = await Promise.all([
        api.checkHealth(),
        api.getFilterOptions()
      ]);
      setBackendHealth(health);
      setFilterOptions(options);
    } catch (err) {
      console.error('Initialization error:', err);
      setError('Could not connect to FastAPI backend on http://127.0.0.1:8000. Ensure run.py is active.');
    }
  }, []);

  useEffect(() => {
    initApp();
  }, [initApp]);

  // Fetch summary data whenever filters change
  const fetchSummary = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getExecutiveSummary(filters);
      setSummaryData(data);
      setError(null);
    } catch (err) {
      console.error('Fetch summary error:', err);
      setError(`Failed to retrieve summary data: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  const handleFilterChange = (key, value) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  };

  const handleResetFilters = () => {
    setFilters({
      industry: 'All',
      plan_tier: 'All',
      risk_category: 'All',
      value_tier: 'All'
    });
  };

  const cohortCount = summaryData?.kpis?.total_customers ?? 1918;

  return (
    <div className="min-h-screen bg-[#F8FAFC] flex flex-col font-sans">
      {/* 1. Enterprise Application Header */}
      <Header 
        backendConnected={Boolean(backendHealth?.status === 'healthy')} 
        cohortCount={cohortCount}
      />

      {/* Main Body Layout */}
      <div className="flex-1 flex overflow-hidden">
        {/* 2. Navigation Sidebar */}
        <Sidebar activeTab={activeTab} onSelectTab={handleSelectTab} />

        {/* 3. Main Dashboard Content */}
        <main className="flex-1 p-6 md:p-8 overflow-y-auto max-w-7xl mx-auto w-full">
          {activeTab === 'overview' && (
            <ExecutiveOverview
              filters={filters}
              filterOptions={filterOptions}
              onFilterChange={handleFilterChange}
              onResetFilters={handleResetFilters}
              summaryData={summaryData}
              loading={loading}
              error={error}
              onRetry={fetchSummary}
            />
          )}

          {activeTab === 'churn' && (
            <ChurnAnalysis 
              filterOptions={filterOptions} 
            />
          )}

          {activeTab === 'retention' && (
            <CustomerRisk 
              filterOptions={filterOptions} 
            />
          )}

          {activeTab === 'model' && (
            <ModelPerformance />
          )}
        </main>
      </div>
    </div>
  );
}
