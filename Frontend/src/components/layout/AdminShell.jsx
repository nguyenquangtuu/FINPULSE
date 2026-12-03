import React from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { ArrowLeft, LogOut, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { getDocumentTitle } from './navConfig';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';

export const AdminShell = () => {
  const { logout } = useAuth();
  const location = useLocation();
  useDocumentTitle(getDocumentTitle(location.pathname));

  return (
    <div className="min-h-screen bg-bg-main text-text-primary">
      <header className="border-b border-border-subtle bg-bg-surface">
        <div className="mx-auto flex min-h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent-primary text-sm font-bold text-white">
              FP
            </div>
            <div>
              <p className="text-sm font-bold tracking-wide">FINPULSE</p>
              <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-text-secondary">
                Admin console
              </p>
            </div>
            <span className="ml-1 hidden items-center gap-1 rounded-full bg-accent-primary/10 px-2.5 py-1 text-xs font-semibold text-accent-primary sm:inline-flex">
              <ShieldCheck className="h-3.5 w-3.5" />
              ADMIN
            </span>
          </div>

          <div className="flex items-center gap-2">
            <Link
              to="/"
              className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-text-secondary hover:bg-bg-elevated hover:text-text-primary"
            >
              <ArrowLeft className="h-4 w-4" />
              <span className="hidden sm:inline">Ứng dụng</span>
            </Link>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-2 rounded-lg border border-border-subtle px-3 py-2 text-sm font-medium text-text-primary hover:bg-bg-elevated"
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">Đăng xuất</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6 lg:py-10">
        <Outlet />
      </main>
    </div>
  );
};
