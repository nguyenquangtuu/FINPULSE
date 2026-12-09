import React, { useState } from 'react';
import {
  Bell,
  LogOut,
  User,
  ChevronDown,
} from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useNotifications } from '../../contexts/NotificationContext';
import { Link, useLocation } from 'react-router-dom';
import { getRouteTitle } from './navConfig';

export const TopNav = () => {
  const { user, logout } = useAuth();
  const { unreadCount } = useNotifications();
  const [profileDropdownOpen, setProfileDropdownOpen] = useState(false);
  const location = useLocation();
  const pageTitle = getRouteTitle(location.pathname);
  const isAdmin = user?.role === 'ADMIN';
  const inAdminPortal = isAdmin && location.pathname.startsWith('/admin');

  return (
    <header className="h-14 bg-bg-surface border-b border-border-subtle flex items-center justify-between px-3.5 sm:px-6 z-20 shrink-0 gap-2">
      {/* Mobile Brand + Active Page Title */}
      <div className="flex items-center gap-2.5 min-w-0">
        <Link to={inAdminPortal ? '/admin' : '/'} className="flex items-center gap-2 min-w-0">
          <img src="/favicon.svg" alt="FINPULSE" className="w-7 h-7 rounded-md shadow-xs shrink-0" />
          <div className="min-w-0">
            <div className="text-xs font-bold tracking-tight text-text-primary leading-tight truncate">
              {pageTitle}
            </div>
            <div className="text-[11px] text-text-secondary leading-tight">
              FINPULSE &bull; {isAdmin ? 'ADMIN' : 'VND'}
            </div>
          </div>
        </Link>
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
        {/* Notification Bell */}
        <Link
          to="/notifications"
          aria-label="Thông báo"
          className="relative w-9 h-9 flex items-center justify-center rounded-lg text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition-colors"
          title="Thông báo"
        >
          <Bell className="w-4 h-4" />
          {unreadCount > 0 && (
            <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-status-negative text-white text-[10px] font-bold flex items-center justify-center ring-2 ring-bg-surface">
              {unreadCount > 99 ? '99+' : unreadCount}
            </span>
          )}
        </Link>

        {/* User Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setProfileDropdownOpen(!profileDropdownOpen)}
            className="flex items-center gap-1 min-h-[36px] px-1.5 py-1 rounded-full hover:bg-bg-elevated transition-colors cursor-pointer"
            title={user?.full_name || 'Tài khoản'}
          >
            <div className="w-7 h-7 rounded-full bg-accent-primary text-white flex items-center justify-center text-xs font-bold shrink-0">
              {user?.full_name?.charAt(0)?.toUpperCase() || 'U'}
            </div>
            <ChevronDown className="w-3.5 h-3.5 text-text-secondary" />
          </button>

          {profileDropdownOpen && (
            <>
              <div
                className="fixed inset-0 z-20"
                onClick={() => setProfileDropdownOpen(false)}
              />
              <div className="absolute right-0 mt-2 w-48 bg-bg-surface border border-border-subtle rounded-md shadow-lg py-1 z-30 text-xs">
                <div className="px-3 py-2 border-b border-border-subtle">
                  <div className="font-semibold text-text-primary truncate">
                    {user?.full_name}
                  </div>
                  <div className="text-[11px] text-text-secondary truncate">
                    {user?.email}
                  </div>
                </div>

                <Link
                  to={isAdmin ? '/admin/settings' : '/settings'}
                  onClick={() => setProfileDropdownOpen(false)}
                  className="flex items-center gap-2 px-3 py-2 text-text-secondary hover:text-text-primary hover:bg-bg-elevated"
                >
                  <User className="w-3.5 h-3.5" />
                  <span>Cài đặt tài khoản</span>
                </Link>

                <button
                  onClick={() => {
                    setProfileDropdownOpen(false);
                    logout();
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 text-status-negative hover:bg-status-negative/10 cursor-pointer"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  <span>Đăng xuất</span>
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </header>
  );
};
