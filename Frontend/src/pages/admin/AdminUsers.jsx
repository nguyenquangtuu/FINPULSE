import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Plus,
  Search,
  Lock,
  Unlock,
  LogOut,
  Shield,
  Mail,
  Eye,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatDate } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { ConfirmModal } from '../../components/common/ConfirmModal';
import { MobileCardsSkeleton, TableRowsSkeleton } from '../../components/common/Skeleton';

// Tạm ẩn chức năng "Thêm người dùng" trên giao diện Admin (người dùng tự đăng ký qua OTP).
// Backend API POST /api/auth/admin/users vẫn giữ nguyên; đổi thành true để bật lại.
const ENABLE_ADMIN_CREATE_USER = false;

export const AdminUsers = () => {
  const { user: currentUser } = useAuth();
  const navigate = useNavigate();
  const { showToast } = useNotifications();

  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const limit = 15;

  const [keyword, setKeyword] = useState('');
  const [debouncedKeyword, setDebouncedKeyword] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  // Create user modal
  const [createOpen, setCreateOpen] = useState(false);
  const [newFullName, setNewFullName] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newRole, setNewRole] = useState('USER');
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState('');

  // Change user email modal
  const [emailTarget, setEmailTarget] = useState(null);
  const [updatedEmail, setUpdatedEmail] = useState('');
  const [savingEmail, setSavingEmail] = useState(false);
  const [emailError, setEmailError] = useState('');

  // Confirm action modal: 'LOCK' | 'UNLOCK' | 'REVOKE' | 'ROLE'
  const [confirmAction, setConfirmAction] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [detailUser, setDetailUser] = useState(null);
  const [userLogs, setUserLogs] = useState([]);
  const [logsLoading, setLogsLoading] = useState(false);

  const openUserDetail = (u) => {
    navigate(`/admin/users/${u.user_id}`);
  };

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedKeyword(keyword);
      setPage(1);
    }, 350);
    return () => clearTimeout(t);
  }, [keyword]);

  const loadUsers = async () => {
    setLoading(true);
    try {
      const params = { page, limit };
      if (debouncedKeyword.trim()) params.keyword = debouncedKeyword.trim();
      if (roleFilter) params.role = roleFilter;
      if (statusFilter) params.status = statusFilter;

      const res = await api.get('/api/auth/admin/users', { params });
      setUsers(res.data?.items || []);
      setTotal(res.data?.total || 0);
    } catch (err) {
      showToast('Không thể tải danh sách người dùng', err.message || 'Thất bại', 'ERROR');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadUsers();
  }, [page, debouncedKeyword, roleFilter, statusFilter]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!newFullName.trim() || !newEmail.trim()) {
      setCreateError('Vui lòng nhập đầy đủ họ tên và email');
      return;
    }
    setCreating(true);
    setCreateError('');
    try {
      await api.post('/api/auth/admin/users', {
        full_name: newFullName.trim(),
        email: newEmail.trim(),
        role: newRole,
      });
      setCreateOpen(false);
      setNewFullName('');
      setNewEmail('');
      setNewRole('USER');
      showToast('Đã tạo tài khoản và gửi email hướng dẫn');
      loadUsers();
    } catch (err) {
      setCreateError(err.message || 'Không thể tạo tài khoản');
    } finally {
      setCreating(false);
    }
  };

  const openEmailModal = (u) => {
    setEmailTarget(u);
    setUpdatedEmail(u.email || '');
    setEmailError('');
  };

  const handleUpdateEmail = async (e) => {
    e.preventDefault();
    if (!emailTarget || savingEmail) return;
    if (!updatedEmail.trim()) {
      setEmailError('Vui lòng nhập địa chỉ email mới');
      return;
    }
    setSavingEmail(true);
    setEmailError('');
    try {
      await api.put(`/api/auth/admin/users/${emailTarget.user_id}/email`, {
        email: updatedEmail.trim(),
      });
      setEmailTarget(null);
      showToast('Đã cập nhật email và thu hồi phiên cũ');
      loadUsers();
    } catch (err) {
      setEmailError(err.message || 'Không thể cập nhật email');
    } finally {
      setSavingEmail(false);
    }
  };

  const handleConfirm = async () => {
    if (!confirmAction || submitting) return;
    const { type, target } = confirmAction;
    setSubmitting(true);
    try {
      if (type === 'LOCK' || type === 'UNLOCK') {
        const nextStatus = type === 'LOCK' ? 'LOCKED' : 'ACTIVE';
        await api.put(`/api/auth/admin/users/${target.user_id}/status`, { status: nextStatus });
        showToast(type === 'LOCK' ? 'Đã khóa tài khoản' : 'Đã mở khóa tài khoản');
      } else if (type === 'REVOKE') {
        await api.post(`/api/auth/admin/users/${target.user_id}/revoke-sessions`);
        showToast('Đã thu hồi phiên đăng nhập');
      } else if (type === 'ROLE') {
        const nextRole = target.role === 'ADMIN' ? 'USER' : 'ADMIN';
        await api.put(`/api/auth/admin/users/${target.user_id}/role`, { role: nextRole });
        showToast('Đã cập nhật vai trò');
      }
      setConfirmAction(null);
      loadUsers();
    } catch (err) {
      showToast('Thao tác thất bại', err.message || 'Vui lòng thử lại', 'ERROR');
    } finally {
      setSubmitting(false);
    }
  };

  const totalPages = Math.ceil(total / limit) || 1;

  const confirmConfig = (() => {
    if (!confirmAction) return {};
    const { type, target } = confirmAction;
    if (type === 'LOCK') {
      return {
        title: 'Khóa tài khoản',
        message: `Khóa tài khoản "${target.email}" và ngắt toàn bộ phiên đang đăng nhập?`,
        label: 'Khóa tài khoản',
      };
    }
    if (type === 'UNLOCK') {
      return {
        title: 'Mở khóa tài khoản',
        message: `Cho phép tài khoản "${target.email}" đăng nhập hoạt động trở lại?`,
        label: 'Mở khóa',
      };
    }
    if (type === 'ROLE') {
      const nextLabel = target.role === 'ADMIN' ? 'Người dùng' : 'Quản trị viên';
      return {
        title: 'Đổi vai trò tài khoản',
        message: `Chuyển vai trò của "${target.email}" sang ${nextLabel}?`,
        label: 'Xác nhận',
      };
    }
    if (type === 'DELETE') {
      return {
        title: 'Xóa tài khoản',
        message: `Xóa vĩnh viễn tài khoản "${target.email}" cùng toàn bộ dữ liệu liên quan trên hệ thống? Thao tác này không thể hoàn tác.`,
        label: 'Xóa vĩnh viễn',
      };
    }
    return {
      title: 'Thu hồi phiên đăng nhập',
      message: `Đăng xuất toàn bộ thiết bị đang mở của "${target.email}"?`,
      label: 'Thu hồi',
    };
  })();

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Người dùng
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Quản lý tài khoản, phân quyền và kiểm soát phiên truy cập.
          </p>
        </div>
        {ENABLE_ADMIN_CREATE_USER && (
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            className="self-start sm:self-auto"
            onClick={() => {
              setCreateError('');
              setNewFullName('');
              setNewEmail('');
              setNewRole('USER');
              setCreateOpen(true);
            }}
          >
            Thêm người dùng
          </Button>
        )}
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-3.5 space-y-2.5 text-xs">
        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-2.5">
          <div className="relative w-full md:w-80 shrink-0">
            <Search className="w-4 h-4 text-text-secondary absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              placeholder="Tìm kiếm theo tên hoặc email..."
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              className="w-full h-10 sm:h-9 pl-8 pr-3 text-base sm:text-xs bg-bg-surface text-text-primary border border-border-subtle rounded transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20"
            />
          </div>

          <div className="grid grid-cols-2 sm:flex sm:flex-wrap sm:items-center gap-2">
            <Select
              value={roleFilter}
              onChange={(e) => {
                setRoleFilter(e.target.value);
                setPage(1);
              }}
              containerClassName="w-full sm:w-36"
              className="w-full h-10 sm:h-9 text-xs"
            >
              <option value="">Tất cả vai trò</option>
              <option value="USER">Người dùng</option>
              <option value="ADMIN">Quản trị viên</option>
            </Select>

            <Select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              containerClassName="w-full sm:w-40"
              className="w-full h-10 sm:h-9 text-xs"
            >
              <option value="">Tất cả trạng thái</option>
              <option value="ACTIVE">Đang hoạt động</option>
              <option value="LOCKED">Đã khóa</option>
            </Select>

            {(keyword || roleFilter || statusFilter) && (
              <button
                type="button"
                onClick={() => {
                  setKeyword('');
                  setRoleFilter('');
                  setStatusFilter('');
                  setPage(1);
                }}
                className="col-span-2 sm:col-span-1 h-9 px-2 text-xs text-accent-primary hover:underline font-medium cursor-pointer text-left sm:text-center"
              >
                Xóa lọc
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Data List */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg overflow-hidden shadow-xs">
        {/* Mobile View */}
        <div className="md:hidden divide-y divide-border-subtle">
          {loading ? (
            <MobileCardsSkeleton rows={5} />
          ) : users.length === 0 ? (
            <div className="py-12 px-4 text-center text-xs text-text-secondary">
              Không tìm thấy tài khoản nào phù hợp.
            </div>
          ) : (
            users.map((u) => {
              const isSelf = u.user_id === currentUser?.user_id;
              const isLocked = u.status === 'LOCKED';
              return (
                <div key={u.user_id} className="p-3.5 space-y-2 text-xs">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-semibold text-text-primary truncate">{u.full_name}</div>
                      <div className="text-[11px] text-text-secondary truncate">{u.email}</div>
                    </div>
                    <Badge variant={isLocked ? 'negative' : 'positive'}>
                      {isLocked ? 'Đã khóa' : 'Hoạt động'}
                    </Badge>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-text-secondary">
                    <span>
                      {u.role === 'ADMIN' ? 'Quản trị viên' : 'Người dùng'} &bull; {u.active_sessions || 0} phiên
                    </span>
                    {!isSelf && (
                      <div className="flex items-center gap-1 ml-auto">
                        <button
                          type="button"
                          onClick={() => openEmailModal(u)}
                          className="p-2 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer"
                          title="Đổi email"
                        >
                          <Mail className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmAction({ type: 'ROLE', target: u })}
                          className="p-2 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer"
                          title="Đổi vai trò"
                        >
                          <Shield className="w-4 h-4" />
                        </button>
                        {u.active_sessions > 0 && (
                          <button
                            type="button"
                            onClick={() => setConfirmAction({ type: 'REVOKE', target: u })}
                            className="p-2 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer"
                            title="Thu hồi phiên"
                          >
                            <LogOut className="w-4 h-4" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            setConfirmAction({ type: isLocked ? 'UNLOCK' : 'LOCK', target: u })
                          }
                          className="p-2 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer"
                          title={isLocked ? 'Mở khóa' : 'Khóa'}
                        >
                          {isLocked ? <Unlock className="w-4 h-4" /> : <Lock className="w-4 h-4" />}
                        </button>
                        <button
                          type="button"
                          onClick={() => openUserDetail(u)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded text-xs font-medium text-accent-primary bg-accent-primary/10 hover:bg-accent-primary/20 transition-colors cursor-pointer"
                          title="Xem chi tiết"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>Xem</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Desktop Table */}
        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-bg-elevated border-b border-border-subtle text-text-secondary uppercase text-[11px] font-semibold tracking-wider">
              <tr>
                <th className="py-3 px-4">Họ và tên</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Vai trò</th>
                <th className="py-3 px-4">Trạng thái</th>
                <th className="py-3 px-4 text-right">Phiên mở</th>
                <th className="py-3 px-4">Đăng nhập cuối</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {loading ? (
                <TableRowsSkeleton rows={6} columns={7} />
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-text-secondary">
                    Không tìm thấy tài khoản nào phù hợp.
                  </td>
                </tr>
              ) : (
                users.map((u) => {
                  const isSelf = u.user_id === currentUser?.user_id;
                  const isLocked = u.status === 'LOCKED';
                  return (
                    <tr key={u.user_id} className="hover:bg-bg-elevated/60 transition-colors">
                      <td className="py-3 px-4 font-medium text-text-primary">{u.full_name}</td>
                      <td className="py-3 px-4 text-text-secondary">{u.email}</td>
                      <td className="py-3 px-4 text-text-secondary">
                        {u.role === 'ADMIN' ? 'Quản trị viên' : 'Người dùng'}
                      </td>
                      <td className="py-3 px-4">
                        <Badge variant={isLocked ? 'negative' : 'positive'}>
                          {isLocked ? 'Đã khóa' : 'Hoạt động'}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-right font-semibold tabular-nums text-text-primary">
                        {u.active_sessions || 0}
                      </td>
                      <td className="py-3 px-4 text-text-secondary whitespace-nowrap">
                        {u.last_login_at ? formatDate(u.last_login_at, true) : '—'}
                      </td>
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        {isSelf ? (
                          <span className="text-text-secondary/50">—</span>
                        ) : (
                          <>
                            <button
                              type="button"
                              onClick={() => openEmailModal(u)}
                              className="p-1 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer mr-1"
                              title="Đổi email tài khoản"
                            >
                              <Mail className="w-4 h-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmAction({ type: 'ROLE', target: u })}
                              className="p-1 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer mr-1"
                              title="Đổi vai trò"
                            >
                              <Shield className="w-4 h-4" />
                            </button>
                            {u.active_sessions > 0 && (
                              <button
                                type="button"
                                onClick={() => setConfirmAction({ type: 'REVOKE', target: u })}
                                className="p-1 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer mr-1"
                                title="Thu hồi phiên đăng nhập"
                              >
                                <LogOut className="w-4 h-4" />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() =>
                                setConfirmAction({
                                  type: isLocked ? 'UNLOCK' : 'LOCK',
                                  target: u,
                                })
                              }
                              className={`p-1 rounded transition-colors cursor-pointer mr-1 ${isLocked
                                ? 'text-text-secondary hover:text-status-positive hover:bg-emerald-500/10'
                                : 'text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10'
                                }`}
                              title={isLocked ? 'Mở khóa tài khoản' : 'Khóa tài khoản'}
                            >
                              {isLocked ? <Unlock className="w-4 h-4" /> : <Lock className="w-4 h-4" />}
                            </button>
                            <button
                              type="button"
                              onClick={() => openUserDetail(u)}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium text-accent-primary bg-accent-primary/10 hover:bg-accent-primary/20 transition-colors cursor-pointer"
                              title="Xem chi tiết"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              <span>Xem</span>
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {totalPages > 1 && (
          <div className="p-3 border-t border-border-subtle flex items-center justify-end gap-2 text-xs text-text-secondary">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              aria-label="Trang trước"
              className="p-2 sm:p-1.5 rounded border border-border-subtle bg-bg-surface text-text-secondary hover:text-text-primary hover:bg-bg-elevated disabled:opacity-40 cursor-pointer"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-semibold text-text-primary tabular-nums px-1">
              {page} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              aria-label="Trang sau"
              className="p-2 sm:p-1.5 rounded border border-border-subtle bg-bg-surface text-text-secondary hover:text-text-primary hover:bg-bg-elevated disabled:opacity-40 cursor-pointer"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>

      {/* Create User Modal */}
      <Modal
        isOpen={ENABLE_ADMIN_CREATE_USER && createOpen}
        onClose={() => setCreateOpen(false)}
        title="Thêm người dùng"
      >
        <form onSubmit={handleCreateUser} className="space-y-4">
          {createError && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {createError}
            </div>
          )}

          <Input
            label="Họ và tên"
            placeholder="Nhập họ và tên"
            value={newFullName}
            onChange={(e) => setNewFullName(e.target.value)}
            required
          />

          <Input
            label="Email"
            type="email"
            placeholder="Nhập địa chỉ email"
            value={newEmail}
            onChange={(e) => setNewEmail(e.target.value)}
            required
          />

          <Select
            label="Vai trò"
            value={newRole}
            onChange={(e) => setNewRole(e.target.value)}
          >
            <option value="USER">Người dùng</option>
            <option value="ADMIN">Quản trị viên</option>
          </Select>

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={creating}>
              Tạo tài khoản
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(emailTarget)}
        onClose={() => {
          if (!savingEmail) setEmailTarget(null);
        }}
        title="Đổi email tài khoản"
      >
        <form onSubmit={handleUpdateEmail} className="space-y-4">
          {emailError && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {emailError}
            </div>
          )}

          <Input
            label="Người dùng"
            value={emailTarget?.full_name || ''}
            disabled
          />

          <Input
            label="Địa chỉ email mới"
            type="email"
            placeholder="Nhập địa chỉ email mới"
            value={updatedEmail}
            onChange={(e) => setUpdatedEmail(e.target.value)}
            required
          />

          <p className="text-[11px] text-text-secondary">
            Sau khi lưu, toàn bộ phiên đăng nhập cũ của tài khoản này sẽ tự động thu hồi để bảo mật.
          </p>

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setEmailTarget(null)}
              disabled={savingEmail}
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={savingEmail}>
              Lưu email mới
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmModal
        isOpen={Boolean(confirmAction)}
        onClose={() => setConfirmAction(null)}
        onConfirm={handleConfirm}
        title={confirmConfig.title || ''}
        message={confirmConfig.message || ''}
        confirmLabel={confirmConfig.label || 'Xác nhận'}
        loading={submitting}
      />

      {detailUser && (
        <Modal
          isOpen={!!detailUser}
          onClose={() => setDetailUser(null)}
          title={`Chi tiết người dùng: ${detailUser.full_name || detailUser.email}`}
          size="lg"
        >
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 p-3 rounded-lg bg-bg-elevated border border-border-subtle text-xs">
              <div><span className="text-text-secondary">Email:</span> <span className="font-medium">{detailUser.email}</span></div>
              <div><span className="text-text-secondary">Vai trò:</span> <span className="font-medium">{detailUser.role === 'ADMIN' ? 'Quản trị viên' : 'Người dùng'}</span></div>
              <div><span className="text-text-secondary">Trạng thái:</span> <span className="font-medium">{detailUser.status === 'LOCKED' ? 'Đã khóa' : 'Hoạt động'}</span></div>
              <div><span className="text-text-secondary">Phiên hoạt động:</span> <span className="font-medium">{detailUser.active_sessions ?? 0}</span></div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setDetailUser(null);
                  setConfirmAction({ type: 'ROLE', target: detailUser });
                }}
              >
                <Shield className="w-3.5 h-3.5 mr-1.5" />
                {detailUser.role === 'ADMIN' ? 'Hạ xuống User' : 'Nâng cấp Admin'}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setDetailUser(null);
                  setConfirmAction({ type: detailUser.status === 'LOCKED' ? 'UNLOCK' : 'LOCK', target: detailUser });
                }}
              >
                {detailUser.status === 'LOCKED' ? <Unlock className="w-3.5 h-3.5 mr-1.5" /> : <Lock className="w-3.5 h-3.5 mr-1.5" />}
                {detailUser.status === 'LOCKED' ? 'Mở khóa tài khoản' : 'Khóa tài khoản'}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setDetailUser(null);
                  setConfirmAction({ type: 'REVOKE', target: detailUser });
                }}
              >
                <LogOut className="w-3.5 h-3.5 mr-1.5" />
                Thu hồi phiên
              </Button>
            </div>

            <div>
              <h4 className="text-xs font-semibold text-text-secondary uppercase mb-2">Nhật ký gần đây</h4>
              {logsLoading ? (
                <p className="text-xs text-text-secondary">Đang tải nhật ký...</p>
              ) : userLogs.length === 0 ? (
                <p className="text-xs text-text-secondary">Chưa có nhật ký hoạt động liên quan.</p>
              ) : (
                <div className="max-h-48 overflow-y-auto divide-y divide-border-subtle border border-border-subtle rounded-lg">
                  {userLogs.map((log, idx) => (
                    <div key={log.log_id || idx} className="p-2.5 text-xs flex justify-between gap-2">
                      <div>
                        <span className="font-semibold text-text-primary">{log.action}</span>
                        <span className="text-text-secondary ml-1.5">{log.detail}</span>
                      </div>
                      <span className="text-[11px] text-text-secondary shrink-0">{log.created_at ? new Date(log.created_at).toLocaleString('vi-VN') : ''}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};

export default AdminUsers;
