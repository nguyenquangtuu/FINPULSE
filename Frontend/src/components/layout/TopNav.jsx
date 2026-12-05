import React, { useState } from 'react';
import {
  Sun,
  Moon,
  Bell,
  LogOut,
  User,
  ChevronDown,
} from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useTheme } from '../../contexts/ThemeContext';
import { useNotifications } from '../../contexts/NotificationContext';
import { Link, useLocation } from 'react-router-dom';
import { getRouteTitle } from './navConfig';

export const TopNav = () => {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { unreadCount } = useNotifications();
  const [profileDropdownOpen, setProfileDropdownOpen] = useState(false);
  const location = useLocation();
  const pageTitle = getRouteTitle(location.pathname);

  const isDark =
    theme === 'dark' ||
    (theme === 'system' &&
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-color-scheme: dark)').matches);

  const toggleTheme = () => setTheme(isDark ? 'light' : 'dark');

  return (
    <header className="h-14 bg-bg-surface border-b border-border-subtle flex items-center justify-between px-3.5 sm:px-6 z-20 shrink-0">
      {/* Mobile Brand + Active Page Title / Desktop Page Context */}
      <div className="flex items-center gap-2.5 min-w-0">
        <Link to="/" className="md:hidden flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-md bg-accent-primary flex items-center justify-center text-white font-bold text-xs shadow-xs shrink-0">
            FP
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold tracking-tight text-text-primary leading-tight truncate">
              {pageTitle}
            </div>
            <div className="text-[10px] text-text-secondary leading-tight">
              FINPULSE &bull; {user?.currency || 'VND'}
            </div>
          </div>
        </Link>

        <span className="hidden md:inline text-sm font-semibold tracking-tight text-text-primary truncate">
          {pageTitle}
        </span>
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
        {/* Single Theme Toggle Button */}
        <button
          type="button"
          onClick={toggleTheme}
          className="p-2 rounded-lg text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition-colors cursor-pointer"
          title={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
          aria-label={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
        >
          {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>

        {/* Notification Bell */}
        <Link
          to="/notifications"
          className="relative p-2 rounded-lg text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition-colors"
          title="Thông báo"
        >
          <Bell className="w-4 h-4" />
          {unreadCount > 0 && (
            <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-status-negative ring-2 ring-bg-surface" />
          )}
        </Link>

        {/* User Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setProfileDropdownOpen(!profileDropdownOpen)}
            className="flex items-center gap-1 p-1 rounded-full hover:bg-bg-elevated transition-colors cursor-pointer"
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
                  to="/settings"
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
