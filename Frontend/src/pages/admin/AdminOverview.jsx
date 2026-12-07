import React, { useState, useEffect } from 'react';
import {
  Users,
  ArrowLeftRight,
  FolderTree,
  PieChart,
  ArrowRight,
  Bell,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { formatDate } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
import { Badge } from '../../components/common/Badge';
import { Skeleton, ListSkeleton } from '../../components/common/Skeleton';

export const AdminOverview = () => {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadOverview = async () => {
      try {
        const res = await api.get('/api/admin/overview');
        setOverview(res.data || null);
      } catch (err) {
        console.error('Error loading admin overview:', err);
      } finally {
        setLoading(false);
      }
    };
    loadOverview();
  }, []);

  const users = overview?.users || {};
  const adoption = overview?.adoption || {};
  const categories = overview?.categories || {};
  const storage = overview?.storage || {};
  const recentUsers = users.recent_users || [];
  const recentBroadcasts = overview?.recent_broadcasts || [];

  return (
    <div className="space-y-6">
      {/* Page Title & Action Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Tổng quan
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Người dùng, danh mục và hoạt động trên hệ thống.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Link to="/admin/broadcast">
            <Button variant="primary" size="sm" icon={Bell}>
              Gửi thông báo
            </Button>
          </Link>
        </div>
      </div>

      {/* 4 Key Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="flex items-center justify-between gap-2 text-xs text-text-secondary font-medium">
            <span className="truncate">Người dùng</span>
            <Users className="w-4 h-4 text-accent-primary shrink-0" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-20" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </>
          ) : (
            <>
              <div className="mt-2 text-xl font-bold text-text-primary tabular-nums truncate">
                {users.total_users ?? 0}
              </div>
              <div className="mt-1 flex items-center justify-between gap-2 text-xs text-text-secondary">
                <span className="truncate">{users.active_users ?? 0} hoạt động</span>
                <Link to="/admin/users" className="text-accent-primary hover:underline font-medium text-[11px] shrink-0">
                  Quản lý &rarr;
                </Link>
              </div>
            </>
          )}
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary font-medium">
            <span>Giao dịch ghi nhận</span>
            <ArrowLeftRight className="w-4 h-4 text-accent-primary" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-20" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </>
          ) : (
            <>
              <div className="mt-2 text-xl font-bold text-text-primary tabular-nums">
                {adoption.total_transactions ?? 0}
              </div>
              <div className="mt-1 text-xs text-text-secondary">
                {adoption.active_wallets ?? 0} ví &middot; {storage.total_files ?? 0} chứng từ
              </div>
            </>
          )}
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary font-medium">
            <span>Ngân sách hiệu lực</span>
            <PieChart className="w-4 h-4 text-accent-primary" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-20" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </>
          ) : (
            <>
              <div className="mt-2 text-xl font-bold text-text-primary tabular-nums">
                {adoption.active_budgets ?? 0}
              </div>
              <div className="mt-1 text-xs text-text-secondary">
                {adoption.active_recurring_rules ?? 0} quy tắc định kỳ
              </div>
            </>
          )}
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary font-medium">
            <span>Danh mục mặc định</span>
            <FolderTree className="w-4 h-4 text-accent-primary" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-20" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </>
          ) : (
            <>
              <div className="mt-2 text-xl font-bold text-text-primary tabular-nums">
                {categories.total_system_categories ?? 0}
              </div>
              <div className="mt-1 flex items-center justify-between text-xs text-text-secondary">
                <span>
                  {categories.active_expense_categories ?? 0} chi &middot; {categories.active_income_categories ?? 0} thu
                </span>
                <Link to="/admin/categories" className="text-accent-primary hover:underline font-medium text-[11px]">
                  Quản lý &rarr;
                </Link>
              </div>
            </>
          )}
        </div>
      </div>

      {/* Bottom 2-Column Content */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        {/* Recent Users */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Người dùng gần đây
            </h2>
            <Link
              to="/admin/users"
              className="text-xs text-accent-primary hover:underline flex items-center gap-1 font-medium"
            >
              Xem tất cả <ArrowRight className="w-3 h-3" />
            </Link>
          </div>

          {loading ? (
            <ListSkeleton rows={4} />
          ) : (
            <div className="divide-y divide-border-subtle">
              {recentUsers.length === 0 ? (
              <div className="py-8 text-center text-xs text-text-secondary">
                Chưa có người dùng nào.
              </div>
            ) : (
              recentUsers.map((u) => (
                <div
                  key={u.user_id}
                  className="py-2.5 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-medium text-text-primary truncate">
                      {u.full_name}
                    </div>
                    <div className="text-[11px] text-text-secondary truncate">
                      {u.email}
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5 shrink-0">
                    <span className="text-[11px] text-text-secondary hidden sm:inline">
                      {formatDate(u.created_at)}
                    </span>
                    <Badge variant={u.status === 'LOCKED' ? 'negative' : 'positive'}>
                      {u.status === 'LOCKED' ? 'Đã khóa' : 'Hoạt động'}
                    </Badge>
                  </div>
                </div>
              ))
            )}
            </div>
          )}
        </div>

        {/* Recent Broadcasts */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Thông báo đã gửi
            </h2>
            <Link
              to="/admin/broadcast"
              className="text-xs text-accent-primary hover:underline flex items-center gap-1 font-medium"
            >
              Gửi mới <ArrowRight className="w-3 h-3" />
            </Link>
          </div>

          {loading ? (
            <ListSkeleton rows={4} />
          ) : (
            <div className="divide-y divide-border-subtle">
              {recentBroadcasts.length === 0 ? (
              <div className="py-8 text-center text-xs text-text-secondary">
                Chưa có thông báo nào được gửi.
              </div>
            ) : (
              recentBroadcasts.map((bc) => (
                <div key={bc.broadcast_id} className="py-2.5 space-y-1">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-medium text-text-primary truncate">
                      {bc.title}
                    </span>
                    <span className="text-[11px] text-text-secondary shrink-0 tabular-nums">
                      {bc.recipient_count} người nhận
                    </span>
                  </div>
                  <p className="text-[11px] text-text-secondary line-clamp-1">
                    {bc.content}
                  </p>
                  <div className="text-[11px] text-text-secondary/70">
                    {formatDate(bc.created_at, true)}
                  </div>
                </div>
              ))
            )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default AdminOverview;
