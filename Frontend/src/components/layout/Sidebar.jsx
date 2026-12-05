import React from 'react';
import { NavLink } from 'react-router-dom';
import { useNotifications } from '../../contexts/NotificationContext';
import { getNavGroups } from './navConfig';

export const Sidebar = ({ onClose }) => {
  const { unreadCount } = useNotifications();
  const allItems = getNavGroups(unreadCount).flatMap((g) => g.items);
  const secondaryPaths = new Set(['/notifications', '/settings']);
  const primaryItems = allItems.filter((item) => !secondaryPaths.has(item.path));
  const secondaryItems = allItems.filter((item) => secondaryPaths.has(item.path));

  const renderItem = (item) => {
    const Icon = item.icon;
    return (
      <NavLink
        key={item.path}
        to={item.path}
        end={item.path === '/'}
        onClick={onClose}
        className={({ isActive }) =>
          `flex items-center justify-between px-3 py-2 rounded-lg text-[13px] font-medium transition-colors ${
            isActive
              ? 'bg-accent-primary/10 text-accent-primary font-semibold'
              : 'text-text-secondary hover:text-text-primary hover:bg-bg-elevated'
          }`
        }
      >
        <div className="flex items-center gap-2.5">
          <Icon className="w-4 h-4 shrink-0" />
          <span>{item.label}</span>
        </div>
        {item.badge > 0 && (
          <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-status-negative text-white font-bold">
            {item.badge}
          </span>
        )}
      </NavLink>
    );
  };

  return (
    <aside className="w-60 h-full bg-bg-surface border-r border-border-subtle flex flex-col shrink-0 select-none">
      {/* Brand Header */}
      <NavLink
        to="/"
        onClick={onClose}
        className="h-16 flex items-center px-6 gap-2.5 shrink-0 hover:opacity-90 transition-opacity"
      >
        <div className="w-8 h-8 rounded-lg bg-accent-primary flex items-center justify-center text-white font-bold text-sm shadow-xs">
          FP
        </div>
        <span className="font-bold text-[15px] tracking-tight text-text-primary">
          FINPULSE
        </span>
      </NavLink>

      {/* Navigation Items */}
      <nav className="flex-1 flex flex-col overflow-y-auto px-3 pb-4">
        <div className="space-y-1">
          {primaryItems.map(renderItem)}
        </div>
        <div className="mt-auto pt-6 space-y-1">
          {secondaryItems.map(renderItem)}
        </div>
      </nav>
    </aside>
  );
};
