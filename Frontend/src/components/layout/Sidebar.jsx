import React, { useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { ShieldCheck, ArrowLeftRight } from 'lucide-react';
import { LogOut, ChevronsUpDown } from 'lucide-react';
import { useNotifications } from '../../contexts/NotificationContext';
import { useAuth } from '../../contexts/AuthContext';
import { getNavGroups, getAdminNavGroups } from './navConfig';

export const Sidebar = ({ onClose }) => {
  const { unreadCount } = useNotifications();
  const { user, logout } = useAuth();
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const isAdmin = user?.role === 'ADMIN';
  const location = useLocation();
  const inAdminPortal = isAdmin && location.pathname.startsWith('/admin');

  const navGroups = inAdminPortal ? getAdminNavGroups() : getNavGroups(unreadCount);

  const renderItem = (item) => {
    const Icon = item.icon;
    return (
      <NavLink
        key={item.path}
        to={item.path}
        end={item.path === '/' || item.path === '/admin'}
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
          <span className="px-1.5 py-0.5 leading-none rounded-full text-[10px] bg-status-negative text-white font-bold">
            {item.badge > 99 ? '99+' : item.badge}
          </span>
        )}
      </NavLink>
    );
  };

  return (
    <aside className="w-60 h-full bg-bg-surface border-r border-border-subtle flex flex-col shrink-0 select-none">
      {/* Brand Header */}
      <NavLink
        to={inAdminPortal ? '/admin' : '/'}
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
      <nav className="flex-1 overflow-y-auto px-3 pb-2 space-y-4">
        {navGroups.map((group) => (
          <div key={group.title} className="space-y-1">
            <div className="px-3 text-[11px] font-semibold uppercase tracking-wider text-text-secondary/70">
              {group.title}
            </div>
            {group.items.map(renderItem)}
          </div>
        ))}
      </nav>

      {isAdmin && (
        <div className="px-3 pb-2 shrink-0">
          <NavLink
            to={inAdminPortal ? '/' : '/admin'}
            onClick={onClose}
            className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium border border-border-subtle bg-bg-elevated hover:bg-bg-hover text-text-primary transition-colors"
          >
            {inAdminPortal ? <ArrowLeftRight className="w-4 h-4 text-accent-primary" /> : <ShieldCheck className="w-4 h-4 text-accent-primary" />}
            <span>{inAdminPortal ? 'Chuyển sang Cá nhân' : 'Chuyển sang Admin'}</span>
          </NavLink>
        </div>
      )}

      {/* Sidebar Footer: Account Identity & Logout */}
      <div className="relative px-3 pb-2.5 pt-1 shrink-0">
        <div className="border-t border-border-subtle mb-1.5" />
        {profileMenuOpen && (
          <>
            <div
              className="fixed inset-0 z-20"
              onClick={() => setProfileMenuOpen(false)}
            />
            <div className="absolute bottom-full left-3 right-3 mb-1.5 bg-bg-surface border border-border-subtle rounded-lg shadow-lg py-1 z-30 text-xs">
              <button
                type="button"
                onClick={() => {
                  setProfileMenuOpen(false);
                  logout();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 text-status-negative hover:bg-status-negative/10 transition-colors cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5 shrink-0" />
                <span>Đăng xuất</span>
              </button>
            </div>
          </>
        )}

        <button
          type="button"
          onClick={() => setProfileMenuOpen((v) => !v)}
          className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg hover:bg-bg-elevated transition-colors cursor-pointer text-left"
          title={user?.full_name || 'Tài khoản'}
        >
          <div className="w-7 h-7 rounded-full bg-accent-primary/15 text-accent-primary flex items-center justify-center text-xs font-semibold shrink-0">
            {user?.full_name?.charAt(0)?.toUpperCase() || 'U'}
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-xs font-medium text-text-primary truncate leading-tight">
              {user?.full_name || 'Tài khoản'}
            </div>
            <div className="text-[11px] text-text-secondary truncate leading-tight mt-0.5">
              {user?.email}
            </div>
          </div>
          <ChevronsUpDown className="w-3.5 h-3.5 text-text-secondary/70 shrink-0" />
        </button>
      </div>
    </aside>
  );
};
