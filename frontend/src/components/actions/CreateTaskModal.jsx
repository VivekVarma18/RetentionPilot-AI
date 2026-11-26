import React, { useState, useEffect } from 'react';
import {
  X,
  PlusCircle,
  Search,
  Building2,
  Loader2,
  AlertCircle,
  Info,
} from 'lucide-react';
import api from '../../services/api';

const TASK_TYPES = [
  'Follow-up Call',
  'Email Outreach',
  'Renewal Discussion',
  'Payment Issue',
  'Product Engagement',
  'Customer Feedback',
  'Other',
];

const PRIORITIES = ['High', 'Medium', 'Low'];

function defaultDueDate() {
  const d = new Date();
  d.setDate(d.getDate() + 5);
  return d.toISOString().slice(0, 10);
}

export default function CreateTaskModal({
  open,
  initialDraft,
  assignees = [],
  onClose,
  onCreated,
}) {
  const [sourceType, setSourceType] = useState('baseline');
  const [customerSearch, setCustomerSearch] = useState('');
  const [customerOptions, setCustomerOptions] = useState([]);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [selectedCustomer, setSelectedCustomer] = useState(null);

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [taskType, setTaskType] = useState('Follow-up Call');
  const [priority, setPriority] = useState('High');
  const [assignedTo, setAssignedTo] = useState('');
  const [dueDate, setDueDate] = useState(defaultDueDate());

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  // Sync draft / defaults when opened
  useEffect(() => {
    if (!open) return undefined;
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      setError(null);

      if (initialDraft) {
        setSourceType(initialDraft.source_type || 'baseline');
        setSelectedCustomer(initialDraft);
        setTitle(
          initialDraft.title ||
            `Retention outreach for Org #${initialDraft.organization_id}`
        );
        setDescription(initialDraft.description || '');
        setTaskType(initialDraft.task_type || 'Follow-up Call');
        setPriority(initialDraft.priority || 'High');
      } else {
        setSourceType('baseline');
        setSelectedCustomer(null);
        setCustomerSearch('');
        setTitle('');
        setDescription('');
        setTaskType('Follow-up Call');
        setPriority('High');
      }
      setDueDate(defaultDueDate());
      if (assignees.length > 0) {
        const mgr = assignees.find((a) => a.role === 'retention_manager') || assignees[0];
        setAssignedTo(mgr.username);
      }
    });
    return () => { active = false; };
  }, [open, initialDraft, assignees]);

  // Customer lookup when modal is open and customer is not locked via initialDraft
  useEffect(() => {
    if (!open || initialDraft) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      setLookupLoading(true);
      try {
        const res = await api.lookupActionCustomers({
          source_type: sourceType,
          q: customerSearch,
          limit: 20,
        });
        if (!cancelled) setCustomerOptions(res || []);
      } catch {
        if (!cancelled) setCustomerOptions([]);
      } finally {
        if (!cancelled) setLookupLoading(false);
      }
    }, 200);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [open, initialDraft, sourceType, customerSearch]);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedCustomer) {
      setError('Please select a verified baseline or imported customer organization.');
      return;
    }
    if (!title.trim() || title.trim().length < 2) {
      setError('Please enter a descriptive task title.');
      return;
    }
    if (!assignedTo) {
      setError('Please select an active assignee.');
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const created = await api.createActionTask({
        source_type: selectedCustomer.source_type,
        organization_id: Number(selectedCustomer.organization_id),
        batch_id: selectedCustomer.source_type === 'imported' ? selectedCustomer.batch_id : null,
        prediction_run_id:
          selectedCustomer.source_type === 'imported'
            ? selectedCustomer.prediction_run_id || null
            : null,
        title: title.trim(),
        description: description.trim() || null,
        task_type: taskType,
        priority,
        assigned_to: assignedTo,
        due_date: dueDate,
      });
      onCreated(created);
    } catch (err) {
      setError(err.message || 'Failed to create retention task.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Create Retention Task"
    >
      <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-[2px]" onClick={onClose} />

      <div className="relative z-10 w-full max-w-2xl bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[92vh]">
        {/* Header */}
        <div className="bg-[#0F172A] text-white px-6 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-blue-600/20 border border-blue-400/30 flex items-center justify-center text-blue-300">
              <PlusCircle size={19} />
            </div>
            <div>
              <h2 className="text-base font-bold">Create Retention Task</h2>
              <p className="text-xs text-slate-400">
                Assign operational customer outreach linked strictly by customer source
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            aria-label="Close modal"
          >
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto p-6 space-y-5 bg-[#F8FAFC]">
          {/* Customer Selection */}
          <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-700 flex items-center gap-1.5">
                <Building2 size={14} className="text-blue-600" />
                Customer Target (Source-Aware)
              </span>
              {selectedCustomer && (
                <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${
                  selectedCustomer.source_type === 'baseline'
                    ? 'bg-blue-50 text-blue-700 border-blue-200'
                    : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                }`}>
                  {selectedCustomer.source_type === 'baseline'
                    ? 'Baseline Cohort'
                    : `Imported · ${selectedCustomer.batch_id}`}
                </span>
              )}
            </div>

            {!initialDraft && (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <div>
                    <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                      Data Source
                    </label>
                    <select
                      value={sourceType}
                      onChange={(e) => {
                        setSourceType(e.target.value);
                        setSelectedCustomer(null);
                      }}
                      aria-label="Task customer source"
                      className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-2 font-medium text-slate-800"
                    >
                      <option value="baseline">Baseline Dataset (1,918)</option>
                      <option value="imported">Imported Batches</option>
                    </select>
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                      Search Organization
                    </label>
                    <div className="relative">
                      <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={customerSearch}
                        onChange={(e) => setCustomerSearch(e.target.value)}
                        placeholder="Search Org ID, industry, plan..."
                        className="w-full pl-8 pr-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-800"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                    Select Organization ({lookupLoading ? 'searching...' : `${customerOptions.length} found`})
                  </label>
                  <select
                    value={
                      selectedCustomer
                        ? `${selectedCustomer.source_type}::${selectedCustomer.batch_id || ''}::${selectedCustomer.organization_id}`
                        : ''
                    }
                    onChange={(e) => {
                      const val = e.target.value;
                      const found = customerOptions.find(
                        (c) => `${c.source_type}::${c.batch_id || ''}::${c.organization_id}` === val
                      );
                      setSelectedCustomer(found || null);
                      if (found && !title.trim()) {
                        setTitle(`Retention outreach for Org #${found.organization_id}`);
                      }
                    }}
                    aria-label="Select customer organization"
                    className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 font-medium text-slate-800"
                  >
                    <option value="">-- Choose an organization --</option>
                    {customerOptions.map((c) => (
                      <option
                        key={`${c.source_type}::${c.batch_id || ''}::${c.organization_id}`}
                        value={`${c.source_type}::${c.batch_id || ''}::${c.organization_id}`}
                      >
                        {c.display_label}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}

            {selectedCustomer && (
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs text-slate-700 grid grid-cols-2 sm:grid-cols-4 gap-2">
                <div>
                  <span className="text-[10px] uppercase text-slate-400 block">Organization</span>
                  <strong className="font-mono text-slate-900">#{selectedCustomer.organization_id}</strong>
                </div>
                <div>
                  <span className="text-[10px] uppercase text-slate-400 block">Industry / Plan</span>
                  <strong>{[selectedCustomer.industry, selectedCustomer.plan_tier].filter(Boolean).join(' · ') || '—'}</strong>
                </div>
                <div>
                  <span className="text-[10px] uppercase text-slate-400 block">Hist. Paid Rev</span>
                  <strong>{selectedCustomer.historical_paid_revenue_formatted || '—'}</strong>
                </div>
                <div>
                  <span className="text-[10px] uppercase text-slate-400 block">Linked Prediction</span>
                  <strong>
                    {selectedCustomer.churn_probability_pct || '—'}
                    {selectedCustomer.prediction_run_id ? ` (${selectedCustomer.prediction_run_id})` : ''}
                  </strong>
                </div>
              </div>
            )}
          </div>

          {/* Task Metadata */}
          <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3 text-xs">
            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1" htmlFor="task-title-input">
                Task Title *
              </label>
              <input
                id="task-title-input"
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Executive check-in and renewal strategy call"
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-slate-900 font-medium"
              />
            </div>

            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1" htmlFor="task-desc-input">
                Action Description
              </label>
              <textarea
                id="task-desc-input"
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Context for outreach, billing notes, or engagement goals..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-slate-900"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Task Type</label>
                <select
                  value={taskType}
                  onChange={(e) => setTaskType(e.target.value)}
                  aria-label="Task Type"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg font-medium text-slate-800"
                >
                  {TASK_TYPES.map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                  Operational Priority
                </label>
                <select
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  aria-label="Operational Priority"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg font-medium text-slate-800"
                >
                  {PRIORITIES.map((p) => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Assign To *</label>
                <select
                  value={assignedTo}
                  onChange={(e) => setAssignedTo(e.target.value)}
                  aria-label="Assign To"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg font-medium text-slate-800"
                >
                  {assignees.map((u) => (
                    <option key={u.username} value={u.username}>
                      {u.display_name} ({u.role})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1" htmlFor="task-due-input">
                  Due Date *
                </label>
                <input
                  id="task-due-input"
                  type="date"
                  required
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg font-medium text-slate-800"
                />
              </div>
            </div>

            <div className="bg-blue-50/70 border border-blue-100 rounded-lg p-2.5 flex items-start gap-2 text-[11px] text-slate-700">
              <Info size={14} className="text-blue-600 shrink-0 mt-0.5" />
              <span>
                Operational priority (High/Medium/Low) guides team scheduling and is independent of model risk bands or P1/P2/P3 segmentation.
              </span>
            </div>
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-xs text-red-800 flex items-start gap-2">
              <AlertCircle size={15} className="text-red-600 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="px-4 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-xs disabled:opacity-50"
            >
              {submitting ? <Loader2 size={14} className="animate-spin" /> : <PlusCircle size={14} />}
              <span>Create Retention Task</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
