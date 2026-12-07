import React, { useState, useEffect } from 'react';
import { Search, Download, ChevronLeft, ChevronRight } from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatDate } from '../../utils/formatters';
import { Select } from '../../components/common/Select';
import { Button } from '../../components/common/Button';
import { DateRangePicker } from '../../components/common/DateRangePicker';
import { MobileCardsSkeleton, TableRowsSkeleton } from '../../components/common/Skeleton';

const ACTION_LABELS = {
  CREATE_USER: 'Tạo người dùng',
  CHANGE_EMAIL: 'Đổi email',
  LOCK_USER: 'Khóa tài khoản',
  UNLOCK_USER: 'Mở khóa tài khoản',
  CHANGE_ROLE: 'Đổi vai trò',
  REVOKE_SESSIONS: 'Thu hồi phiên',
  DELETE_USER: 'Xóa tài khoản',
  UPDATE_SETTINGS: 'Cập nhật cài đặt',
  CREATE_CATEGORY: 'Thêm danh mục',
  UPDATE_CATEGORY: 'Sửa danh mục',
  ARCHIVE_CATEGORY: 'Ẩn danh mục',
  RESTORE_CATEGORY: 'Khôi phục danh mục',
  DELETE_CATEGORY: 'Xóa danh mục',
  SEND_BROADCAST: 'Gửi thông báo',
  RECALL_BROADCAST: 'Thu hồi thông báo',
  RUN_RECURRING_JOB: 'Quét định kỳ',
};

export const AdminAuditLogs = () => {
  const { showToast } = useNotifications();
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const limit = 15;

  const [keyword, setKeyword] = useState('');
  const [debouncedKeyword, setDebouncedKeyword] = useState('');
  const [targetType, setTargetType] = useState('');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedKeyword(keyword);
      setPage(1);
    }, 350);
    return () => clearTimeout(t);
  }, [keyword]);

  useEffect(() => {
    const loadLogs = async () => {
      setLoading(true);
      try {
        const params = { page, limit };
        if (debouncedKeyword.trim()) params.keyword = debouncedKeyword.trim();
        if (targetType) params.target_type = targetType;
        if (fromDate) params.from_date = fromDate;
        if (toDate) params.to_date = toDate;

        const res = await api.get('/api/auth/admin/audit-logs', { params });
        setLogs(res.data?.items || []);
        setTotal(res.data?.total || 0);
      } catch (err) {
        console.error('Error loading audit logs:', err);
      } finally {
        setLoading(false);
      }
    };
    loadLogs();
  }, [page, debouncedKeyword, targetType, fromDate, toDate]);

  const handleExportCsv = async () => {
    setExporting(true);
    try {
      const params = {};
      if (debouncedKeyword.trim()) params.keyword = debouncedKeyword.trim();
      if (targetType) params.target_type = targetType;
      if (fromDate) params.from_date = fromDate;
      if (toDate) params.to_date = toDate;

      const response = await api.get('/api/auth/admin/audit-logs/export', {
        params,
        responseType: 'blob',
      });
      const blob = new Blob([response], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'FINPULSE_Nhat_Ky_Quan_Tri.csv';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      showToast('Không thể xuất nhật ký', err.message || 'Thất bại', 'ERROR');
    } finally {
      setExporting(false);
    }
  };

  const totalPages = Math.ceil(total / limit) || 1;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Nhật ký
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Lịch sử các thao tác quản trị đã thực hiện trên hệ thống.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          icon={Download}
          loading={exporting}
          className="self-start sm:self-auto"
          onClick={handleExportCsv}
        >
          Xuất CSV
        </Button>
      </div>

      {/* Filter Bar */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-3.5 text-xs">
        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-2.5">
          <div className="relative w-full md:w-80 shrink-0">
            <Search className="w-4 h-4 text-text-secondary absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              placeholder="Tìm theo email, đối tượng hoặc chi tiết..."
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              className="w-full h-10 sm:h-9 pl-8 pr-3 text-base sm:text-xs bg-bg-surface text-text-primary border border-border-subtle rounded transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20"
            />
          </div>

          <div className="grid grid-cols-2 sm:flex sm:flex-wrap sm:items-center gap-2">
            <Select
              value={targetType}
              onChange={(e) => {
                setTargetType(e.target.value);
                setPage(1);
              }}
              containerClassName="w-full sm:w-40"
              className="w-full h-10 sm:h-9 text-xs"
            >
              <option value="">Tất cả phân mục</option>
              <option value="USER">Người dùng</option>
              <option value="CATEGORY">Danh mục</option>
              <option value="BROADCAST">Thông báo</option>
              <option value="SYSTEM">Hệ thống</option>
            </Select>

            <DateRangePicker
              className="w-full sm:w-auto"
              fromDate={fromDate}
              toDate={toDate}
              onChange={(from, to) => {
                setFromDate(from);
                setToDate(to);
                setPage(1);
              }}
            />

            {(keyword || targetType || fromDate || toDate) && (
              <button
                type="button"
                onClick={() => {
                  setKeyword('');
                  setTargetType('');
                  setFromDate('');
                  setToDate('');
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

      {/* Logs Table */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg overflow-hidden shadow-xs">
        {/* Mobile View */}
        <div className="md:hidden divide-y divide-border-subtle">
          {loading ? (
            <MobileCardsSkeleton rows={5} />
          ) : logs.length === 0 ? (
            <div className="py-12 px-4 text-center text-xs text-text-secondary">
              Chưa có bản ghi nhật ký nào.
            </div>
          ) : (
            logs.map((log) => (
              <div key={log.log_id} className="p-3.5 space-y-1 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-text-primary truncate">
                    {ACTION_LABELS[log.action] || log.action}
                  </span>
                  <span className="text-[11px] text-text-secondary shrink-0 tabular-nums">
                    {formatDate(log.created_at, true)}
                  </span>
                </div>
                {log.target_label && (
                  <div className="text-text-primary truncate">{log.target_label}</div>
                )}
                <div className="text-[11px] text-text-secondary break-words">
                  {log.detail || '—'} &bull; {log.admin_email}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Desktop Table */}
        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-bg-elevated border-b border-border-subtle text-text-secondary uppercase text-[11px] font-semibold tracking-wider">
              <tr>
                <th className="py-3 px-4">Thời gian</th>
                <th className="py-3 px-4">Quản trị viên</th>
                <th className="py-3 px-4">Thao tác</th>
                <th className="py-3 px-4">Đối tượng</th>
                <th className="py-3 px-4">Chi tiết</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {loading ? (
                <TableRowsSkeleton rows={6} columns={5} />
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-12 text-center text-text-secondary">
                    Chưa có bản ghi nhật ký nào.
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.log_id} className="hover:bg-bg-elevated/60 transition-colors">
                    <td className="py-3 px-4 text-text-secondary whitespace-nowrap">
                      {formatDate(log.created_at, true)}
                    </td>
                    <td className="py-3 px-4 text-text-secondary">{log.admin_email}</td>
                    <td className="py-3 px-4 font-medium text-text-primary whitespace-nowrap">
                      {ACTION_LABELS[log.action] || log.action}
                    </td>
                    <td className="py-3 px-4 text-text-primary max-w-[200px] truncate">
                      {log.target_label || '—'}
                    </td>
                    <td className="py-3 px-4 text-text-secondary max-w-sm truncate">
                      {log.detail || '—'}
                    </td>
                  </tr>
                ))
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
    </div>
  );
};

export default AdminAuditLogs;
