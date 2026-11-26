import React, { useState, useEffect } from 'react';
import {
  X,
  Target,
  Building2,
  UserCheck,
  Calendar,
  AlertTriangle,
  MessageSquarePlus,
  Clock,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Info,
  Loader2,
  DollarSign,
  ShieldAlert,
} from 'lucide-react';
import api from '../../services/api';

const STATUSES = ['Pending', 'In Progress', 'Contacted', 'Resolved', 'Unsuccessful'];
const TERMINAL = new Set(['Resolved', 'Unsuccessful']);
const INTERACTION_TYPES = ['Call', 'Email', 'Meeting', 'Other'];

export function TaskStatusBadge({ status }) {
  const map = {
    Pending: 'bg-amber-50 text-amber-800 border-amber-200',
    'In Progress': 'bg-blue-50 text-blue-700 border-blue-200',
    Contacted: 'bg-indigo-50 text-indigo-800 border-indigo-200',
    Resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Unsuccessful: 'bg-red-50 text-red-700 border-red-200',
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold border whitespace-nowrap ${map[status] || map.Pending}`}>
      {status}
    </span>
  );
}

export function TaskPriorityBadge({ priority }) {
  const map = {
    High: 'bg-red-50 text-red-700 border-red-200',
    Medium: 'bg-amber-50 text-amber-800 border-amber-200',
    Low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold border whitespace-nowrap ${map[priority] || map.Medium}`}>
      {priority}
    </span>
  );
}

function nowLocalDatetimeInput() {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}

