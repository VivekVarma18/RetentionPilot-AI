import React, { useCallback, useEffect, useState } from 'react';
import {
  User,
  Settings,
  ShieldCheck,
  Database,
  Bell,
  FileSearch,
  KeyRound,
  Save,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

import api from '../services/api';
import { useAuth } from '../context/useAuth';

export default function SettingsUsers() {
  const { user, isAdmin, refreshSession } = useAuth();
  const [activeSection, setActiveSection] = useState('profile'); // profile | general | security | audit

  const [me, setMe] = useState(null);
  const [profileForm, setProfileForm] = useState({ display_name: '', email: '' });
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '', confirm_password: '' });

  const [settingsResp, setSettingsResp] = useState(null);
  const [settingsForm, setSettingsForm] = useState(null);

  const [auditData, setAuditData] = useState(null);
  const [auditActionFilter, setAuditActionFilter] = useState('All');
  const [auditActorFilter, setAuditActorFilter] = useState('');
  const [auditPage, setAuditPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const loadSettingsHub = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [meRes, setRes] = await Promise.all([api.getMe(), api.getSettings()]);
      setMe(meRes);
      setProfileForm({ display_name: meRes.display_name, email: meRes.email });
      setSettingsResp(setRes);
      setSettingsForm(setRes.settings);
    } catch (err) {
      setError(err.message || 'Failed to load settings.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadSettingsHub();
    });
    return () => { active = false; };
  }, [loadSettingsHub]);

  const loadAuditLogs = useCallback(async () => {
    if (!isAdmin || activeSection !== 'audit') return;
    try {
      const logs = await api.getAuditLogs({
        action: auditActionFilter,
        actor: auditActorFilter,
        page: auditPage,
        page_size: 15,
      });
      setAuditData(logs);
    } catch (err) {
      setError(err.message || 'Failed to load security audit logs.');
    }
  }, [isAdmin, activeSection, auditActionFilter, auditActorFilter, auditPage]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) loadAuditLogs();
    });
    return () => { active = false; };
  }, [loadAuditLogs]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updateOwnProfile(profileForm);
      setMe((m) => ({ ...m, ...updated }));
      refreshSession({ display_name: updated.display_name });
      showToast('Profile details updated.');
    } catch (err) {
      setError(err.message || 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const res = await api.changeOwnPassword(pwForm);
      if (res.access_token) {
        refreshSession({}, res.access_token);
      }
      setPwForm({ current_password: '', new_password: '', confirm_password: '' });
      showToast(res.message || 'Password updated cleanly.');
    } catch (err) {
      setError(err.message || 'Failed to change password.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    if (!isAdmin || !settingsForm) return;
    setSaving(true);
    setError(null);
    try {
      const res = await api.updateSettings(settingsForm);
      setSettingsResp(res);
      setSettingsForm(res.settings);
      showToast('Application settings persisted to operational storage.');
    } catch (err) {
      setError(err.message || 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const sections = [
    { id: 'profile', label: 'My Profile & Password', icon: User },
    { id: 'general', label: 'General & Data Settings', icon: Settings },
    { id: 'security', label: 'Security Policy', icon: ShieldCheck },
    ...(isAdmin ? [{ id: 'audit', label: 'Security Audit Log', icon: FileSearch }] : []),
  ];

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 bg-[#0F172A] text-white px-4 py-3 rounded-xl shadow-lg border border-emerald-500/40 text-xs font-semibold flex items-center gap-2">
          <CheckCircle2 size={15} className="text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Header */}
      <div>
        <div className="flex items-center gap-2 mb-1">
          <span className="px-2 py-0.5 rounded bg-blue-100 text-[#1E3A8A] text-[10px] font-bold uppercase tracking-wider">
            Workspace Governance
          </span>
          <span className="text-xs text-slate-400">· Phase 8 Settings & Security</span>
        </div>
        <h1 className="text-2xl font-extrabold text-[#0F172A] tracking-tight">Settings & Account Preferences</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Manage personal credentials, persisted workspace preferences, import upload thresholds, and administrative security policies.
        </p>
      </div>

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-2">
        {sections.map((s) => {
          const Icon = s.icon;
          const active = activeSection === s.id;
          return (
            <button
              key={s.id}
              type="button"
              onClick={() => setActiveSection(s.id)}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold border transition-all ${
                active
                  ? 'bg-[#1E3A8A] text-white border-[#1E3A8A] shadow-xs'
                  : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon size={14} />
              <span>{s.label}</span>
            </button>
          );
        })}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-3.5 text-xs text-red-800 flex items-center gap-2">
          <AlertCircle size={15} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && !me ? (
        <div className="py-16 flex flex-col items-center text-slate-500">
          <Loader2 size={26} className="animate-spin text-blue-600 mb-2" />
          <p className="text-xs">Loading workspace configuration...</p>
        </div>
      ) : (
        <>
          {/* 1. Profile & Password */}
          {activeSection === 'profile' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
              <form onSubmit={handleSaveProfile} className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="border-b border-slate-100 pb-3 flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-bold text-slate-900">Account Profile</h2>
                    <p className="text-slate-500">Username & role are locked for referential integrity.</p>
                  </div>
                  <span className="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 font-mono text-[11px] font-bold">
                    {me?.role || user?.role}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">User ID</label>
                    <input type="text" disabled value={me?.user_id || ''} className="w-full px-3 py-2 bg-slate-100 border border-slate-200 rounded-lg font-mono text-slate-600" />
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">Username</label>
                    <input type="text" disabled value={me?.username || ''} className="w-full px-3 py-2 bg-slate-100 border border-slate-200 rounded-lg font-mono text-slate-600" />
                  </div>
                </div>

                <div>
                  <label className="block font-bold text-slate-700 mb-1">Full Name *</label>
                  <input
                    type="text"
                    required
                    value={profileForm.display_name}
                    onChange={(e) => setProfileForm((f) => ({ ...f, display_name: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Email Address *</label>
                  <input
                    type="email"
                    required
                    value={profileForm.email}
                    onChange={(e) => setProfileForm((f) => ({ ...f, email: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                  />
                </div>
                <button type="submit" disabled={saving} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white font-semibold disabled:opacity-50">
                  <Save size={14} /> Update Profile
                </button>
              </form>

              <form onSubmit={handleChangePassword} className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="border-b border-slate-100 pb-3">
                  <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                    <KeyRound size={15} className="text-amber-600" /> Change Password
                  </h2>
                  <p className="text-slate-500">
                    Policy: minimum {settingsForm?.min_password_length ?? 8} characters
                    {settingsForm?.require_strong_password ? ', requiring uppercase, lowercase, and digit.' : '.'}
                  </p>
                </div>

                <div>
                  <label className="block font-bold text-slate-700 mb-1">Current Password *</label>
                  <input
                    type="password"
                    required
                    value={pwForm.current_password}
                    onChange={(e) => setPwForm((f) => ({ ...f, current_password: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">New Password *</label>
                  <input
                    type="password"
                    required
                    value={pwForm.new_password}
                    onChange={(e) => setPwForm((f) => ({ ...f, new_password: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Confirm New Password *</label>
                  <input
                    type="password"
                    required
                    value={pwForm.confirm_password}
                    onChange={(e) => setPwForm((f) => ({ ...f, confirm_password: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg"
                  />
                </div>
                <button type="submit" disabled={saving} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#0F172A] hover:bg-slate-800 text-white font-semibold disabled:opacity-50">
                  <KeyRound size={14} /> Change Password
                </button>
              </form>
            </div>
          )}

          {/* 2. General, Data & Notification Settings */}
          {activeSection === 'general' && settingsForm && (
            <form onSubmit={handleSaveSettings} className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-5 text-xs">
              <div className="border-b border-slate-100 pb-3 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">General, Data & Notification Configuration</h2>
                  <p className="text-slate-500">
                    {isAdmin
                      ? 'Persisted settings actively govern Data Import limits and UI metadata.'
                      : 'Read-only view — contact a System Administrator to alter global workspace settings.'}
                  </p>
                </div>
                {settingsResp?.updated_at && (
                  <span className="text-[11px] text-slate-400">
                    Last updated {settingsResp.updated_at} by {settingsResp.updated_by}
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Application Name</label>
                  <input
                    type="text"
                    disabled={!isAdmin}
                    value={settingsForm.app_name}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, app_name: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg disabled:bg-slate-100"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Application Tagline</label>
                  <input
                    type="text"
                    disabled={!isAdmin}
                    value={settingsForm.app_tagline}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, app_tagline: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg disabled:bg-slate-100"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Workspace Timezone</label>
                  <select
                    disabled={!isAdmin}
                    value={settingsForm.timezone}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, timezone: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg bg-white disabled:bg-slate-100"
                  >
                    <option value="UTC">UTC</option>
                    <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                    <option value="America/New_York">America/New_York (EST/EDT)</option>
                    <option value="Europe/London">Europe/London (GMT/BST)</option>
                  </select>
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Date Format</label>
                  <select
                    disabled={!isAdmin}
                    value={settingsForm.date_format}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, date_format: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg bg-white disabled:bg-slate-100"
                  >
                    <option value="YYYY-MM-DD">YYYY-MM-DD</option>
                    <option value="DD-MMM-YYYY">DD-MMM-YYYY</option>
                    <option value="MM/DD/YYYY">MM/DD/YYYY</option>
                  </select>
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Currency Display</label>
                  <select
                    disabled={!isAdmin}
                    value={settingsForm.currency_display}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, currency_display: e.target.value }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg bg-white disabled:bg-slate-100"
                  >
                    <option value="USD ($)">USD ($)</option>
                    <option value="EUR (€)">EUR (€)</option>
                    <option value="INR (₹)">INR (₹)</option>
                  </select>
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">
                    Data Import Max File Size Limit (MB, range 1–10)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={10}
                    disabled={!isAdmin}
                    value={settingsForm.max_import_file_mb}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, max_import_file_mb: Number(e.target.value) }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg disabled:bg-slate-100"
                  />
                </div>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                <p className="font-bold text-slate-800 flex items-center gap-1.5">
                  <Database size={14} className="text-blue-600" /> Supported Formats & Read-Only ML Lock
                </p>
                <p className="text-slate-600">{settingsResp?.supported_import_formats?.join(', ')}</p>
                <p className="text-slate-500">{settingsResp?.model_policy_note}</p>
              </div>

              <div className="p-4 rounded-xl bg-amber-50/70 border border-amber-200 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-amber-950 flex items-center gap-1.5">
                    <Bell size={14} className="text-amber-600" /> In-App Overdue Retention Task Warnings
                  </span>
                  <label className="inline-flex items-center gap-2 font-semibold text-amber-900">
                    <input
                      type="checkbox"
                      disabled={!isAdmin}
                      checked={Boolean(settingsForm.overdue_banner_enabled)}
                      onChange={(e) => setSettingsForm((s) => ({ ...s, overdue_banner_enabled: e.target.checked }))}
                    />
                    Enabled in Action Center
                  </label>
                </div>
                <p className="text-amber-900 text-[11px]">{settingsResp?.notification_channel_status}</p>
              </div>

              {isAdmin && (
                <button type="submit" disabled={saving} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white font-semibold disabled:opacity-50">
                  <Save size={14} /> Save Workspace Settings
                </button>
              )}
            </form>
          )}

          {/* 3. Security Policy */}
          {activeSection === 'security' && settingsForm && (
            <form onSubmit={handleSaveSettings} className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-5 text-xs">
              <div className="border-b border-slate-100 pb-3">
                <h2 className="text-sm font-bold text-slate-900">Authentication, Session & Password Policy</h2>
                <p className="text-slate-500">Enforced directly by FastAPI JWT issuance (`POST /api/auth/login`) and user password checks.</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">JWT Session Expiry (Minutes, 15–1440)</label>
                  <input
                    type="number"
                    min={15}
                    max={1440}
                    disabled={!isAdmin}
                    value={settingsForm.session_expire_minutes}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, session_expire_minutes: Number(e.target.value) }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg disabled:bg-slate-100"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Minimum Password Length (8–64)</label>
                  <input
                    type="number"
                    min={8}
                    max={64}
                    disabled={!isAdmin}
                    value={settingsForm.min_password_length}
                    onChange={(e) => setSettingsForm((s) => ({ ...s, min_password_length: Number(e.target.value) }))}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg disabled:bg-slate-100"
                  />
                </div>
                <div className="flex items-center pt-5">
                  <label className="inline-flex items-center gap-2 font-semibold text-slate-800">
                    <input
                      type="checkbox"
                      disabled={!isAdmin}
                      checked={Boolean(settingsForm.require_strong_password)}
                      onChange={(e) => setSettingsForm((s) => ({ ...s, require_strong_password: e.target.checked }))}
                    />
                    Require uppercase, lowercase &amp; digit
                  </label>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <p className="font-bold text-slate-700">Password Hashing</p>
                  <p className="text-slate-600 mt-0.5">Adaptive bcrypt salt (`bcrypt 5.0`)</p>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <p className="font-bold text-slate-700">Token Signing</p>
                  <p className="text-slate-600 mt-0.5">HS256 signed JWT + token_version revocation</p>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <p className="font-bold text-slate-700">Privilege Safeguards</p>
                  <p className="text-slate-600 mt-0.5">Last-admin &amp; self-lockout protection enabled</p>
                </div>
              </div>

              {isAdmin && (
                <button type="submit" disabled={saving} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#1E3A8A] hover:bg-blue-800 text-white font-semibold disabled:opacity-50">
                  <Save size={14} /> Update Security Policy
                </button>
              )}
            </form>
          )}

          {/* 4. Security Audit Log (Admin Only) */}
          {activeSection === 'audit' && isAdmin && (
            <section className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden text-xs">
              <div className="px-5 py-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">Administrative Security Audit Log</h2>
                  <p className="text-slate-500">Immutable record of user lifecycle, credential resets, and workspace setting changes (zero secret leakage).</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={auditActionFilter}
                    onChange={(e) => { setAuditActionFilter(e.target.value); setAuditPage(1); }}
                    className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium"
                  >
                    <option value="All">All Actions</option>
                    <option value="USER_CREATED">USER_CREATED</option>
                    <option value="USER_UPDATED">USER_UPDATED</option>
                    <option value="ROLE_CHANGED">ROLE_CHANGED</option>
                    <option value="USER_DEACTIVATED">USER_DEACTIVATED</option>
                    <option value="USER_ACTIVATED">USER_ACTIVATED</option>
                    <option value="PASSWORD_RESET">PASSWORD_RESET</option>
                    <option value="SELF_PASSWORD_CHANGED">SELF_PASSWORD_CHANGED</option>
                    <option value="SELF_PROFILE_UPDATED">SELF_PROFILE_UPDATED</option>
                    <option value="SETTINGS_UPDATED">SETTINGS_UPDATED</option>
                  </select>
                  <input
                    type="text"
                    value={auditActorFilter}
                    onChange={(e) => { setAuditActorFilter(e.target.value); setAuditPage(1); }}
                    placeholder="Filter actor or target..."
                    className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5"
                  />
                </div>
              </div>

              {!auditData || auditData.items.length === 0 ? (
                <div className="py-14 text-center text-slate-500">
                  No administrative audit log events match the active filter.
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead className="bg-[#0F172A] text-slate-200">
                        <tr>
                          <th className="px-3 py-2.5 text-[10px] font-bold uppercase">Timestamp</th>
                          <th className="px-3 py-2.5 text-[10px] font-bold uppercase">Actor</th>
                          <th className="px-3 py-2.5 text-[10px] font-bold uppercase">Action</th>
                          <th className="px-3 py-2.5 text-[10px] font-bold uppercase">Target</th>
                          <th className="px-3 py-2.5 text-[10px] font-bold uppercase">Metadata</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {auditData.items.map((ev) => (
                          <tr key={ev.audit_id} className="hover:bg-slate-50">
                            <td className="px-3 py-2 font-mono text-[11px] text-slate-500 whitespace-nowrap">{ev.created_at}</td>
                            <td className="px-3 py-2 font-semibold text-slate-800 whitespace-nowrap">
                              {ev.actor_username} <span className="text-[10px] text-slate-400">({ev.actor_role})</span>
                            </td>
                            <td className="px-3 py-2 whitespace-nowrap">
                              <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-800 border border-blue-200 font-mono text-[10px] font-bold">
                                {ev.action}
                              </span>
                            </td>
                            <td className="px-3 py-2 font-mono text-slate-700 whitespace-nowrap">{ev.target_type}:{ev.target_id}</td>
                            <td className="px-3 py-2 font-mono text-[11px] text-slate-600">{JSON.stringify(ev.metadata)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {auditData.total_pages > 1 && (
                    <div className="px-5 py-3 border-t border-slate-200 bg-slate-50/60 flex items-center justify-between">
                      <span>Page <strong>{auditData.page}</strong> of <strong>{auditData.total_pages}</strong></span>
                      <div className="flex gap-1.5">
                        <button type="button" disabled={auditPage <= 1} onClick={() => setAuditPage((p) => p - 1)} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40 inline-flex items-center gap-1">
                          <ChevronLeft size={13} /> Prev
                        </button>
                        <button type="button" disabled={auditPage >= auditData.total_pages} onClick={() => setAuditPage((p) => p + 1)} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40 inline-flex items-center gap-1">
                          Next <ChevronRight size={13} />
                        </button>
                      </div>
                    </div>
                  )}
                </>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}
