import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Shield,
  Lock,
  Unlock,
  LogOut,
  Monitor,
  Calendar,
  Activity,
  ChevronLeft,
  ChevronRight,
  Search,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { Button } from '../../components/common/Button';
import { ConfirmModal } from '../../components/common/ConfirmModal';

const ACTION_BADGE = {
  CREATE_USER: 'bg-accent-primary/10 text-accent-primary',
  LOCK_USER: 'bg-status-negative/10 text-status-negative',
  UNLOCK_USER: 'bg-status-positive/10 text-status-positive',
  UPDATE_ROLE: 'bg-amber-500/10 text-amber-600',
  REVOKE_SESSIONS: 'bg-purple-500/10 text-purple-600',
};

const PAGE_SIZE = 10;

export const AdminUserDetail = () => {
  const { userId } = useParams();
  const navigate = useNavigate();
  const { showToast } = useNotifications();
  const [userDetail, setUserDetail] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [confirmAction, setConfirmAction] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const [actionFilter, setActionFilter] = useState('ALL');
  const [searchTerm, setSearchTerm] = useState('');
  const [page, setPage] = useState(1);

  const loadData = async () => {
    setLoading(true);
    try {
      const [uRes, lRes] = await Promise.all([
        api.get('/api/auth/admin/users?limit=100'),
        api.get('/api/auth/admin/audit-logs?limit=100'),
      ]);
      const users = uRes?.data?.items || uRes?.data || [];
      const found = users.find((u) => u.user_id === userId) || null;
      setUserDetail(found);
      const allLogs = lRes?.data?.items || lRes?.data || [];
      if (found) {
        setLogs(allLogs.filter((l) => l.target_label === found.email || l.admin_email === found.email));
      }
    } catch (err) {
      showToast('Không thể tải chi tiết người dùng', err.message || 'Lỗi', 'ERROR');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [userId]);

  const availableActions = useMemo(() => {
    const set = new Set(logs.map((l) => l.action).filter(Boolean));
    return ['ALL', ...Array.from(set)];
  }, [logs]);

  const filteredLogs = useMemo(() => {
    return logs.filter((l) => {
      if (actionFilter !== 'ALL' && l.action !== actionFilter) return false;
      if (searchTerm.trim()) {
        const q = searchTerm.trim().toLowerCase();
        const hay = `${l.action || ''} ${l.target_label || ''} ${l.detail || ''} ${l.ip_address || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [logs, actionFilter, searchTerm]);

  const totalPages = Math.max(1, Math.ceil(filteredLogs.length / PAGE_SIZE));
  const pagedLogs = filteredLogs.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [actionFilter, searchTerm]);

  const handleConfirm = async () => {
    if (!confirmAction || !userDetail) return;
    setSubmitting(true);
    try {
      if (confirmAction === 'LOCK' || confirmAction === 'UNLOCK') {
        await api.patch(`/api/auth/admin/users/${userDetail.user_id}/status`, {
          status: confirmAction === 'LOCK' ? 'LOCKED' : 'ACTIVE',
        });
        showToast(confirmAction === 'LOCK' ? 'Đã khóa tài khoản' : 'Đã mở khóa tài khoản');
      } else if (confirmAction === 'ROLE') {
        await api.patch(`/api/auth/admin/users/${userDetail.user_id}/role`, {
          role: userDetail.role === 'ADMIN' ? 'USER' : 'ADMIN',
        });
        showToast('Đã cập nhật vai trò');
      } else if (confirmAction === 'REVOKE') {
        await api.delete(`/api/auth/admin/users/${userDetail.user_id}/sessions`);
        showToast('Đã thu hồi toàn bộ phiên đăng nhập');
      }
      setConfirmAction(null);
      await loadData();
    } catch (err) {
      showToast('Thao tác thất bại', err.message || 'Lỗi', 'ERROR');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <div className="p-6 text-sm text-text-secondary">Đang tải chi tiết người dùng...</div>;
  }

  if (!userDetail) {
    return (
      <div className="p-6 space-y-3">
        <p className="text-sm text-text-secondary">Không tìm thấy người dùng.</p>
        <Button variant="secondary" onClick={() => navigate('/admin/users')}>
          <ArrowLeft className="w-4 h-4 mr-1.5" /> Quay lại
        </Button>
      </div>
    );
  }

  const isLocked = userDetail.status === 'LOCKED';
  const initial = (userDetail.full_name || userDetail.email || 'U').trim().charAt(0).toUpperCase();

  return (
    <div className="space-y-5">
      {/* Header & Action Bar */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <Button variant="secondary" onClick={() => navigate('/admin/users')}>
            <ArrowLeft className="w-4 h-4" />
          </Button>
          <div className="w-11 h-11 rounded-full bg-accent-primary/15 text-accent-primary font-bold text-base flex items-center justify-center shrink-0">
            {initial}
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-lg font-bold text-text-primary">{userDetail.full_name || userDetail.email}</h1>
              <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${userDetail.role === 'ADMIN' ? 'bg-purple-500/10 text-purple-600' : 'bg-bg-elevated text-text-secondary'}`}>
                {userDetail.role === 'ADMIN' ? 'Quản trị viên' : 'Người dùng'}
              </span>
              <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${isLocked ? 'bg-status-negative/10 text-status-negative' : 'bg-status-positive/10 text-status-positive'}`}>
                {isLocked ? 'Đã khóa' : 'Hoạt động'}
              </span>
            </div>
            <p className="text-xs text-text-secondary mt-0.5">{userDetail.email}</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setConfirmAction('ROLE')}>
            <Shield className="w-4 h-4 mr-1.5" />
            {userDetail.role === 'ADMIN' ? 'Hạ xuống User' : 'Nâng cấp Admin'}
          </Button>
          <Button variant="secondary" onClick={() => setConfirmAction(isLocked ? 'UNLOCK' : 'LOCK')}>
            {isLocked ? <Unlock className="w-4 h-4 mr-1.5" /> : <Lock className="w-4 h-4 mr-1.5" />}
            {isLocked ? 'Mở khóa' : 'Khóa tài khoản'}
          </Button>
          <Button variant="secondary" onClick={() => setConfirmAction('REVOKE')}>
            <LogOut className="w-4 h-4 mr-1.5" />
            Thu hồi phiên
          </Button>
        </div>
      </div>

      {/* 4 KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-purple-500/10 text-purple-600 flex items-center justify-center shrink-0">
            <Shield className="w-4 h-4" />
          </div>
          <div>
            <div className="text-[11px] text-text-secondary">Vai trò</div>
            <div className="text-sm font-semibold">{userDetail.role === 'ADMIN' ? 'Quản trị viên' : 'Người dùng'}</div>
          </div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 flex items-center gap-3">
          <div className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${isLocked ? 'bg-status-negative/10 text-status-negative' : 'bg-status-positive/10 text-status-positive'}`}>
            <Activity className="w-4 h-4" />
          </div>
          <div>
            <div className="text-[11px] text-text-secondary">Trạng thái</div>
            <div className="text-sm font-semibold">{isLocked ? 'Đã khóa' : 'Hoạt động'}</div>
          </div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-accent-primary/10 text-accent-primary flex items-center justify-center shrink-0">
            <Monitor className="w-4 h-4" />
          </div>
          <div>
            <div className="text-[11px] text-text-secondary">Phiên hoạt động</div>
            <div className="text-sm font-semibold">{userDetail.active_sessions ?? 0}</div>
          </div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-bg-elevated text-text-secondary flex items-center justify-center shrink-0">
            <Calendar className="w-4 h-4" />
          </div>
          <div>
            <div className="text-[11px] text-text-secondary">Ngày tạo</div>
            <div className="text-sm font-semibold">
              {userDetail.created_at ? new Date(userDetail.created_at).toLocaleDateString('vi-VN') : '-'}
            </div>
          </div>
        </div>
      </div>

      {/* Audit Logs Table */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <h2 className="text-sm font-semibold text-text-primary">
            Nhật ký hoạt động ({filteredLogs.length})
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-text-secondary absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Tìm chi tiết, IP..."
                className="pl-8 pr-3 py-1.5 text-xs rounded-lg border border-border-subtle bg-bg-elevated text-text-primary focus:outline-none focus:border-accent-primary"
              />
            </div>
            <select
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              className="px-2.5 py-1.5 text-xs rounded-lg border border-border-subtle bg-bg-elevated text-text-primary focus:outline-none focus:border-accent-primary"
            >
              {availableActions.map((act) => (
                <option key={act} value={act}>
                  {act === 'ALL' ? 'Tất cả hành động' : act}
                </option>
              ))}
            </select>
          </div>
        </div>

        {pagedLogs.length === 0 ? (
          <p className="text-xs text-text-secondary py-6 text-center">Không có nhật ký nào phù hợp.</p>
        ) : (
          <div className="overflow-x-auto border border-border-subtle rounded-lg">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-bg-elevated border-b border-border-subtle text-text-secondary">
                  <th className="py-2.5 px-3 font-semibold">Thời gian</th>
                  <th className="py-2.5 px-3 font-semibold">Hành động</th>
                  <th className="py-2.5 px-3 font-semibold">Đối tượng</th>
                  <th className="py-2.5 px-3 font-semibold">Chi tiết</th>
                  <th className="py-2.5 px-3 font-semibold">IP</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {pagedLogs.map((log, idx) => (
                  <tr key={log.log_id || idx} className="hover:bg-bg-elevated/50">
                    <td className="py-2.5 px-3 text-text-secondary whitespace-nowrap">
                      {log.created_at ? new Date(log.created_at).toLocaleString('vi-VN') : '-'}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <span className={`px-2 py-0.5 rounded font-semibold text-[11px] ${ACTION_BADGE[log.action] || 'bg-bg-elevated text-text-primary'}`}>
                        {log.action}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-text-primary">{log.target_label || '-'}</td>
                    <td className="py-2.5 px-3 text-text-secondary">{log.detail || '-'}</td>
                    <td className="py-2.5 px-3 text-text-secondary whitespace-nowrap">{log.ip_address || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="p-1.5 rounded border border-border-subtle disabled:opacity-40 hover:bg-bg-elevated"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <span className="text-xs text-text-secondary">
              Trang {page} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="p-1.5 rounded border border-border-subtle disabled:opacity-40 hover:bg-bg-elevated"
            >
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
      </div>

      <ConfirmModal
        isOpen={!!confirmAction}
        onClose={() => setConfirmAction(null)}
        onConfirm={handleConfirm}
        title="Xác nhận thao tác"
        message={`Bạn có chắc muốn thực hiện thao tác này cho ${userDetail.email}?`}
        confirmLabel="Xác nhận"
        loading={submitting}
      />
    </div>
  );
};

export default AdminUserDetail;
