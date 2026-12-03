import React, { useState, useEffect } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { LayoutGrid, X, LogOut, ChevronRight } from 'lucide-react';
import { MOBILE_PRIMARY_TABS, getMobileMoreItems } from './navConfig';
import { useNotifications } from '../../contexts/NotificationContext';
import { useAuth } from '../../contexts/AuthContext';

export const MobileBottomNav = () => {
  const [moreOpen, setMoreOpen] = useState(false);
  const { unreadCount } = useNotifications();
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const moreItems = getMobileMoreItems(unreadCount, user?.role === 'ADMIN');
  const isMoreRouteActive = moreItems.some((item) => item.path === location.pathname);

  // Close sheet automatically on navigation
  useEffect(() => {
    setMoreOpen(false);
  }, [location.pathname]);

  // Close on Escape key
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === 'Escape' && moreOpen) setMoreOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [moreOpen]);

  return (
    <>
      {/* Bottom Feature Sheet ("Thêm") */}
      {moreOpen && (
        <div className="fixed inset-0 z-40 md:hidden flex flex-col justify-end">
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-black/50 backdrop-blur-[1px] transition-opacity"
            onClick={() => setMoreOpen(false)}
          />

          {/* Sheet Panel */}
          <div className="relative z-10 bg-bg-surface border-t border-border-subtle rounded-t-2xl shadow-2xl px-4 pt-2.5 pb-[calc(5rem+env(safe-area-inset-bottom))] animate-in slide-in-from-bottom-4 duration-200 max-h-[82dvh] overflow-y-auto">
            {/* Drag Handle */}
            <div className="w-10 h-1 rounded-full bg-border-subtle mx-auto mb-3" />

            {/* Sheet Header */}
            <div className="flex items-center justify-between mb-3.5">
              <div>
                <h2 className="text-sm font-bold text-text-primary">
                  Tất cả chức năng
                </h2>
                <p className="text-[11px] text-text-secondary">
                  Truy cập nhanh các công cụ quản lý tài chính
                </p>
              </div>
              <button
                type="button"
                onClick={() => setMoreOpen(false)}
                className="p-1.5 rounded-full text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition-colors cursor-pointer"
                aria-label="Đóng menu"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Feature Grid */}
            <div className="grid grid-cols-2 gap-2.5">
              {moreItems.map((item) => {
                const Icon = item.icon;
                const active = location.pathname === item.path;
                return (
                  <button
                    key={item.path}
                    type="button"
                    onClick={() => {
                      setMoreOpen(false);
                      navigate(item.path);
                    }}
                    className={`relative flex items-center gap-3 p-3 rounded-xl border text-left transition-all cursor-pointer active:scale-[0.98] ${
                      item.fullWidth ? 'col-span-2' : ''
                    } ${
                      active
                        ? 'bg-emerald-500/10 border-accent-primary text-accent-primary'
                        : 'bg-bg-elevated border-border-subtle text-text-primary hover:bg-bg-main'
                    }`}
                  >
                    <div
                      className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${
                        active
                          ? 'bg-accent-primary text-white shadow-xs'
                          : 'bg-bg-surface border border-border-subtle text-accent-primary'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-1">
                        <span className="text-xs font-semibold truncate">
                          {item.label}
                        </span>
                        {item.badge > 0 && (
                          <span className="px-1.5 py-0.5 rounded-full text-[10px] leading-none bg-status-negative text-white font-bold shrink-0">
                            {item.badge > 99 ? '99+' : item.badge}
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-text-secondary truncate mt-0.5">
                        {item.desc}
                      </p>
                    </div>
                    {item.fullWidth && (
                      <ChevronRight className="w-4 h-4 text-text-secondary shrink-0" />
                    )}
                  </button>
                );
              })}
            </div>

            {/* Compact Account Strip */}
            <div className="mt-3.5 pt-3 border-t border-border-subtle flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="w-8 h-8 rounded-full bg-accent-primary text-white flex items-center justify-center font-bold text-xs shrink-0 overflow-hidden">
                  {user?.avatar_url ? (
                    <img
                      src={user.avatar_url}
                      alt=""
                      referrerPolicy="no-referrer"
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    user?.full_name?.charAt(0) || 'U'
                  )}
                </div>
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-text-primary truncate">
                    {user?.full_name || 'Người dùng'}
                  </div>
                  <div className="text-[11px] text-text-secondary truncate">
                    {user?.email || 'user@finpulse.local'}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  setMoreOpen(false);
                  logout();
                }}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-status-negative bg-red-500/10 hover:bg-red-500/15 transition-colors shrink-0 cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>Đăng xuất</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Fixed Bottom Footer Navigation Bar */}
      <footer className="fixed bottom-0 inset-x-0 z-40 md:hidden bg-bg-surface border-t border-border-subtle pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_16px_rgba(0,0,0,0.06)] select-none">
        <nav
          aria-label="Điều hướng chính trên di động"
          className="grid grid-cols-5 h-16 max-w-lg mx-auto px-1"
        >
          {MOBILE_PRIMARY_TABS.map((tab) => {
            const Icon = tab.icon;
            return (
              <NavLink
                key={tab.path}
                to={tab.path}
                end={tab.path === '/'}
                className={({ isActive }) =>
                  `relative flex flex-col items-center justify-center gap-1 rounded-lg transition-colors ${
                    isActive && !moreOpen
                      ? 'text-accent-primary'
                      : 'text-text-secondary hover:text-text-primary'
                  }`
                }
              >
                {({ isActive }) => {
                  const highlighted = isActive && !moreOpen;
                  return (
                    <>
                      {highlighted && (
                        <span className="absolute top-0 w-7 h-0.5 rounded-full bg-accent-primary" />
                      )}
                      <div
                        className={`px-3 py-1 rounded-full transition-colors ${
                          highlighted ? 'bg-emerald-500/15' : ''
                        }`}
                      >
                        <Icon className="w-[18px] h-[18px]" strokeWidth={highlighted ? 2.25 : 1.85} />
                      </div>
                      <span
                        className={`text-[10px] leading-none tracking-tight ${
                          highlighted ? 'font-semibold' : 'font-medium'
                        }`}
                      >
                        {tab.label}
                      </span>
                    </>
                  );
                }}
              </NavLink>
            );
          })}

          {/* 5th Tab: More / All Features */}
          <button
            type="button"
            onClick={() => setMoreOpen((prev) => !prev)}
            aria-expanded={moreOpen}
            className={`relative flex flex-col items-center justify-center gap-1 rounded-lg transition-colors cursor-pointer ${
              moreOpen || isMoreRouteActive
                ? 'text-accent-primary'
                : 'text-text-secondary hover:text-text-primary'
            }`}
          >
            {(moreOpen || isMoreRouteActive) && (
              <span className="absolute top-0 w-7 h-0.5 rounded-full bg-accent-primary" />
            )}
            <div
              className={`relative px-3 py-1 rounded-full transition-colors ${
                moreOpen || isMoreRouteActive ? 'bg-emerald-500/15' : ''
              }`}
            >
              <LayoutGrid
                className="w-[18px] h-[18px]"
                strokeWidth={moreOpen || isMoreRouteActive ? 2.25 : 1.85}
              />
              {unreadCount > 0 && (
                <span className="absolute top-0.5 right-2 w-2 h-2 rounded-full bg-status-negative ring-2 ring-bg-surface" />
              )}
            </div>
            <span
              className={`text-[10px] leading-none tracking-tight ${
                moreOpen || isMoreRouteActive ? 'font-semibold' : 'font-medium'
              }`}
            >
              Chức năng
            </span>
          </button>
        </nav>
      </footer>
    </>
  );
};