export default function TaskDetailDrawer({
  taskId,
  detail,
  loading,
  error,
  assignees = [],
  onClose,
  onRefresh,
}) {
  const [nextStatus, setNextStatus] = useState('Pending');
  const [outcomeInput, setOutcomeInput] = useState('');
  const [statusSaving, setStatusSaving] = useState(false);
  const [statusError, setStatusError] = useState(null);

  const [nextAssignee, setNextAssignee] = useState('');
  const [assignSaving, setAssignSaving] = useState(false);

  const [intType, setIntType] = useState('Call');
  const [intDate, setIntDate] = useState(nowLocalDatetimeInput());
  const [intNotes, setIntNotes] = useState('');
  const [intSaving, setIntSaving] = useState(false);
  const [intError, setIntError] = useState(null);

  useEffect(() => {
    if (!detail?.task) return undefined;
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      setNextStatus(detail.task.status);
      setOutcomeInput(detail.task.outcome || '');
      setNextAssignee(detail.task.assigned_to);
      setStatusError(null);
      setIntError(null);
    });
    return () => { active = false; };
  }, [detail]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  if (!taskId) return null;

  const task = detail?.task;
  const customer = detail?.customer;
  const pred = detail?.linked_prediction;
  const interactions = detail?.interactions || [];
  const isTerminalNow = task ? TERMINAL.has(task.status) : false;

  const handleStatusUpdate = async (e) => {
    e.preventDefault();
    if (!task) return;
    if (TERMINAL.has(nextStatus) && !outcomeInput.trim()) {
      setStatusError(`Please record a retention outcome before marking this task as ${nextStatus}.`);
      return;
    }
    setStatusSaving(true);
    setStatusError(null);
    try {
      await api.updateActionTaskStatus(task.task_id, nextStatus, outcomeInput.trim() || null);
      await onRefresh(task.task_id);
    } catch (err) {
      setStatusError(err.message || 'Status update failed.');
    } finally {
      setStatusSaving(false);
    }
  };

  const handleReassign = async () => {
    if (!task || !nextAssignee || nextAssignee === task.assigned_to) return;
    setAssignSaving(true);
    setStatusError(null);
    try {
      await api.reassignActionTask(task.task_id, nextAssignee);
      await onRefresh(task.task_id);
    } catch (err) {
      setStatusError(err.message || 'Reassignment failed.');
    } finally {
      setAssignSaving(false);
    }
  };

  const handleAddInteraction = async (e) => {
    e.preventDefault();
    if (!task) return;
    if (!intNotes.trim()) {
      setIntError('Please enter interaction notes.');
      return;
    }
    setIntSaving(true);
    setIntError(null);
    try {
      await api.addTaskInteraction(task.task_id, {
        interaction_type: intType,
        interaction_date: intDate ? new Date(intDate).toISOString() : undefined,
        notes: intNotes.trim(),
      });
      setIntNotes('');
      setIntDate(nowLocalDatetimeInput());
      await onRefresh(task.task_id);
    } catch (err) {
      setIntError(err.message || 'Failed to record customer interaction.');
    } finally {
      setIntSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={`Task Detail ${taskId}`}>
      <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-[2px]" onClick={onClose} />

      <div className="relative z-10 w-full max-w-2xl bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden">
        {/* Top Header */}
        <div className="bg-[#0F172A] text-white px-6 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-lg bg-blue-600/20 border border-blue-400/30 flex items-center justify-center text-blue-300 shrink-0">
              <Target size={20} />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-mono text-xs text-blue-300 font-bold">{taskId}</span>
                {task?.is_overdue && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-red-500/25 text-red-200 border border-red-400/40">
                    <AlertTriangle size={10} /> Overdue
                  </span>
                )}
              </div>
              <h2 className="text-base font-bold truncate mt-0.5">
                {task ? task.title : 'Loading retention task...'}
              </h2>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 shrink-0"
            aria-label="Close task drawer"
          >
            <X size={20} />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5 bg-[#F8FAFC]">
          {loading && !detail && (
            <div className="py-20 flex flex-col items-center justify-center text-slate-500">
              <Loader2 size={28} className="animate-spin text-blue-600 mb-3" />
              <p className="text-sm font-medium">Loading task details and interaction log...</p>
            </div>
          )}

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-xs text-red-800 flex items-start gap-2.5">
              <AlertCircle size={18} className="text-red-600 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {task && customer && (
            <>
              {/* Task Status & Overview */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <TaskStatusBadge status={task.status} />
                    <TaskPriorityBadge priority={task.priority} />
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-700">
                      {task.task_type}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 flex items-center gap-1.5">
                    <Calendar size={13} className={task.is_overdue ? 'text-red-500' : 'text-slate-400'} />
                    <span className={task.is_overdue ? 'text-red-600 font-bold' : 'font-semibold text-slate-700'}>
                      Due: {task.due_date}
                    </span>
                  </div>
                </div>

                {task.description && (
                  <p className="text-xs text-slate-700 leading-relaxed bg-slate-50 border border-slate-100 rounded-lg p-3">
                    {task.description}
                  </p>
                )}

                {task.outcome && TERMINAL.has(task.status) && (
                  <div className={`rounded-lg border p-3 text-xs flex items-start gap-2 ${
                    task.status === 'Resolved'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-red-50 border-red-200 text-red-900'
                  }`}>
                    {task.status === 'Resolved' ? (
                      <CheckCircle2 size={16} className="text-emerald-600 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle size={16} className="text-red-600 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <span className="font-bold block">Recorded Retention Outcome ({task.status}):</span>
                      <span>{task.outcome}</span>
                    </div>
                  </div>
                )}

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-[11px] text-slate-500 pt-2 border-t border-slate-100">
                  <div>
                    Assignee: <strong className="text-slate-800 block">{task.assigned_to_name}</strong>
                  </div>
                  <div>
                    Created By: <strong className="text-slate-800 block">{task.created_by_name}</strong>
                  </div>
                  <div>
                    Last Updated: <strong className="text-slate-800 block">{task.updated_at}</strong>
                  </div>
                </div>
              </section>

              {/* Status Transition & Reassignment Controls */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800 border-b border-slate-100 pb-2.5">
                  Task Progress & Assignment Controls
                </h3>

                {/* Reassignment */}
                <div className="flex flex-col sm:flex-row sm:items-end gap-2">
                  <div className="flex-1">
                    <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                      Assigned Retention Owner
                    </label>
                    <select
                      value={nextAssignee}
                      onChange={(e) => setNextAssignee(e.target.value)}
                      aria-label="Reassign task owner"
                      className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 font-medium text-slate-800"
                    >
                      {assignees.map((u) => (
                        <option key={u.username} value={u.username}>
                          {u.display_name} ({u.role})
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    onClick={handleReassign}
                    disabled={assignSaving || nextAssignee === task.assigned_to}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-900 text-white text-xs font-semibold disabled:opacity-40"
                  >
                    {assignSaving ? <Loader2 size={13} className="animate-spin" /> : <UserCheck size={13} />}
                    <span>Reassign</span>
                  </button>
                </div>

                {/* Status Update */}
                <form onSubmit={handleStatusUpdate} className="space-y-3 pt-2 border-t border-slate-100">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                        Update Status
                      </label>
                      <select
                        value={nextStatus}
                        onChange={(e) => setNextStatus(e.target.value)}
                        disabled={isTerminalNow}
                        aria-label="Update task status"
                        className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 font-medium text-slate-800 disabled:opacity-60"
                      >
                        {STATUSES.map((s) => (
                          <option key={s} value={s}>{s}</option>
                        ))}
                      </select>
                    </div>

                    <div className="flex items-end">
                      <button
                        type="submit"
                        disabled={statusSaving || isTerminalNow}
                        className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold disabled:opacity-40"
                      >
                        {statusSaving ? <Loader2 size={13} className="animate-spin" /> : <CheckCircle2 size={13} />}
                        <span>Save Status</span>
                      </button>
                    </div>
                  </div>

                  {(TERMINAL.has(nextStatus) || outcomeInput) && (
                    <div>
                      <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                        Retention Outcome {TERMINAL.has(nextStatus) ? '(Required for terminal status)' : '(Optional)'}
                      </label>
                      <input
                        type="text"
                        value={outcomeInput}
                        onChange={(e) => setOutcomeInput(e.target.value)}
                        disabled={isTerminalNow}
                        placeholder="e.g., Customer renewed annual subscription with onboarding follow-up"
                        aria-label="Retention outcome"
                        className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-slate-800 disabled:opacity-60"
                      />
                    </div>
                  )}

                  {nextStatus === 'Contacted' && !isTerminalNow && (
                    <p className="text-[11px] text-indigo-700 bg-indigo-50 border border-indigo-100 rounded-lg px-3 py-2 flex items-center gap-1.5">
                      <Info size={13} className="shrink-0" />
                      <span>Marking a task as Contacted records outreach progress only — it does not confirm customer retention.</span>
                    </p>
                  )}

                  {statusError && (
                    <div className="text-xs text-red-800 bg-red-50 border border-red-200 rounded-lg p-2.5 flex items-start gap-2">
                      <AlertCircle size={14} className="text-red-600 shrink-0 mt-0.5" />
                      <span>{statusError}</span>
                    </div>
                  )}
                </form>
              </section>

              {/* Source-Strict Customer Context */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-800 flex items-center gap-1.5">
                    <Building2 size={15} className="text-blue-600" />
                    Customer Context (#{customer.organization_id})
                  </span>
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                    customer.source_type === 'baseline'
                      ? 'bg-blue-50 text-blue-700 border-blue-200'
                      : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  }`}>
                    {customer.source_label}
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <span className="text-slate-400 block">Industry</span>
                    <strong className="text-slate-800">{customer.industry || '—'}</strong>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Subscription Plan</span>
                    <strong className="text-slate-800">{customer.plan_tier || '—'}</strong>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Tenure / Sub Age</span>
                    <strong className="text-slate-800">
                      {customer.customer_tenure_days ?? '—'}d / {customer.subscription_age_days ?? '—'}d
                    </strong>
                  </div>
                  <div className="col-span-2 sm:col-span-3 flex items-center gap-2 bg-slate-50 border border-slate-200/80 rounded-lg p-2.5">
                    <DollarSign size={15} className="text-emerald-600 shrink-0" />
                    <div>
                      <span className="font-bold text-slate-900">
                        Historical Paid Revenue: {customer.historical_paid_revenue_formatted || 'Not provided'}
                      </span>
                      <p className="text-[11px] text-slate-500">{customer.revenue_note}</p>
                    </div>
                  </div>
                </div>

                {pred && (
                  <div className="bg-blue-50/70 border border-blue-200 rounded-lg p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-800 flex items-center gap-1.5">
                        <ShieldAlert size={14} className="text-blue-600" />
                        Linked Prediction ({pred.run_id})
                      </span>
                      <span className="font-bold text-blue-800">
                        {pred.churn_probability_pct} ({pred.risk_category})
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-600">{pred.estimate_note}</p>
                  </div>
                )}
              </section>

              {/* Chronological Interaction Timeline & Add Form */}
              <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800 flex items-center gap-1.5">
                    <Clock size={15} className="text-blue-600" />
                    Customer Interaction History ({interactions.length})
                  </h3>
                  <span className="text-[11px] text-slate-400">Append-only chronological log</span>
                </div>

                {interactions.length === 0 ? (
                  <p className="text-xs text-slate-500 py-3 text-center bg-slate-50 rounded-lg border border-slate-100">
                    No customer interactions recorded for this task yet.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {interactions.map((item) => (
                      <div key={item.interaction_id} className="border-l-2 border-blue-500 pl-3.5 py-1 space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                          <div className="flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-700 font-bold">
                              {item.interaction_type}
                            </span>
                            <span className="font-semibold text-slate-800">{item.created_by_name}</span>
                          </div>
                          <span className="text-slate-400 font-mono">{item.interaction_date}</span>
                        </div>
                        <p className="text-xs text-slate-700 leading-relaxed">{item.notes}</p>
                      </div>
                    ))}
                  </div>
                )}

                {/* Add Interaction Form */}
                <form onSubmit={handleAddInteraction} className="pt-3 border-t border-slate-100 space-y-3">
                  <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <MessageSquarePlus size={14} className="text-blue-600" />
                    Log New Interaction
                  </p>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                    <div>
                      <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                        Interaction Type
                      </label>
                      <select
                        value={intType}
                        onChange={(e) => setIntType(e.target.value)}
                        aria-label="Interaction Type"
                        className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg font-medium text-slate-800"
                      >
                        {INTERACTION_TYPES.map((t) => (
                          <option key={t} value={t}>{t}</option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                        Date & Time
                      </label>
                      <input
                        type="datetime-local"
                        value={intDate}
                        onChange={(e) => setIntDate(e.target.value)}
                        aria-label="Interaction Date and Time"
                        className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg font-medium text-slate-800"
                      />
                    </div>
                  </div>

                  <textarea
                    rows={2}
                    value={intNotes}
                    onChange={(e) => setIntNotes(e.target.value)}
                    placeholder="Record summary of call, email outreach, meeting feedback, or next steps..."
                    aria-label="Interaction Notes"
                    className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-800"
                  />

                  {intError && (
                    <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg p-2">
                      {intError}
                    </div>
                  )}

                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={intSaving}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#10B981] hover:bg-emerald-600 text-white text-xs font-semibold shadow-xs disabled:opacity-50"
                    >
                      {intSaving ? <Loader2 size={13} className="animate-spin" /> : <MessageSquarePlus size={13} />}
                      <span>Add Interaction</span>
                    </button>
                  </div>
                </form>
              </section>
            </>
          )}
        </div>

        <div className="px-6 py-3 bg-white border-t border-slate-200 flex items-center justify-between text-xs text-slate-500 shrink-0">
          <span>Operational task workflow · Separate from ML predictions</span>
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
