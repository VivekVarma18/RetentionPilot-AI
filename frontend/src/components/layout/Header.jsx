/**
 * Top application header for RetentionPilot AI.
 * Shows branding, snapshot info, backend status, and authenticated user profile.
 */
import React, { useState, useRef, useEffect } from 'react';
import { Calendar, Users, TrendingDown, ChevronDown, LogOut, User, Shield } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export default function Header({ backendConnected = true, cohortCount = 1918 }) {
  const { user, logout, isAdmin } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  // Close dropdown on outside click
  useEffect(() => {
    function handler(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const roleLabel = isAdmin ? 'Administrator' : 'Retention Manager';
  const initials  = user?.display_name
    ? user.display_name.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase()
    : 'RP';

  return (
    <header className="bg-[#0F172A] text-white px-4 md:px-6 py-3 border-b border-slate-800 shadow-md shrink-0">
      <div className="flex items-center justify-between gap-4">
        {/* Brand */}
        <div className="flex items-center gap-3 pl-10 lg:pl-0">
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center shadow-sm shrink-0">
            <TrendingDown size={16} className="text-white" />
          </div>
          <div className="hidden sm:block">
            <h1 className="text-sm font-bold tracking-tight text-white leading-tight">
              RetentionPilot AI
            </h1>
            <p className="text-[10px] text-slate-400 leading-tight">
              Predict Churn. Understand Risk. Improve Retention.
            </p>
          </div>
        </div>

        {/* Right badges + user */}
        <div className="flex items-center gap-2">
          {/* Snapshot */}
          <div className="hidden md:flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 text-xs">
            <Calendar size={12} className="text-sky-400" />
            <span className="text-slate-400">Snapshot:</span>
            <span className="font-semibold text-sky-300">30 Sep 2025</span>
          </div>

          {/* Cohort */}
          <div className="hidden md:flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 text-xs">
            <Users size={12} className="text-emerald-400" />
            <span className="font-semibold text-emerald-300">
              {typeof cohortCount === 'number' ? cohortCount.toLocaleString() : '1,918'} Accounts
            </span>
          </div>

          {/* Backend status */}
          <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 text-xs">
            <span className={`w-1.5 h-1.5 rounded-full ${backendConnected ? 'bg-emerald-400 animate-pulse' : 'bg-red-400'}`} />
            <span className="text-slate-300 font-medium hidden sm:inline">
              {backendConnected ? 'API Online' : 'API Offline'}
            </span>
          </div>

          {/* User profile dropdown */}
          {user && (
            <div className="relative" ref={menuRef}>
              <button
                onClick={() => setMenuOpen(v => !v)}
                className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 hover:bg-slate-700/80 transition-colors text-xs"
              >
                <div className="w-6 h-6 rounded-full bg-blue-600 flex items-center justify-center text-white font-bold text-[10px]">
                  {initials}
                </div>
                <div className="hidden sm:block text-left">
                  <div className="text-white font-semibold text-[11px] leading-tight">{user.display_name}</div>
                  <div className="text-slate-400 text-[9px] leading-tight">{roleLabel}</div>
                </div>
                <ChevronDown size={12} className={`text-slate-400 transition-transform ${menuOpen ? 'rotate-180' : ''}`} />
              </button>

              {menuOpen && (
                <div className="absolute right-0 top-full mt-2 w-52 bg-white rounded-xl shadow-xl border border-slate-200 overflow-hidden z-50">
                  <div className="px-4 py-3 border-b border-slate-100">
                    <div className="text-xs font-bold text-slate-900">{user.display_name}</div>
                    <div className="text-[11px] text-slate-500 mt-0.5">{user.username}</div>
                    <div className="mt-1.5 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 text-[10px] font-semibold">
                      <Shield size={10} />
                      {roleLabel}
                    </div>
                  </div>
                  <button
                    onClick={() => { setMenuOpen(false); logout(); }}
                    className="w-full flex items-center gap-2.5 px-4 py-3 text-xs text-red-600 hover:bg-red-50 transition-colors"
                  >
                    <LogOut size={14} />
                    Sign out
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
