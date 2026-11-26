import React, { useState, useEffect, useCallback } from 'react';
import {
  Target,
  PlusCircle,
  Clock,
  AlertTriangle,
  CheckCircle2,
  PhoneCall,
  Loader2,
  Search,
  Filter,
  RotateCcw,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ChevronLeft,
  ChevronRight,
  Eye,
  AlertCircle,
  ListTodo,
} from 'lucide-react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import KPICard from '../components/common/KPICard';
import ChartCard from '../components/common/ChartCard';
import CreateTaskModal from '../components/actions/CreateTaskModal';
import TaskDetailDrawer, {
  TaskPriorityBadge,
  TaskStatusBadge,
} from '../components/actions/TaskDetailDrawer';
import api from '../services/api';

const PALETTE = {
  navy: '#0F172A',
  royal: '#1E3A8A',
  blue: '#3B82F6',
  teal: '#10B981',
  amber: '#F59E0B',
  red: '#EF4444',
};

function SortHeader({ label, field, sortBy, sortOrder, onSort }) {
  const active = sortBy === field;
  return (
    <th
      onClick={() => onSort(field)}
      className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 cursor-pointer select-none hover:text-white whitespace-nowrap"
    >
      <span className="inline-flex items-center gap-1">
        <span>{label}</span>
        {active ? (
          sortOrder === 'asc' ? <ArrowUp size={11} className="text-blue-400" /> : <ArrowDown size={11} className="text-blue-400" />
        ) : (
          <ArrowUpDown size={11} className="text-slate-500" />
        )}
      </span>
    </th>
  );
}

