import React from 'react';

export const Badge = ({ children, variant = 'neutral', className = '' }) => {
  const variants = {
    positive: 'bg-emerald-500/10 text-status-positive border-emerald-500/25',
    negative: 'bg-red-500/10 text-status-negative border-red-500/25',
    warning: 'bg-amber-500/10 text-status-warning border-amber-500/25',
    info: 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/25',
    neutral: 'bg-bg-elevated text-text-secondary border-border-subtle',
    accent: 'bg-emerald-500/10 text-accent-primary border-emerald-500/25',
  };

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-sm text-xs font-medium border ${variants[variant] || variants.neutral} ${className}`}
    >
      {children}
    </span>
  );
};
