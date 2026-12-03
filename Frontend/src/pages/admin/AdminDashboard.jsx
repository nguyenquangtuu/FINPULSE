import React from 'react';
import { Activity, BadgeCheck, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';

export const AdminDashboard = () => {
  const { user } = useAuth();

  return (
    <div className="space-y-8">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent-primary">
          Administration
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl">
          Quản trị hệ thống
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-text-secondary">
          Khu vực quản trị FINPULSE. Mọi lần truy cập trang này đều được xác minh quyền ADMIN ở máy chủ.
        </p>
      </div>

      <section className="grid gap-4 md:grid-cols-2">
        <article className="rounded-2xl border border-border-subtle bg-bg-surface p-5 shadow-sm">
          <div className="flex items-start gap-4">
            <div className="rounded-xl bg-accent-primary/10 p-3 text-accent-primary">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <h2 className="font-semibold">Phiên quản trị</h2>
              <p className="mt-1 text-sm text-text-secondary">
                Quyền truy cập đã được máy chủ xác nhận.
              </p>
              <div className="mt-4 flex items-center gap-2 text-sm">
                <BadgeCheck className="h-4 w-4 text-status-positive" />
                <span className="font-medium">{user?.full_name || user?.email || 'Quản trị viên'}</span>
              </div>
            </div>
          </div>
        </article>

        <article className="rounded-2xl border border-border-subtle bg-bg-surface p-5 shadow-sm">
          <div className="flex items-start gap-4">
            <div className="rounded-xl bg-bg-elevated p-3 text-text-secondary">
              <Activity className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <h2 className="font-semibold">Giám sát hệ thống</h2>
              <p className="mt-1 text-sm text-text-secondary">
                Prometheus và Grafana chưa được kết nối. Chúng sẽ chỉ được tích hợp sau khi hoàn tất kiểm soát truy cập quản trị.
              </p>
              <span className="mt-4 inline-flex rounded-full border border-border-subtle px-2.5 py-1 text-xs font-medium text-text-secondary">
                Chưa tích hợp
              </span>
            </div>
          </div>
        </article>
      </section>
    </div>
  );
};
