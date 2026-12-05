import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Bell,
  AlertTriangle,
  Clock,
  CheckCircle2,
  Trash2,
  Settings,
  Smartphone,
} from 'lucide-react';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatDate } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
import { ConfirmModal } from '../../components/common/ConfirmModal';

export const NotificationCenter = () => {
  const navigate = useNavigate();
  const {
    notifications,
    unreadCount,
    markAsRead,
    markAllAsRead,
    deleteNotification,
    showToast,
    browserPermission,
    requestBrowserPermission,
  } = useNotifications();

  const [filter, setFilter] = useState('all'); // 'all' | 'unread' | 'BUDGET_WARNING' | 'REMINDER'
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const budgetCount = notifications.filter((n) => n.type === 'BUDGET_WARNING').length;
  const reminderCount = notifications.filter((n) => n.type === 'REMINDER').length;

  const filtered = notifications.filter((n) => {
    if (filter === 'unread') return !n.is_read;
    if (filter === 'BUDGET_WARNING') return n.type === 'BUDGET_WARNING';
    if (filter === 'REMINDER') return n.type === 'REMINDER';
    return true;
  });

  const handleOpenNotification = async (item) => {
    if (!item.is_read) {
      await markAsRead(item.notification_id);
    }
    if (item.type === 'BUDGET_WARNING') {
      navigate('/budgets');
    } else if (item.type === 'REMINDER') {
      navigate('/transactions');
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      await deleteNotification(deleteTarget.notification_id);
      setDeleteTarget(null);
      showToast('Đã xóa thông báo');
    } catch (err) {
      showToast('Không thể xóa thông báo', err.message || 'Thất bại', 'ERROR');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Thông báo
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Cảnh báo ngân sách, nhắc nhở ghi chép và thông báo hệ thống.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {unreadCount > 0 && (
            <Button
              variant="secondary"
              size="sm"
              icon={CheckCircle2}
              onClick={markAllAsRead}
            >
              Đọc tất cả
            </Button>
          )}
          <Link to="/settings">
            <Button variant="secondary" size="sm" icon={Settings}>
              Cài đặt thông báo
            </Button>
          </Link>
        </div>
      </div>

      {/* Browser Native Push Permission Card */}
      {browserPermission !== 'granted' && (
        <div className="p-4 bg-accent-primary/10 border border-accent-primary/30 rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="p-2 rounded bg-accent-primary text-white shrink-0">
              <Smartphone className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-xs font-semibold text-text-primary">
                Bật thông báo trình duyệt
              </h3>
              <p className="text-[11px] text-text-secondary mt-0.5">
                Hiển thị thông báo ngay cả khi bạn chuyển sang tab khác.
              </p>
            </div>
          </div>
          <Button
            variant="primary"
            size="sm"
            onClick={requestBrowserPermission}
            className="shrink-0"
          >
            Cho phép
          </Button>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex border-b border-border-subtle text-xs gap-5 overflow-x-auto">
        <button
          onClick={() => setFilter('all')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            filter === 'all'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Tất cả ({notifications.length})
        </button>
        <button
          onClick={() => setFilter('unread')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            filter === 'unread'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Chưa đọc ({unreadCount})
        </button>
        <button
          onClick={() => setFilter('BUDGET_WARNING')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            filter === 'BUDGET_WARNING'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Cảnh báo ngân sách ({budgetCount})
        </button>
        <button
          onClick={() => setFilter('REMINDER')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            filter === 'REMINDER'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Nhắc nhở ({reminderCount})
        </button>
      </div>

      {/* Notifications List */}
      <div className="space-y-2.5">
        {filtered.length === 0 ? (
          <div className="bg-bg-surface border border-border-subtle rounded-lg p-12 text-center text-xs text-text-secondary">
            <Bell className="w-8 h-8 text-text-secondary/40 mx-auto mb-2" />
            Không có thông báo nào trong danh mục này.
          </div>
        ) : (
          filtered.map((item) => {
            const isWarning = item.type === 'BUDGET_WARNING';
            const isReminder = item.type === 'REMINDER';
            const isActionable = isWarning || isReminder;

            return (
              <div
                key={item.notification_id}
                onClick={() => isActionable && handleOpenNotification(item)}
                className={`p-4 rounded-lg border transition-colors flex items-start gap-3.5 ${
                  isActionable ? 'cursor-pointer hover:bg-bg-elevated/50' : ''
                } ${
                  item.is_read
                    ? 'bg-bg-surface border-border-subtle opacity-85'
                    : 'bg-bg-surface border-accent-primary/40 shadow-xs'
                }`}
              >
                {/* Icon indicator */}
                <div
                  className={`p-2 rounded-lg shrink-0 ${
                    isWarning
                      ? 'bg-amber-500/15 text-amber-600'
                      : isReminder
                      ? 'bg-emerald-600/15 text-emerald-700'
                      : 'bg-bg-elevated text-text-secondary'
                  }`}
                >
                  {isWarning ? (
                    <AlertTriangle className="w-4 h-4" />
                  ) : isReminder ? (
                    <Clock className="w-4 h-4" />
                  ) : (
                    <Bell className="w-4 h-4" />
                  )}
                </div>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="text-xs font-semibold text-text-primary truncate">
                      {item.title}
                    </h3>
                    {!item.is_read && (
                      <span className="w-1.5 h-1.5 rounded-full bg-status-negative shrink-0" />
                    )}
                  </div>
                  <p className="text-xs text-text-secondary mt-1 whitespace-pre-line">
                    {item.content}
                  </p>
                  <div className="text-[11px] text-text-secondary/70 mt-1.5">
                    {formatDate(item.created_at, true)}
                  </div>
                </div>

                {/* Actions */}
                <div className="flex items-center gap-1 shrink-0" onClick={(e) => e.stopPropagation()}>
                  {!item.is_read && (
                    <button
                      onClick={() => markAsRead(item.notification_id)}
                      className="p-1 rounded text-text-secondary hover:text-accent-primary hover:bg-bg-elevated transition-colors cursor-pointer text-xs"
                      title="Đánh dấu đã đọc"
                    >
                      <CheckCircle2 className="w-4 h-4" />
                    </button>
                  )}
                  <button
                    onClick={() => setDeleteTarget(item)}
                    className="p-1 rounded text-text-secondary hover:text-status-negative hover:bg-status-negative/10 transition-colors cursor-pointer"
                    title="Xóa thông báo"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>

      <ConfirmModal
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={confirmDelete}
        title="Xóa thông báo"
        message={`Bạn có chắc chắn muốn xóa thông báo "${deleteTarget?.title || ''}"?`}
        confirmLabel="Xóa thông báo"
        loading={deleting}
      />
    </div>
  );
};
