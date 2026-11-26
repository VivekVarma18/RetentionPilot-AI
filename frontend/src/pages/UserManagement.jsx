import React, { useCallback, useEffect, useState } from 'react';
import {
  UserCog,
  UserPlus,
  Search,
  Shield,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  AlertCircle,
  KeyRound,
  Eye,
  X,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
} from 'lucide-react';

import api from '../services/api';
import { useAuth } from '../context/useAuth';

function RoleBadge({ role }) {
  return role === 'admin' ? (
    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-[#1E3A8A] text-white">
      <ShieldCheck size={11} /> admin
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-blue-50 text-blue-800 border border-blue-200">
      <Shield size={11} /> retention_manager
    </span>
  );
}

function StatusBadge({ active }) {
  return active ? (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
      <CheckCircle2 size={11} /> Active
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-red-50 text-red-700 border border-red-200">
      <XCircle size={11} /> Inactive
    </span>
  );
}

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

export default function UserManagement() {
  const { isAdmin, user: currentUser } = useAuth();
  const [subTab, setSubTab] = useState('directory'); // 'directory' | 'roles'

  const [listData, setListData] = useState(null);
  const [roleMatrix, setRoleMatrix] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);

  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [sortBy, setSortBy] = useState('created_at');
  const [sortOrder, setSortOrder] = useState('asc');
  const [page, setPage] = useState(1);

  // Create User modal state
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState({
    username: '',
    display_name: '',
    email: '',
    role: 'retention_manager',
    password: '',
  });
  const [createBusy, setCreateBusy] = useState(false);
  const [createErr, setCreateErr] = useState(null);

  // Detail & Admin Actions drawer state
  const [selectedUserId, setSelectedUserId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [editForm, setEditForm] = useState({ display_name: '', email: '', role: 'retention_manager' });
  const [resetPwForm, setResetPwForm] = useState({ new_password: '', confirm_password: '' });
  const [drawerBusy, setDrawerBusy] = useState(false);
  const [drawerErr, setDrawerErr] = useState(null);

  // Confirmation modal for destructive activate/deactivate action
  const [confirmToggleUser, setConfirmToggleUser] = useState(null);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput);
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadUsers = useCallback(async () => {
    if (!isAdmin) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [usersRes, matrixRes] = await Promise.all([
        api.getUsers({
          search: debouncedSearch,
          role: roleFilter,
          status: statusFilter,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 15,
        }),
        roleMatrix.length ? Promise.resolve(roleMatrix) : api.getRoleMatrix(),
      ]);
      setListData(usersRes);
      if (!roleMatrix.length) setRoleMatrix(matrixRes);
    } catch (err) {
      setError(err.message || 'Failed to load user directory.');
    } finally {
      setLoading(false);
    }
  }, [isAdmin, debouncedSearch, roleFilter, statusFilter, sortBy, sortOrder, page, roleMatrix]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadUsers();
    });
    return () => { active = false; };
  }, [loadUsers]);

  const openUserDetail = async (userId) => {
    setSelectedUserId(userId);
    setDetail(null);
    setDrawerErr(null);
    setResetPwForm({ new_password: '', confirm_password: '' });
    setDetailLoading(true);
    try {
      const d = await api.getUserDetail(userId);
      setDetail(d);
      setEditForm({
        display_name: d.user.display_name,
        email: d.user.email,
        role: d.user.role,
      });
    } catch (err) {
      setDrawerErr(err.message || 'Unable to load user details.');
    } finally {
      setDetailLoading(false);
    }
  };

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder((o) => (o === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortOrder('asc');
    }
    setPage(1);
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setCreateBusy(true);
    setCreateErr(null);
    try {
      const created = await api.createUser(createForm);
      setCreateOpen(false);
      setCreateForm({ username: '', display_name: '', email: '', role: 'retention_manager', password: '' });
      showToast(`Created account '${created.username}' (${created.role}).`);
      loadUsers();
    } catch (err) {
      setCreateErr(err.message || 'Unable to create user.');
    } finally {
      setCreateBusy(false);
    }
  };

  const handleUpdateUser = async (e) => {
    e.preventDefault();
    if (!selectedUserId) return;
    setDrawerBusy(true);
    setDrawerErr(null);
    try {
      await api.updateUser(selectedUserId, editForm);
      showToast('User profile and role updated.');
      await openUserDetail(selectedUserId);
      loadUsers();
    } catch (err) {
      setDrawerErr(err.message || 'Update failed.');
    } finally {
      setDrawerBusy(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    if (!selectedUserId) return;
    setDrawerBusy(true);
    setDrawerErr(null);
    try {
      const res = await api.resetUserPassword(selectedUserId, resetPwForm);
      setResetPwForm({ new_password: '', confirm_password: '' });
      showToast(res.message || 'Password reset and prior sessions revoked.');
      await openUserDetail(selectedUserId);
    } catch (err) {
      setDrawerErr(err.message || 'Password reset failed.');
    } finally {
      setDrawerBusy(false);
    }
  };

  const executeToggleStatus = async () => {
    if (!confirmToggleUser) return;
    setDrawerBusy(true);
    setDrawerErr(null);
    try {
      const targetActive = !confirmToggleUser.is_active;
      await api.updateUserStatus(confirmToggleUser.user_id, targetActive);
      showToast(
        `${confirmToggleUser.username} ${targetActive ? 'activated' : 'deactivated (active sessions revoked)'}.`
      );
      setConfirmToggleUser(null);
      if (selectedUserId === confirmToggleUser.user_id) {
        await openUserDetail(selectedUserId);
      }
      loadUsers();
    } catch (err) {
      setDrawerErr(err.message || 'Status update rejected.');
      setConfirmToggleUser(null);
    } finally {
      setDrawerBusy(false);
    }
  };

  if (!isAdmin) {
    return (
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-6 text-amber-950 space-y-2">
        <h2 className="text-base font-extrabold flex items-center gap-2">
          <Shield size={18} className="text-amber-600" /> Administrator Privileges Required
        </h2>
        <p className="text-xs leading-relaxed">
          User Management and role administration endpoints are strictly restricted to <strong>admin</strong> accounts on the backend.
          Your current role (<span className="font-mono">{currentUser?.role}</span>) may update your personal profile and password under Settings.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 bg-[#0F172A] text-white px-4 py-3 rounded-xl shadow-lg border border-blue-500/40 text-xs font-semibold flex items-center gap-2">
          <CheckCircle2 size={15} className="text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded bg-blue-100 text-[#1E3A8A] text-[10px] font-bold uppercase tracking-wider">
              Administration
            </span>
            <span className="text-xs text-slate-400">· Phase 8 Identity & Access Governance</span>
          </div>
          <h1 className="text-2xl font-extrabold text-[#0F172A] tracking-tight">User Management</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Administer RetentionPilot AI accounts, role assignments, account status, and credential resets.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setSubTab('directory')}
            className={`px-3 py-2 rounded-lg text-xs font-semibold border ${
              subTab === 'directory' ? 'bg-[#0F172A] text-white border-[#0F172A]' : 'bg-white text-slate-700 border-slate-200'
            }`}
          >
            User Directory
          </button>
          <button
            type="button"
            onClick={() => setSubTab('roles')}
            className={`px-3 py-2 rounded-lg text-xs font-semibold border ${
              subTab === 'roles' ? 'bg-[#0F172A] text-white border-[#0F172A]' : 'bg-white text-slate-700 border-slate-200'
            }`}
          >
            Role & Permissions Matrix
          </button>
          <button
            type="button"
            onClick={() => { setCreateErr(null); setCreateOpen(true); }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white text-xs font-semibold shadow-xs"
          >
            <UserPlus size={14} /> Create User
          </button>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <p className="text-[10px] font-bold uppercase text-slate-500">Total Users</p>
          <p className="text-2xl font-extrabold text-[#0F172A] mt-1">{listData?.total ?? '—'}</p>
          <p className="text-[11px] text-slate-500 mt-0.5">Persistent DuckDB registry</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <p className="text-[10px] font-bold uppercase text-slate-500">Active Accounts</p>
          <p className="text-2xl font-extrabold text-emerald-700 mt-1">{listData?.active_count ?? '—'}</p>
          <p className="text-[11px] text-slate-500 mt-0.5">Eligible for login & task assignment</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <p className="text-[10px] font-bold uppercase text-slate-500">Administrators</p>
          <p className="text-2xl font-extrabold text-[#1E3A8A] mt-1">{listData?.admin_count ?? '—'}</p>
          <p className="text-[11px] text-slate-500 mt-0.5">Last-admin lockout guarded</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <p className="text-[10px] font-bold uppercase text-slate-500">Retention Managers</p>
          <p className="text-2xl font-extrabold text-blue-600 mt-1">{listData?.retention_manager_count ?? '—'}</p>
          <p className="text-[11px] text-slate-500 mt-0.5">Analytics & task operators</p>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-xs text-red-800 flex items-center justify-between">
          <span className="inline-flex items-center gap-2"><AlertCircle size={15} /> {error}</span>
          <button type="button" onClick={loadUsers} className="px-3 py-1 bg-red-600 text-white rounded font-semibold">Retry</button>
        </div>
      )}

      {subTab === 'roles' ? (
        <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200">
            <h2 className="text-sm font-bold text-slate-900">Canonical Role Capability Matrix (Backend Enforced)</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Every API router verifies JWT signature, token version, account active status, and role permissions on the server.
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="bg-[#0F172A] text-slate-200">
                <tr>
                  <th className="px-4 py-3 font-bold uppercase text-[10px]">Platform Capability</th>
                  <th className="px-4 py-3 font-bold uppercase text-[10px] text-center">admin</th>
                  <th className="px-4 py-3 font-bold uppercase text-[10px] text-center">retention_manager</th>
                  <th className="px-4 py-3 font-bold uppercase text-[10px] text-center">Server Guard</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {roleMatrix.map((row) => (
                  <tr key={row.capability} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-medium text-slate-800">{row.capability}</td>
                    <td className="px-4 py-2.5 text-center">
                      {row.admin ? <CheckCircle2 size={15} className="inline text-emerald-600" /> : <XCircle size={15} className="inline text-slate-300" />}
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      {row.retention_manager ? <CheckCircle2 size={15} className="inline text-emerald-600" /> : <XCircle size={15} className="inline text-red-400" />}
                    </td>
                    <td className="px-4 py-2.5 text-center text-[10px] font-mono text-slate-500">require_role()</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <>
          {/* Filter Bar */}
          <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="relative flex-1 max-w-md">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search User ID, username, full name, email..."
                className="w-full pl-8 pr-3 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-xs"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <select
                value={roleFilter}
                onChange={(e) => { setRoleFilter(e.target.value); setPage(1); }}
                aria-label="Filter by role"
                className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
              >
                <option value="All">All Roles</option>
                <option value="admin">admin</option>
                <option value="retention_manager">retention_manager</option>
              </select>

              <select
                value={statusFilter}
                onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
                aria-label="Filter by account status"
                className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
              >
                <option value="All">All Statuses</option>
                <option value="active">Active Only</option>
                <option value="inactive">Inactive Only</option>
              </select>

              <button
                type="button"
                onClick={() => { setSearchInput(''); setRoleFilter('All'); setStatusFilter('All'); setPage(1); }}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 font-semibold text-slate-700"
              >
                <RefreshCw size={12} /> Reset
              </button>
            </div>
          </section>

          {/* Users Table */}
          <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
            {loading && !listData ? (
              <div className="py-16 flex flex-col items-center justify-center text-slate-500">
                <Loader2 size={26} className="animate-spin text-blue-600 mb-2" />
                <p className="text-xs">Loading User Directory...</p>
              </div>
            ) : (listData?.items?.length ?? 0) === 0 ? (
              <div className="py-14 text-center text-xs text-slate-500">
                <UserCog size={28} className="mx-auto text-slate-400 mb-2" />
                No matching user accounts found.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-[11px]">
                  <thead className="bg-[#0F172A]">
                    <tr>
                      <SortHeader label="User ID" field="user_id" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <SortHeader label="Full Name" field="display_name" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <SortHeader label="Username" field="username" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <SortHeader label="Email" field="email" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <SortHeader label="Role" field="role" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <SortHeader label="Status" field="is_active" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <SortHeader label="Created" field="created_at" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <SortHeader label="Last Login" field="last_login_at" sortBy={sortBy} sortOrder={sortOrder} onSort={handleSort} />
                      <th className="px-1.5 py-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-300 text-center whitespace-nowrap">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {listData.items.map((u) => (
                      <tr key={u.user_id} onClick={() => openUserDetail(u.user_id)} className="hover:bg-blue-50/40 cursor-pointer">
                        <td className="px-1.5 py-2 font-mono font-bold text-slate-900 whitespace-nowrap">{u.user_id}</td>
                        <td className="px-1.5 py-2 font-semibold text-slate-900 max-w-[135px] truncate" title={u.display_name}>{u.display_name}</td>
                        <td className="px-1.5 py-2 font-mono text-slate-700 max-w-[125px] truncate" title={u.username}>{u.username}</td>
                        <td className="px-1.5 py-2 text-slate-600 max-w-[165px] truncate" title={u.email}>{u.email}</td>
                        <td className="px-1.5 py-2 whitespace-nowrap"><RoleBadge role={u.role} /></td>
                        <td className="px-1.5 py-2 whitespace-nowrap"><StatusBadge active={u.is_active} /></td>
                        <td className="px-1.5 py-2 font-mono text-[10px] text-slate-500 whitespace-nowrap">{u.created_at?.slice(0, 10) || '—'}</td>
                        <td className="px-1.5 py-2 font-mono text-[10px] text-slate-500 whitespace-nowrap">{u.last_login_at?.slice(0, 16) || 'Never'}</td>
                        <td className="px-1.5 py-2 text-center whitespace-nowrap">
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={(e) => { e.stopPropagation(); openUserDetail(u.user_id); }}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded bg-blue-50 hover:bg-blue-600 text-blue-700 hover:text-white text-[11px] font-semibold"
                            >
                              <Eye size={12} /> Manage
                            </button>
                            <button
                              type="button"
                              disabled={u.username === currentUser?.username && u.is_active}
                              onClick={(e) => { e.stopPropagation(); setDrawerErr(null); setConfirmToggleUser(u); }}
                              className={`px-2 py-1 rounded text-[11px] font-semibold disabled:opacity-40 ${
                                u.is_active
                                  ? 'bg-red-50 hover:bg-red-600 text-red-700 hover:text-white'
                                  : 'bg-emerald-50 hover:bg-emerald-600 text-emerald-700 hover:text-white'
                              }`}
                            >
                              {u.is_active ? 'Deactivate' : 'Activate'}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {listData && listData.total > 0 && (
              <div className="px-5 py-3 border-t border-slate-200 bg-slate-50/60 flex items-center justify-between text-xs text-slate-600">
                <span>Page <strong>{listData.page}</strong> of <strong>{listData.total_pages}</strong> ({listData.total} users)</span>
                <div className="flex items-center gap-1.5">
                  <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40 inline-flex items-center gap-1">
                    <ChevronLeft size={13} /> Prev
                  </button>
                  <button type="button" disabled={page >= listData.total_pages} onClick={() => setPage((p) => p + 1)} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40 inline-flex items-center gap-1">
                    Next <ChevronRight size={13} />
                  </button>
                </div>
              </div>
            )}
          </section>
        </>
      )}

      {/* Create User Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="bg-white rounded-xl border border-slate-200 shadow-2xl w-full max-w-md overflow-hidden">
            <div className="px-5 py-4 bg-[#0F172A] text-white flex items-center justify-between">
              <div className="flex items-center gap-2">
                <UserPlus size={17} className="text-blue-300" />
                <h2 className="text-sm font-bold">Create Platform User</h2>
              </div>
              <button type="button" onClick={() => setCreateOpen(false)} aria-label="Close create user modal" className="text-slate-300 hover:text-white">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCreateUser} className="p-5 space-y-3.5 text-xs">
              {createErr && (
                <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-red-700 font-medium">{createErr}</div>
              )}
              <div>
                <label className="block font-bold text-slate-700 mb-1">Full Name *</label>
                <input
                  type="text"
                  required
                  value={createForm.display_name}
                  onChange={(e) => setCreateForm((f) => ({ ...f, display_name: e.target.value }))}
                  placeholder="e.g., Priya Nair"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Username *</label>
                <input
                  type="text"
                  required
                  value={createForm.username}
                  onChange={(e) => setCreateForm((f) => ({ ...f, username: e.target.value }))}
                  placeholder="e.g., priya.nair"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg font-mono"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Email *</label>
                <input
                  type="email"
                  required
                  value={createForm.email}
                  onChange={(e) => setCreateForm((f) => ({ ...f, email: e.target.value }))}
                  placeholder="priya.nair@company.com"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Role *</label>
                <select
                  value={createForm.role}
                  onChange={(e) => setCreateForm((f) => ({ ...f, role: e.target.value }))}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg bg-white"
                >
                  <option value="retention_manager">retention_manager (Analytics & Retention Ops)</option>
                  <option value="admin">admin (Full System & User Admin)</option>
                </select>
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Initial Password *</label>
                <input
                  type="password"
                  required
                  value={createForm.password}
                  onChange={(e) => setCreateForm((f) => ({ ...f, password: e.target.value }))}
                  placeholder="Min 8 chars, upper, lower, digit"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                />
              </div>
              <div className="pt-2 flex justify-end gap-2">
                <button type="button" onClick={() => setCreateOpen(false)} className="px-3.5 py-2 rounded-lg border border-slate-200 font-semibold text-slate-600">Cancel</button>
                <button type="submit" disabled={createBusy} className="px-4 py-2 rounded-lg bg-[#1E3A8A] text-white font-semibold disabled:opacity-50">
                  {createBusy ? 'Creating...' : 'Create User'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* User Detail & Admin Actions Drawer */}
      {selectedUserId && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/50 backdrop-blur-[1px]" role="dialog" aria-modal="true">
          <div className="fixed inset-0" onClick={() => setSelectedUserId(null)} />
          <aside className="relative w-full max-w-xl bg-[#F8FAFC] h-full shadow-2xl border-l border-slate-200 flex flex-col overflow-hidden">
            <div className="px-6 py-4 bg-[#0F172A] text-white flex items-center justify-between">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-blue-300">Identity & Access Dossier</p>
                <h2 className="text-base font-extrabold">{detail?.user?.display_name || selectedUserId}</h2>
              </div>
              <button type="button" onClick={() => setSelectedUserId(null)} aria-label="Close user drawer" className="p-1.5 rounded hover:bg-white/10">
                <X size={19} />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-5 text-xs">
              {drawerErr && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 font-medium">{drawerErr}</div>
              )}

              {detailLoading ? (
                <div className="py-16 flex flex-col items-center text-slate-500">
                  <Loader2 size={24} className="animate-spin text-blue-600 mb-2" />
                  Loading account profile...
                </div>
              ) : detail && (
                <>
                  {/* Status & Operational Snapshot */}
                  <div className="bg-white rounded-xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-slate-800">{detail.user.user_id}</span>
                        <RoleBadge role={detail.user.role} />
                        <StatusBadge active={detail.user.is_active} />
                      </div>
                      <p className="text-[11px] text-slate-500">
                        Retention tasks assigned: <strong>{detail.assigned_tasks_total}</strong> ({detail.assigned_tasks_open} open) · Last login: <strong>{detail.user.last_login_at || 'Never'}</strong>
                      </p>
                    </div>
                    <button
                      type="button"
                      disabled={detail.user.username === currentUser?.username && detail.user.is_active}
                      onClick={() => setConfirmToggleUser(detail.user)}
                      className={`px-3 py-1.5 rounded-lg font-semibold disabled:opacity-40 ${
                        detail.user.is_active ? 'bg-red-50 text-red-700 border border-red-200' : 'bg-emerald-600 text-white'
                      }`}
                    >
                      {detail.user.is_active ? 'Deactivate User' : 'Activate User'}
                    </button>
                  </div>

                  {/* Update Profile & Role */}
                  <form onSubmit={handleUpdateUser} className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
                    <h3 className="font-bold uppercase tracking-wider text-slate-800 text-[11px]">Account Profile & Role</h3>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block font-semibold text-slate-600 mb-1">Full Name</label>
                        <input
                          type="text"
                          required
                          value={editForm.display_name}
                          onChange={(e) => setEditForm((f) => ({ ...f, display_name: e.target.value }))}
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg"
                        />
                      </div>
                      <div>
                        <label className="block font-semibold text-slate-600 mb-1">Email</label>
                        <input
                          type="email"
                          required
                          value={editForm.email}
                          onChange={(e) => setEditForm((f) => ({ ...f, email: e.target.value }))}
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="block font-semibold text-slate-600 mb-1">Assigned Role</label>
                      <select
                        value={editForm.role}
                        onChange={(e) => setEditForm((f) => ({ ...f, role: e.target.value }))}
                        className="w-full px-3 py-1.5 border border-slate-200 rounded-lg bg-white"
                      >
                        <option value="retention_manager">retention_manager</option>
                        <option value="admin">admin</option>
                      </select>
                    </div>
                    <button type="submit" disabled={drawerBusy} className="px-4 py-2 rounded-lg bg-[#1E3A8A] text-white font-semibold disabled:opacity-50">
                      Save Account Changes
                    </button>
                  </form>

                  {/* Admin Password Reset */}
                  <form onSubmit={handleResetPassword} className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
                    <h3 className="font-bold uppercase tracking-wider text-slate-800 text-[11px] flex items-center gap-1.5">
                      <KeyRound size={13} className="text-amber-600" /> Admin Password Reset (Revokes Active Sessions)
                    </h3>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <input
                        type="password"
                        required
                        placeholder="New password"
                        value={resetPwForm.new_password}
                        onChange={(e) => setResetPwForm((f) => ({ ...f, new_password: e.target.value }))}
                        className="px-3 py-1.5 border border-slate-200 rounded-lg"
                      />
                      <input
                        type="password"
                        required
                        placeholder="Confirm password"
                        value={resetPwForm.confirm_password}
                        onChange={(e) => setResetPwForm((f) => ({ ...f, confirm_password: e.target.value }))}
                        className="px-3 py-1.5 border border-slate-200 rounded-lg"
                      />
                    </div>
                    <button type="submit" disabled={drawerBusy} className="px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold disabled:opacity-50">
                      Reset Password & Invalidate Tokens
                    </button>
                  </form>

                  {/* Recent Security Audit Events */}
                  <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
                    <h3 className="font-bold uppercase tracking-wider text-slate-800 text-[11px]">Recent Security Audit Events</h3>
                    {detail.recent_audit_events.length === 0 ? (
                      <p className="text-slate-400">No security audit events recorded for this user yet.</p>
                    ) : (
                      <div className="space-y-1.5">
                        {detail.recent_audit_events.map((ev) => (
                          <div key={ev.audit_id} className="p-2 rounded bg-slate-50 border border-slate-100 flex items-center justify-between">
                            <div>
                              <span className="font-bold text-slate-800">{ev.action}</span>
                              <span className="text-slate-500 ml-2">by {ev.actor_username}</span>
                            </div>
                            <span className="font-mono text-[10px] text-slate-400">{ev.created_at}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          </aside>
        </div>
      )}

      {/* Confirmation Dialog for Activate / Deactivate */}
      {confirmToggleUser && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/60 p-4" role="dialog" aria-modal="true">
          <div className="bg-white rounded-xl border border-slate-200 shadow-2xl max-w-sm w-full p-5 space-y-4 text-xs">
            <h3 className="text-sm font-extrabold text-slate-900">
              {confirmToggleUser.is_active ? 'Confirm User Deactivation' : 'Confirm User Activation'}
            </h3>
            <p className="text-slate-600 leading-relaxed">
              {confirmToggleUser.is_active
                ? `Deactivating '${confirmToggleUser.username}' will immediately block logins, remove them from active Retention Task assignment lists, and invalidate all active JWT tokens.`
                : `Reactivating '${confirmToggleUser.username}' will restore platform access under role '${confirmToggleUser.role}'.`}
            </p>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setConfirmToggleUser(null)} className="px-3 py-1.5 rounded-lg border border-slate-200 font-semibold">Cancel</button>
              <button
                type="button"
                onClick={executeToggleStatus}
                disabled={drawerBusy}
                className={`px-4 py-1.5 rounded-lg text-white font-semibold ${
                  confirmToggleUser.is_active ? 'bg-red-600 hover:bg-red-700' : 'bg-emerald-600 hover:bg-emerald-700'
                }`}
              >
                {confirmToggleUser.is_active ? 'Confirm Deactivate' : 'Confirm Activate'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
