import React from 'react';
import { Calendar, Users, Database, ShieldCheck, Activity } from 'lucide-react';

export default function Header({ backendConnected = true, cohortCount = 1918 }) {
  return (
    <header className="bg-[#0F172A] text-white px-6 py-4 border-b border-slate-800 shadow-md">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        {/* Title & Description */}
        <div>
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center font-bold text-white shadow-xs">
              AI
            </div>
            <h1 className="text-lg md:text-xl font-bold tracking-tight text-white m-0">
              SaaS Customer Churn & Retention Intelligence
            </h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Customer Churn & Lifetime Value Prediction using Gradient Boosting with Explainable AI
          </p>
        </div>

        {/* Snapshot Badges & System Health */}
        <div className="flex flex-wrap items-center gap-3">
          {/* Snapshot Date Badge */}
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 text-xs">
            <Calendar size={13} className="text-sky-400" />
            <span className="text-slate-400">Snapshot:</span>
            <span className="font-semibold text-sky-300">30 Sep 2025</span>
          </div>

          {/* Active Cohort Badge */}
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 text-xs">
            <Users size={13} className="text-emerald-400" />
            <span className="text-slate-400">Active Cohort:</span>
            <span className="font-semibold text-emerald-300">
              {typeof cohortCount === 'number' ? cohortCount.toLocaleString() : '1,918'} Accounts
            </span>
          </div>

          {/* Backend Status Indicator */}
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 text-xs">
            <span className={`w-2 h-2 rounded-full ${backendConnected ? 'bg-emerald-400 animate-pulse' : 'bg-red-400'}`} />
            <span className="text-slate-300 font-medium">
              {backendConnected ? 'FastAPI Online' : 'Backend Offline'}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
