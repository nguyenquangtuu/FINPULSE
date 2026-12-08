import React, { useState, useEffect, useRef } from 'react';
import {
  PieChart as PieIcon,
  Plus,
  AlertTriangle,
  Calendar,
  Trash2,
  Edit2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { CurrencyInput } from '../../components/common/CurrencyInput';
import { Select } from '../../components/common/Select';
import { Modal } from '../../components/common/Modal';
import { ConfirmModal } from '../../components/common/ConfirmModal';
import { CardGridSkeleton } from '../../components/common/Skeleton';

const getCurrentMonthValue = () => {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
};

const BudgetMonthPicker = ({ value, onChange }) => {
  const [open, setOpen] = useState(false);
  const [activeYear, setActiveYear] = useState(() => Number(value.slice(0, 4)));
  const pickerRef = useRef(null);
  const triggerRef = useRef(null);
  const currentDate = new Date();
  const currentYear = currentDate.getFullYear();
  const currentMonth = currentDate.getMonth() + 1;
  const selectedYear = Number(value.slice(0, 4));
  const selectedMonth = Number(value.slice(5, 7));

  useEffect(() => {
    if (!open) return undefined;

    const handleOutsideClick = (event) => {
      if (!pickerRef.current?.contains(event.target)) setOpen(false);
    };
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };

    document.addEventListener('mousedown', handleOutsideClick);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  const selectMonth = (month) => {
    onChange(`${activeYear}-${String(month).padStart(2, '0')}`);
    setOpen(false);
    triggerRef.current?.focus();
  };

  return (
    <div ref={pickerRef} className="relative w-40 shrink-0">
      <button
        ref={triggerRef}
        type="button"
        aria-label={`Chọn tháng ngân sách, hiện tại Tháng ${selectedMonth}/${selectedYear}`}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => {
          setActiveYear(selectedYear);
          setOpen((wasOpen) => !wasOpen);
        }}
        className={`flex h-9 w-full items-center justify-between gap-2 rounded border bg-bg-surface px-3 text-left text-xs transition-colors cursor-pointer focus:outline-none ${
          open
            ? 'border-accent-primary ring-2 ring-accent-primary/20'
            : 'border-border-subtle hover:border-text-secondary/50'
        }`}
      >
        <span className="truncate text-text-primary font-medium">
          Tháng {selectedMonth}/{selectedYear}
        </span>
        <ChevronDown
          className={`h-4 w-4 shrink-0 text-text-secondary transition-transform ${
            open ? 'rotate-180 text-accent-primary' : ''
          }`}
        />
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Chọn tháng ngân sách"
          className="absolute left-0 sm:left-auto sm:right-0 top-full z-50 mt-2 w-64 rounded-lg border border-border-subtle bg-bg-surface p-3 shadow-xl"
        >
          <div className="mb-3 flex items-center justify-between">
            <button
              type="button"
              aria-label="Năm trước"
              disabled={activeYear <= 2000}
              onClick={() => setActiveYear((year) => year - 1)}
              className="rounded p-1.5 text-text-secondary transition-colors cursor-pointer hover:bg-bg-elevated hover:text-text-primary disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="text-sm font-semibold text-text-primary">{activeYear}</span>
            <button
              type="button"
              aria-label="Năm sau"
              disabled={activeYear >= currentYear}
              onClick={() => setActiveYear((year) => year + 1)}
              className="rounded p-1.5 text-text-secondary transition-colors cursor-pointer hover:bg-bg-elevated hover:text-text-primary disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
          <div className="grid grid-cols-3 gap-1.5" role="group" aria-label="Các tháng">
            {Array.from({ length: 12 }, (_, index) => {
              const month = index + 1;
              const isSelected = activeYear === selectedYear && month === selectedMonth;
              const isFuture =
                activeYear > currentYear ||
                (activeYear === currentYear && month > currentMonth);

              return (
                <button
                  key={month}
                  type="button"
                  aria-pressed={isSelected}
                  disabled={isFuture}
                  onClick={() => selectMonth(month)}
                  className={`rounded-md px-2 py-2 text-xs transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-accent-primary text-white font-medium'
                      : 'text-text-primary hover:bg-bg-elevated'
                  } disabled:cursor-not-allowed disabled:opacity-40`}
                >
                  Tháng {month}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};

export const Budgets = () => {
  const { user } = useAuth();
  const { showToast } = useNotifications();
  const [budgets, setBudgets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [alertThreshold, setAlertThreshold] = useState(80);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingBudget, setEditingBudget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const [historyBudgets, setHistoryBudgets] = useState([]);
  const [viewMonth, setViewMonth] = useState(getCurrentMonthValue);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState('');
  const historyRequestId = useRef(0);

  // Form states
  const [categoryId, setCategoryId] = useState('');
  const [amountLimit, setAmountLimit] = useState('');
  const [period, setPeriod] = useState('MONTH');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [bRes, cRes, pRes] = await Promise.all([
        api.get('/api/finance/budgets'),
        api.get('/api/categories?format=flat&type=EXPENSE&include_archived=true'),
        api.get('/api/notifications/preferences').catch(() => ({ data: null })),
      ]);
      setBudgets(bRes.data || []);
      setCategories(cRes.data || []);
      if (typeof pRes?.data?.alert_threshold === 'number') {
        setAlertThreshold(pRes.data.alert_threshold);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const openCreateModal = () => {
    setEditingBudget(null);
    setCategoryId('');
    setAmountLimit('');
    setPeriod('MONTH');
    setError('');
    setModalOpen(true);
  };

  const openEditModal = (b) => {
    setEditingBudget(b);
    setCategoryId(b.category_id || '');
    setAmountLimit(String(Math.round(b.amount_limit)));
    setPeriod(b.period || 'MONTH');
    setError('');
    setModalOpen(true);
  };

  const loadHistory = async (monthValue) => {
    const requestId = ++historyRequestId.current;
    setHistoryLoading(true);
    setHistoryError('');
    setHistoryBudgets([]);
    try {
      const [year, month] = monthValue.split('-');
      const response = await api.get(
        `/api/finance/budgets/history?year=${year}&month=${Number(month)}`
      );
      if (requestId === historyRequestId.current) {
        setHistoryBudgets(response.data || []);
      }
    } catch (err) {
      if (requestId === historyRequestId.current) {
        setHistoryError(err.message || 'Không thể tải lịch sử ngân sách');
      }
    } finally {
      if (requestId === historyRequestId.current) {
        setHistoryLoading(false);
      }
    }
  };

  const handleViewMonthChange = (monthValue) => {
    if (!monthValue) return;
    setViewMonth(monthValue);
    if (monthValue === getCurrentMonthValue()) {
      historyRequestId.current += 1;
      setHistoryBudgets([]);
      setHistoryError('');
      setHistoryLoading(false);
    } else {
      loadHistory(monthValue);
    }
  };

  const handleSaveBudget = async (e) => {
    e.preventDefault();
    if (!amountLimit || Number(amountLimit) <= 0) {
      setError('Hạn mức ngân sách phải lớn hơn 0');
      return;
    }

    setSubmitting(true);
    setError('');

    const payload = {
      category_id: categoryId || null,
      amount_limit: Number(amountLimit),
      period,
    };

    try {
      if (editingBudget) {
        await api.put(`/api/finance/budgets/${editingBudget.budget_id}`, payload);
      } else {
        await api.post('/api/finance/budgets', payload);
      }
      setModalOpen(false);
      setEditingBudget(null);
      setViewMonth(getCurrentMonthValue());
      showToast(editingBudget ? 'Đã cập nhật ngân sách' : 'Đã lưu ngân sách');
      loadData();
    } catch (err) {
      setError(err.message || 'Lỗi lưu thông tin ngân sách');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteBudget = (b) => {
    const cat = categories.find((c) => c.category_id === b.category_id);
    setDeleteTarget({
      budget_id: b.budget_id,
      name: cat ? cat.name : 'Tổng chi tiêu toàn hệ thống',
    });
  };

  const confirmDeleteBudget = async () => {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      await api.delete(`/api/finance/budgets/${deleteTarget.budget_id}`);
      setDeleteTarget(null);
      showToast('Đã xóa ngân sách');
      loadData();
    } catch (err) {
      showToast('Không thể xóa ngân sách', err.message || 'Thất bại', 'ERROR');
    } finally {
      setDeleting(false);
    }
  };

  const catMap = categories.reduce((acc, c) => {
    acc[c.category_id] = c;
    return acc;
  }, {});

  const currentMonthValue = getCurrentMonthValue();
  const isCurrentMonth = viewMonth === currentMonthValue;
  const displayedBudgets = isCurrentMonth ? budgets : historyBudgets;
  const displayedLoading = isCurrentMonth ? loading : historyLoading;

  const currentCycleLabel = (() => {
    const now = new Date();
    const start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    let end = new Date(start);

    if (period === 'WEEK') {
      start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
      end = new Date(start);
      end.setDate(start.getDate() + 6);
    } else if (period === 'YEAR') {
      start.setMonth(0, 1);
      end = new Date(now.getFullYear(), 11, 31);
    } else {
      start.setDate(1);
      end = new Date(now.getFullYear(), now.getMonth() + 1, 0);
    }

    const toDateString = (date) => {
      const year = date.getFullYear();
      const month = String(date.getMonth() + 1).padStart(2, '0');
      const day = String(date.getDate()).padStart(2, '0');
      return `${year}-${month}-${day}`;
    };

    return `${formatDate(toDateString(start))} – ${formatDate(toDateString(end))}`;
  })();

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Hạn mức ngân sách
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Chọn tháng để xem hạn mức và chi tiêu ngay tại đây.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <BudgetMonthPicker
            value={viewMonth}
            onChange={handleViewMonthChange}
          />
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            onClick={openCreateModal}
          >
            Thiết lập ngân sách mới
          </Button>
        </div>
      </div>

      {/* Budgets Grid */}
      {displayedLoading ? (
        <CardGridSkeleton count={3} columns={3} />
      ) : !isCurrentMonth && historyError ? (
        <p className="rounded-lg border border-status-negative/30 bg-status-negative/10 p-3 text-xs text-status-negative">
          {historyError}
        </p>
      ) : displayedBudgets.length === 0 ? (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-12 text-center">
          <PieIcon className="w-10 h-10 text-text-secondary/40 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-text-primary">
            {isCurrentMonth
              ? 'Chưa có ngân sách nào được thiết lập'
              : 'Không có kỳ ngân sách kết thúc trong tháng đã chọn'}
          </h3>
          <p className="text-xs text-text-secondary mt-1 max-w-sm mx-auto">
            {isCurrentMonth
              ? 'Hãy đặt hạn mức chi tiêu tổng thể hoặc theo danh mục để kiểm soát tài chính tốt hơn.'
              : 'Thử chọn tháng khác để xem các kỳ ngân sách đã lưu.'}
          </p>
          {isCurrentMonth && (
            <Button
              variant="primary"
              size="sm"
              className="mt-4"
              icon={Plus}
              onClick={openCreateModal}
            >
              Tạo ngân sách đầu tiên
            </Button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {displayedBudgets.map((b) => {
            const cat = catMap[b.category_id];
            const pct = b.percentage || 0;
            const isOver = pct >= 100;
            const isWarning = alertThreshold < 100 && pct >= alertThreshold && pct < 100;

            return (
              <div
                key={b.cycle_id || b.budget_id}
                className={`bg-bg-surface border rounded-lg p-5 flex flex-col justify-between transition-colors shadow-xs ${
                  isOver
                    ? 'border-status-negative/40'
                    : isWarning
                    ? 'border-status-warning/40'
                    : 'border-border-subtle'
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <h3 className="text-sm font-semibold text-text-primary flex items-center gap-1.5 truncate">
                        <span
                          className="w-2.5 h-2.5 rounded-full shrink-0"
                          style={{ backgroundColor: cat?.color || '#3B82F6' }}
                        />
                        <span className="truncate">
                          {cat ? cat.name : 'Tổng chi tiêu toàn hệ thống'}
                        </span>
                      </h3>
                      <div className="text-[11px] text-text-secondary mt-1 flex flex-wrap items-center gap-1">
                        <Calendar className="w-3 h-3 shrink-0" />
                        <span>
                          {formatDate(b.start_date)} &ndash; {formatDate(b.end_date)}
                        </span>
                        <span className="ml-1 rounded bg-bg-elevated px-1.5 py-0.5 text-[10px]">
                          {b.period === 'WEEK' ? 'Tuần' : b.period === 'YEAR' ? 'Năm' : 'Tháng'}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <span
                        className={`text-xs font-bold px-2 py-0.5 rounded-sm tabular-nums ${
                          isOver
                            ? 'bg-status-negative/15 text-status-negative'
                            : isWarning
                            ? 'bg-status-warning/15 text-status-warning'
                            : 'bg-status-positive/15 text-status-positive'
                        }`}
                      >
                        {pct}%
                      </span>

                      {isCurrentMonth && (
                        <div className="flex items-center gap-0.5 sm:gap-1 pl-1.5 border-l border-border-subtle">
                          <button
                            type="button"
                            onClick={() => openEditModal(b)}
                            className="text-text-secondary hover:text-accent-primary p-2 sm:p-1.5 rounded hover:bg-bg-elevated transition-colors cursor-pointer"
                            title="Chỉnh sửa hạn mức ngân sách"
                          >
                            <Edit2 className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteBudget(b)}
                            className="text-text-secondary hover:text-status-negative p-2 sm:p-1.5 rounded hover:bg-bg-elevated transition-colors cursor-pointer"
                            title="Xóa ngân sách này"
                          >
                            <Trash2 className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                          </button>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Numbers */}
                  <div className="mt-4 flex items-baseline justify-between gap-2">
                    <div className="min-w-0">
                      <span className="text-[11px] text-text-secondary block">Đã chi tiêu</span>
                      <span className="text-base font-bold text-text-primary tabular-nums block truncate">
                        {formatCurrency(b.spent_amount, user?.currency)}
                      </span>
                    </div>
                    <div className="text-right min-w-0">
                      <span className="text-[11px] text-text-secondary block">Hạn mức</span>
                      <span className="text-xs font-semibold text-text-secondary tabular-nums block truncate">
                        {formatCurrency(b.amount_limit, user?.currency)}
                      </span>
                    </div>
                  </div>

                  {/* Semantic Progress Bar */}
                  <div className="mt-3 h-2 w-full bg-bg-main rounded-full overflow-hidden border border-border-subtle">
                    <div
                      className={`h-full transition-all duration-300 rounded-full ${
                        isOver
                          ? 'bg-status-negative'
                          : isWarning
                          ? 'bg-status-warning'
                          : 'bg-status-positive'
                      }`}
                      style={{ width: `${Math.min(100, pct)}%` }}
                    />
                  </div>
                </div>

                {/* Footer status notice */}
                <div className="mt-4 pt-3 border-t border-border-subtle flex items-center justify-between text-xs">
                  <span className="text-text-secondary">
                    Còn lại:{' '}
                    <strong className="text-text-primary tabular-nums">
                      {formatCurrency(b.remaining_amount, user?.currency)}
                    </strong>
                  </span>

                  {isOver ? (
                    <span className="text-status-negative font-medium flex items-center gap-1">
                      <AlertTriangle className="w-3.5 h-3.5" /> Bội chi!
                    </span>
                  ) : isWarning ? (
                    <span className="text-status-warning font-medium">Cảnh báo</span>
                  ) : (
                    <span className="text-status-positive font-medium">An toàn</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create / Edit Budget Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingBudget ? 'Chỉnh sửa hạn mức ngân sách' : 'Thiết lập hạn mức ngân sách'}
      >
        <form onSubmit={handleSaveBudget} className="space-y-4">
          {error && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {error}
            </div>
          )}

          <Select
            label="Áp dụng cho danh mục"
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
          >
            <option value="">-- Toàn bộ chi tiêu (Tổng thể) --</option>
            {categories
              .filter((c) => !c.is_archived || c.category_id === categoryId)
              .map((c) => (
                <option key={c.category_id} value={c.category_id}>
                  {c.parent_id ? `↳ ${c.name}` : c.name}
                </option>
              ))}
          </Select>

          <CurrencyInput
            label="Hạn mức tối đa"
            placeholder="Ví dụ: 3.000.000"
            value={amountLimit}
            onChange={(e) => setAmountLimit(e.target.value)}
            quickPresets
            required
          />

          <Select
            label="Chu kỳ ngân sách"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
          >
            <option value="MONTH">Hàng tháng</option>
            <option value="WEEK">Hàng tuần</option>
            <option value="YEAR">Hàng năm</option>
          </Select>

          <div className="rounded-lg border border-border-subtle bg-bg-elevated px-3 py-2.5">
            <p className="text-[11px] text-text-secondary">Kỳ hiện tại áp dụng</p>
            <p className="mt-0.5 text-sm font-semibold text-text-primary">{currentCycleLabel}</p>
            <p className="mt-1 text-[11px] text-text-secondary">
              Kỳ tự cập nhật theo tuần, tháng hoặc năm; bạn không cần sửa ngày.
            </p>
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              {editingBudget ? 'Cập nhật ngân sách' : 'Lưu ngân sách'}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmModal
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={confirmDeleteBudget}
        title="Xóa ngân sách"
        message={`Bạn có chắc chắn muốn xóa ngân sách "${deleteTarget?.name || ''}"?`}
        confirmLabel="Xóa ngân sách"
        loading={deleting}
      />
    </div>
  );
};