export default function RetentionActionCenter({ initialTaskDraft, onConsumeDraft }) {
  // Assignees & dashboard metrics
  const [assignees, setAssignees] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [metricsLoading, setMetricsLoading] = useState(true);

  // Table filter/sort/pagination state
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [filters, setFilters] = useState({
    status: 'All',
    priority: 'All',
    assigned_to: 'All',
    source_type: 'All',
    due_filter: 'All',
  });
  const [sortBy, setSortBy] = useState('due_date');
  const [sortOrder, setSortOrder] = useState('asc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);

  const [tasksData, setTasksData] = useState(null);
  const [tasksLoading, setTasksLoading] = useState(true);
  const [error, setError] = useState(null);

  // Create modal state
  const [createOpen, setCreateOpen] = useState(false);
  const [modalDraft, setModalDraft] = useState(null);

  // Task detail drawer state
  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const [taskDetail, setTaskDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState(null);

  // Open Create Task modal cleanly if navigated from Customer Management / Churn Prediction
  useEffect(() => {
    if (!initialTaskDraft) return undefined;
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      setModalDraft(initialTaskDraft);
      setCreateOpen(true);
      onConsumeDraft?.();
    });
    return () => { active = false; };
  }, [initialTaskDraft, onConsumeDraft]);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadAssigneesAndMetrics = useCallback(async () => {
    setMetricsLoading(true);
    try {
      const [assRes, metRes] = await Promise.all([
        api.getActionAssignees(),
        api.getActionMetrics(),
      ]);
      setAssignees(assRes || []);
      setMetrics(metRes);
    } catch (err) {
      setError(err.message || 'Failed to load Retention Action Center metrics.');
    } finally {
      setMetricsLoading(false);
    }
  }, []);

  const loadTasks = useCallback(async () => {
    setTasksLoading(true);
    setError(null);
    try {
      const res = await api.getActionTasks({
        search: debouncedSearch,
        status: filters.status,
        priority: filters.priority,
        assigned_to: filters.assigned_to,
        source_type: filters.source_type,
        due_filter: filters.due_filter,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: pageSize,
      });
      setTasksData(res);
    } catch (err) {
      setError(err.message || 'Failed to load retention tasks.');
    } finally {
      setTasksLoading(false);
    }
  }, [debouncedSearch, filters, sortBy, sortOrder, page, pageSize]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadAssigneesAndMetrics();
    });
    return () => { active = false; };
  }, [loadAssigneesAndMetrics]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadTasks();
    });
    return () => { active = false; };
  }, [loadTasks]);

  const loadTaskDetail = useCallback(async (taskId) => {
    setSelectedTaskId(taskId);
    setDetailLoading(true);
    setDetailError(null);
    try {
      const res = await api.getActionTaskDetail(taskId);
      setTaskDetail(res);
    } catch (err) {
      setDetailError(err.message || `Failed to load task ${taskId}.`);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const refreshAll = useCallback(
    async (taskIdToReload = null) => {
      await Promise.all([loadAssigneesAndMetrics(), loadTasks()]);
      if (taskIdToReload) {
        await loadTaskDetail(taskIdToReload);
      }
    },
    [loadAssigneesAndMetrics, loadTasks, loadTaskDetail]
  );

  const handleFilterChange = (key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPage(1);
  };

  const handleReset = () => {
    setFilters({
      status: 'All',
      priority: 'All',
      assigned_to: 'All',
      source_type: 'All',
      due_filter: 'All',
    });
    setSearchInput('');
    setDebouncedSearch('');
    setSortBy('due_date');
    setSortOrder('asc');
    setPage(1);
  };

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortOrder(field === 'priority' || field === 'created_at' ? 'desc' : 'asc');
    }
    setPage(1);
  };

  const isFiltered = Boolean(
    filters.status !== 'All' ||
      filters.priority !== 'All' ||
      filters.assigned_to !== 'All' ||
      filters.source_type !== 'All' ||
      filters.due_filter !== 'All' ||
      debouncedSearch !== ''
  );

  const kpis = metrics?.kpis;
  const tasks = tasksData?.items || [];
  const totalTasks = tasksData?.total ?? 0;
  const totalPages = tasksData?.total_pages ?? 0;
  const hasAnyTasks = (kpis?.total_tasks ?? 0) > 0;

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200">
              Retention Operations Workflow
            </span>
            <span className="text-xs text-slate-400">· Phase 5 Action Center</span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">Retention Action Center</h1>
          <p className="text-sm text-slate-500 mt-1">
            Assign retention outreach tasks, track interaction history, monitor overdue actions, and record verified retention outcomes across baseline and imported accounts.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            setModalDraft(null);
            setCreateOpen(true);
          }}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-sm transition-colors self-start sm:self-center shrink-0"
        >
          <PlusCircle size={15} />
          <span>Create Retention Task</span>
        </button>
      </div>

      {/* 6 KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        <KPICard
          title="Total Open Tasks"
          value={kpis ? kpis.total_open_tasks.toLocaleString() : '—'}
          subtext={kpis ? `${kpis.total_tasks} total created` : 'Pending + Active'}
          color={PALETTE.royal}
          icon={ListTodo}
        />
        <KPICard
          title="Pending Tasks"
          value={kpis ? kpis.pending_tasks.toLocaleString() : '—'}
          subtext="Awaiting first outreach"
          color={PALETTE.amber}
          icon={Clock}
        />
        <KPICard
          title="In Progress"
          value={kpis ? kpis.in_progress_tasks.toLocaleString() : '—'}
          subtext="Active investigation"
          color={PALETTE.blue}
          icon={Target}
        />
        <KPICard
          title="Contacted Tasks"
          value={kpis ? kpis.contacted_tasks.toLocaleString() : '—'}
          subtext="Outreach delivered"
          color="#4F46E5"
          icon={PhoneCall}
        />
        <KPICard
          title="Overdue Tasks"
          value={kpis ? kpis.overdue_tasks.toLocaleString() : '—'}
          subtext="Open tasks past due date"
          color={PALETTE.red}
          icon={AlertTriangle}
        />
        <KPICard
          title="Successfully Resolved"
          value={kpis ? kpis.resolved_tasks.toLocaleString() : '—'}
          subtext={kpis ? `${kpis.unsuccessful_tasks} unsuccessful` : 'Recorded outcome'}
          color={PALETTE.teal}
          icon={CheckCircle2}
        />
      </div>

      {/* 4 Visualizations Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartCard
          title="Task Status Distribution"
          subtitle="Live operational status breakdown across all tasks"
          badge="Donut"
        >
          {!hasAnyTasks ? (
            <p className="text-xs text-slate-400">Create your first retention task to view status distribution.</p>
          ) : (
            <div className="w-full h-[240px]">
              <ResponsiveContainer width="100%" height={240}>
                <PieChart>
                  <Pie
                    data={metrics.status_distribution.filter((d) => d.value > 0)}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={3}
                  >
                    {metrics.status_distribution
                      .filter((d) => d.value > 0)
                      .map((entry, idx) => (
                        <Cell key={idx} fill={entry.color} />
                      ))}
                  </Pie>
                  <Tooltip formatter={(v, name) => [`${v} tasks`, name]} />
                  <Legend verticalAlign="bottom" height={32} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Tasks by Priority"
          subtitle="Operational priority allocation (High / Medium / Low)"
          badge="Column"
        >
          {!hasAnyTasks ? (
            <p className="text-xs text-slate-400">No task records available yet.</p>
          ) : (
            <div className="w-full h-[240px]">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={metrics.priority_distribution} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip formatter={(v) => [`${v} tasks`, 'Tasks']} />
                  <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                    {metrics.priority_distribution.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Workload by Assignee"
          subtitle="Open, overdue, and completed tasks per retention team member"
          badge="Stacked Bar"
        >
          {!hasAnyTasks ? (
            <p className="text-xs text-slate-400">Assign tasks to inspect team workload distribution.</p>
          ) : (
            <div className="w-full h-[240px]">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={metrics.workload_by_assignee} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis dataKey="display_name" tick={{ fontSize: 11, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip />
                  <Legend verticalAlign="bottom" height={32} />
                  <Bar dataKey="open" name="Open" fill={PALETTE.blue} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="overdue" name="Overdue" fill={PALETTE.red} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="completed" name="Completed" fill={PALETTE.teal} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Overdue vs. Non-Overdue Tasks"
          subtitle="Unfinished past-due tasks vs. on-track and completed tasks"
          badge="Column"
        >
          {!hasAnyTasks ? (
            <p className="text-xs text-slate-400">No due-date monitoring records yet.</p>
          ) : (
            <div className="w-full h-[240px]">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={metrics.overdue_distribution} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip formatter={(v) => [`${v} tasks`, 'Count']} />
                  <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                    {metrics.overdue_distribution.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      {/* Search & Filters Bar */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-slate-800 text-xs font-bold uppercase tracking-wider">
            <div className="w-7 h-7 rounded-md bg-blue-50 text-blue-600 flex items-center justify-center">
              <Filter size={15} />
            </div>
            <span>Task Search & Operational Filters</span>
          </div>

          <div className="flex items-center gap-2 flex-1 max-w-md">
            <div className="relative flex-1">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search Task ID, title, Org ID, batch..."
                aria-label="Search retention tasks"
                className="w-full pl-8 pr-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-800"
              />
            </div>

            {isFiltered && (
              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-lg text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200"
              >
                <RotateCcw size={13} />
                <span>Reset</span>
              </button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 pt-1 border-t border-slate-100 text-xs">
          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Status</label>
            <select
              value={filters.status}
              onChange={(e) => handleFilterChange('status', e.target.value)}
              aria-label="Filter by Status"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Statuses</option>
              <option value="Pending">Pending</option>
              <option value="In Progress">In Progress</option>
              <option value="Contacted">Contacted</option>
              <option value="Resolved">Resolved</option>
              <option value="Unsuccessful">Unsuccessful</option>
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Priority</label>
            <select
              value={filters.priority}
              onChange={(e) => handleFilterChange('priority', e.target.value)}
              aria-label="Filter by Priority"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Priorities</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Assignee</label>
            <select
              value={filters.assigned_to}
              onChange={(e) => handleFilterChange('assigned_to', e.target.value)}
              aria-label="Filter by Assignee"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Assignees</option>
              {assignees.map((u) => (
                <option key={u.username} value={u.username}>
                  {u.display_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Source</label>
            <select
              value={filters.source_type}
              onChange={(e) => handleFilterChange('source_type', e.target.value)}
              aria-label="Filter by Customer Source"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Sources</option>
              <option value="baseline">Baseline Dataset</option>
              <option value="imported">Imported Batches</option>
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Due Date</label>
            <select
              value={filters.due_filter}
              onChange={(e) => handleFilterChange('due_filter', e.target.value)}
              aria-label="Filter by Due Date"
              className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-800"
            >
              <option value="All">All Due Dates</option>
              <option value="overdue">Overdue Only</option>
              <option value="due_today">Due Today</option>
              <option value="upcoming">Upcoming (Open)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Tasks Table */}
      <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-slate-900">
              Retention Tasks ({totalTasks.toLocaleString()} matching)
            </h2>
            <p className="text-xs text-slate-500">
              Click any task to update status, record outcomes, reassign owner, or log chronological interactions.
            </p>
          </div>

          <select
            value={pageSize}
            onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
            aria-label="Tasks per page"
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-semibold text-slate-800 self-start sm:self-center"
          >
            <option value={10}>10 / page</option>
            <option value={20}>20 / page</option>
            <option value={50}>50 / page</option>
          </select>
        </div>

        {error && (
          <div className="p-4 bg-red-50 border-b border-red-200 text-xs text-red-800 flex items-center justify-between">
            <span className="inline-flex items-center gap-2">
              <AlertCircle size={16} /> {error}
            </span>
            <button type="button" onClick={() => refreshAll()} className="px-3 py-1 bg-red-600 text-white rounded font-semibold">
              Retry
            </button>
          </div>
        )}

        {!error && (tasksLoading || metricsLoading) && tasks.length === 0 ? (
          <div className="py-16 flex flex-col items-center justify-center text-slate-500">
            <Loader2 size={26} className="animate-spin text-blue-600 mb-2" />
            <p className="text-xs">Loading Retention Action Center...</p>
          </div>
        ) : !error && tasks.length === 0 ? (
          <div className="py-16 px-6 text-center">
            <div className="w-12 h-12 rounded-xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
              <Target size={22} />
            </div>
            <h3 className="text-sm font-bold text-slate-800">
              {isFiltered ? 'No matching retention tasks' : 'No retention tasks created yet'}
            </h3>
            <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
              {isFiltered
                ? 'Try clearing or adjusting your active search and filters.'
                : 'Create a retention task directly below or from any organization in Customer Management or Churn Prediction Center.'}
            </p>
            <div className="mt-4 flex justify-center gap-2">
              {isFiltered ? (
                <button
                  type="button"
                  onClick={handleReset}
                  className="px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold"
                >
                  Reset Filters
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => { setModalDraft(null); setCreateOpen(true); }}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold"
                >
                  <PlusCircle size={14} /> Create First Task
                </button>
              )}
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-[11px]">
              <thead className="bg-[#0F172A]">
                <tr>
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 whitespace-nowrap">Task ID</th>
                  <SortHeader label="Org ID" field="organization_id" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 whitespace-nowrap">Source</th>
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 whitespace-nowrap">Task Title</th>
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 whitespace-nowrap">Type</th>
                  <SortHeader label="Priority" field="priority" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <SortHeader label="Status" field="status" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 whitespace-nowrap">Assignee</th>
                  <SortHeader label="Due Date" field="due_date" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 whitespace-nowrap">Overdue</th>
                  <SortHeader label="Created" field="created_at" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                  <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 text-center whitespace-nowrap">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {tasks.map((t) => (
                  <tr
                    key={t.task_id}
                    onClick={() => loadTaskDetail(t.task_id)}
                    className={`cursor-pointer transition-colors ${t.is_overdue ? 'bg-red-50/25 hover:bg-red-50/50' : 'hover:bg-blue-50/40'}`}
                  >
                    <td className="px-1.5 py-2 font-mono font-bold text-slate-900 whitespace-nowrap">{t.task_id}</td>
                    <td className="px-1.5 py-2 whitespace-nowrap">
                      <div className="font-mono font-bold text-slate-800">#{t.organization_id}</div>
                      {t.customer_industry && (
                        <div className="text-[10px] text-slate-400">{t.customer_industry}</div>
                      )}
                    </td>
                    <td className="px-1.5 py-2 whitespace-nowrap">
                      <span className={`px-1.5 py-0.5 rounded-full text-[10px] font-bold border ${
                        t.source_type === 'baseline'
                          ? 'bg-blue-50 text-blue-700 border-blue-200'
                          : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      }`}>
                        {t.source_type === 'baseline' ? 'Baseline' : 'Imported'}
                      </span>
                    </td>
                    <td className="px-1.5 py-2 max-w-[140px]">
                      <div className="font-semibold text-slate-900 truncate" title={t.title}>{t.title}</div>
                      <div className="text-[10px] text-slate-400">{t.interaction_count} interaction(s)</div>
                    </td>
                    <td className="px-1.5 py-2 text-slate-700 max-w-[115px] truncate" title={t.task_type}>{t.task_type}</td>
                    <td className="px-1.5 py-2 whitespace-nowrap">
                      <TaskPriorityBadge priority={t.priority} />
                    </td>
                    <td className="px-1.5 py-2 whitespace-nowrap">
                      <TaskStatusBadge status={t.status} />
                    </td>
                    <td className="px-1.5 py-2 font-medium text-slate-800 max-w-[110px] truncate" title={t.assigned_to_name}>{t.assigned_to_name}</td>
                    <td className={`px-1.5 py-2 whitespace-nowrap font-mono ${t.is_overdue ? 'text-red-600 font-bold' : 'text-slate-700'}`}>
                      {t.due_date}
                    </td>
                    <td className="px-1.5 py-2 whitespace-nowrap">
                      {t.is_overdue ? (
                        <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-red-100 text-red-800 border border-red-200">
                          <AlertTriangle size={10} /> Overdue
                        </span>
                      ) : (
                        <span className="text-[11px] text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-1.5 py-2 text-slate-500 whitespace-nowrap font-mono">{t.created_at.slice(0, 10)}</td>
                    <td className="px-1.5 py-2 text-center whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          loadTaskDetail(t.task_id);
                        }}
                        className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-blue-50 hover:bg-blue-600 text-blue-700 hover:text-white text-[11px] font-semibold"
                        aria-label={`Open task ${t.task_id}`}
                      >
                        <Eye size={12} />
                        <span>Open</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {totalTasks > 0 && (
          <div className="px-5 py-3 border-t border-slate-200 bg-slate-50/60 flex items-center justify-between text-xs text-slate-600">
            <span>
              Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({totalTasks.toLocaleString()} tasks)
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40"
              >
                <ChevronLeft size={13} /> Prev
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40"
              >
                Next <ChevronRight size={13} />
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Create Task Modal */}
      <CreateTaskModal
        open={createOpen}
        initialDraft={modalDraft}
        assignees={assignees}
        onClose={() => {
          setCreateOpen(false);
          setModalDraft(null);
        }}
        onCreated={async (createdTask) => {
          setCreateOpen(false);
          setModalDraft(null);
          await refreshAll(createdTask.task_id);
        }}
      />

      {/* Task Detail & Interaction Drawer */}
      <TaskDetailDrawer
        taskId={selectedTaskId}
        detail={taskDetail}
        loading={detailLoading}
        error={detailError}
        assignees={assignees}
        onClose={() => {
          setSelectedTaskId(null);
          setTaskDetail(null);
        }}
        onRefresh={(tId) => refreshAll(tId)}
      />
    </div>
  );
}
