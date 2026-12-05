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
    <aside className="w-60 h-screen bg-bg-surface border-r border-border-subtle flex flex-col shrink-0 select-none">
      {/* Brand Header */}
      <div className="h-14 flex items-center px-5 border-b border-border-subtle gap-2.5">
        <div className="w-7 h-7 rounded bg-accent-primary flex items-center justify-center text-white font-bold text-sm shadow-xs">
          FP
        </div>
        <div>
          <span className="font-semibold text-sm tracking-tight text-text-primary">
            FINPULSE
          </span>
        </div>
      </div>

      {/* Navigation Items */}
      <nav className="flex-1 overflow-y-auto px-3 py-3">
        <div className="space-y-0.5">
          {primaryItems.map(renderItem)}
        </div>
        <div className="mt-3 pt-3 border-t border-border-subtle space-y-0.5">
          {secondaryItems.map(renderItem)}
        </div>
      </nav>
    </aside>
  );
};
