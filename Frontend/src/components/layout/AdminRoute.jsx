import React, { useEffect, useState } from 'react';
import { Link, Navigate, Outlet } from 'react-router-dom';
import { Loader2, LockKeyhole } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import api from '../../services/api';

export const AdminRoute = () => {
  const { isAuthenticated, loading } = useAuth();
  const [accessState, setAccessState] = useState('checking');
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    if (loading || !isAuthenticated) return undefined;

    let active = true;
    setAccessState('checking');

    api.get('/api/admin/access')
      .then(() => {
        if (active) setAccessState('allowed');
      })
      .catch(() => {
        if (active) setAccessState('denied');
      });

    return () => {
      active = false;
    };
  }, [isAuthenticated, loading, retryCount]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-bg-main text-text-secondary">
        <Loader2 className="w-8 h-8 animate-spin text-accent-primary" aria-label="Đang tải" />
      </div>
    );
  }

  if (!isAuthenticated) return <Navigate to="/login" replace />;

  if (accessState === 'checking') {
    return (
      <div className="min-h-screen flex items-center justify-center bg-bg-main text-text-secondary">
        <Loader2 className="w-8 h-8 animate-spin text-accent-primary" aria-label="Đang xác minh quyền quản trị" />
      </div>
    );
  }

  if (accessState === 'denied') {
    return (
      <main className="min-h-screen flex items-center justify-center bg-bg-main px-4 text-text-primary">
        <section className="w-full max-w-md rounded-2xl border border-border-subtle bg-bg-surface p-8 text-center shadow-lg">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-status-negative/10 text-status-negative">
            <LockKeyhole className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-semibold">Không thể xác minh quyền quản trị</h1>
          <p className="mt-2 text-sm leading-6 text-text-secondary">
            Quyền truy cập bị từ chối nếu hệ thống không xác minh được tài khoản ADMIN. Hãy thử lại hoặc quay về ứng dụng.
          </p>
          <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
            <button
              type="button"
              onClick={() => setRetryCount((count) => count + 1)}
              className="rounded-lg bg-accent-primary px-4 py-2 text-sm font-semibold text-white hover:opacity-90"
            >
              Thử xác minh lại
            </button>
            <Link
              to="/"
              className="rounded-lg border border-border-subtle px-4 py-2 text-sm font-semibold text-text-primary hover:bg-bg-elevated"
            >
              Về trang chính
            </Link>
          </div>
        </section>
      </main>
    );
  }

  return <Outlet />;
};
