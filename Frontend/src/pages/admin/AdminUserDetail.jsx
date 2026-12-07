import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Shield, Lock, Unlock, LogOut } from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { Button } from '../../components/common/Button';
import { ConfirmModal } from '../../components/common/ConfirmModal';

export const AdminUserDetail = () => {
  const { userId } = useParams();
  const navigate = useNavigate();
  const { showToast } = useNotifications();
  const [userDetail, setUserDetail] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [confirmAction, setConfirmAction] = useState(null);
  const [submitting, setSubmitting] = useState(false);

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

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button variant="secondary" onClick={() => navigate('/admin/users')}>
            <ArrowLeft className="w-4 h-4 mr-1.5" /> Quay lại
          </Button>
          <div>
            <h1 className="text-lg font-bold text-text-primary">{userDetail.full_name || userDetail.email}</h1>
            <p className="text-xs text-text-secondary">{userDetail.email}</p>
          </div>
        </div>
      </div>

      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
          <div>
            <div className="text-xs text-text-secondary">Vai trò</div>
            <div className="font-semibold mt-0.5">{userDetail.role === 'ADMIN' ? 'Quản trị viên' : 'Người dùng'}</div>
          </div>
          <div>
            <div className="text-xs text-text-secondary">Trạng thái</div>
            <div className="font-semibold mt-0.5">{isLocked ? 'Đã khóa' : 'Hoạt động'}</div>
          </div>
          <div>
            <div className="text-xs text-text-secondary">Phiên đang hoạt động</div>
            <div className="font-semibold mt-0.5">{userDetail.active_sessions ?? 0}</div>
          </div>
          <div>
            <div className="text-xs text-text-secondary">Ngày tạo</div>
            <div className="font-semibold mt-0.5">
              {userDetail.created_at ? new Date(userDetail.created_at).toLocaleString('vi-VN') : '-'}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pt-3 border-t border-border-subtle">
          <Button variant="secondary" onClick={() => setConfirmAction('ROLE')}>
            <Shield className="w-4 h-4 mr-1.5" />
            {userDetail.role === 'ADMIN' ? 'Hạ xuống User' : 'Nâng cấp Admin'}
          </Button>
          <Button variant="secondary" onClick={() => setConfirmAction(isLocked ? 'UNLOCK' : 'LOCK')}>
            {isLocked ? <Unlock className="w-4 h-4 mr-1.5" /> : <Lock className="w-4 h-4 mr-1.5" />}
            {isLocked ? 'Mở khóa tài khoản' : 'Khóa tài khoản'}
          </Button>
          <Button variant="secondary" onClick={() => setConfirmAction('REVOKE')}>
            <LogOut className="w-4 h-4 mr-1.5" />
            Thu hồi phiên đăng nhập
          </Button>
        </div>
      </div>

      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
        <h2 className="text-sm font-semibold text-text-primary mb-3">Nhật ký hoạt động liên quan</h2>
        {logs.length === 0 ? (
          <p className="text-xs text-text-secondary">Chưa có nhật ký hoạt động liên quan.</p>
        ) : (
          <div className="divide-y divide-border-subtle border border-border-subtle rounded-lg">
            {logs.map((log, idx) => (
              <div key={log.log_id || idx} className="p-3 text-xs flex justify-between gap-3">
                <div>
                  <span className="font-semibold text-text-primary">{log.action}</span>
                  <span className="text-text-secondary ml-2">{log.detail}</span>
                </div>
                <span className="text-text-secondary shrink-0">
                  {log.created_at ? new Date(log.created_at).toLocaleString('vi-VN') : ''}
                </span>
              </div>
            ))}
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
