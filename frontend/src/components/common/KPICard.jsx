import React from 'react';

export default function KPICard({
  title,
  value,
  subtext,
  color = '#1E3A8A', // default royal blue
  accentBg,
  icon: Icon,
  badgeText,
  badgeColor,
  onClick
}) {
  return (
    <div 
      onClick={onClick}
      className={`bg-white rounded-xl border border-slate-200 p-5 shadow-xs hover:shadow-sm transition-all duration-200 relative overflow-hidden flex flex-col justify-between ${onClick ? 'cursor-pointer' : ''}`}
    >
      {/* Top Accent Strip */}
      <div 
        className="absolute top-0 left-0 right-0 h-1" 
        style={{ backgroundColor: color }} 
      />

      <div className="flex items-start justify-between">
        <div>
          <p className="text-[11px] font-bold tracking-wider text-slate-500 uppercase">{title}</p>
          <div className="mt-2 flex items-baseline gap-2">
            <span 
              className="text-2xl font-black tracking-tight"
              style={{ color }}
            >
              {value}
            </span>
            {badgeText && (
              <span 
                className="text-[11px] font-semibold px-2 py-0.5 rounded-full"
                style={{ 
                  backgroundColor: badgeColor ? `${badgeColor}15` : '#F1F5F9',
                  color: badgeColor || '#475569' 
                }}
              >
                {badgeText}
              </span>
            )}
          </div>
        </div>

        {Icon && (
          <div 
            className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
            style={{ 
              backgroundColor: accentBg || `${color}12`, 
              color 
            }}
          >
            <Icon size={20} strokeWidth={2.2} />
          </div>
        )}
      </div>

      {subtext && (
        <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span>{subtext}</span>
        </div>
      )}
    </div>
  );
}
