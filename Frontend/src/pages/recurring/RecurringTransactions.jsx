import React, { useState, useEffect } from 'react';
import {
  Plus,
  Play,
  CheckCircle2,
} from 'lucide-react';
import api from '../../services/api';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { CurrencyInput } from '../../components/common/CurrencyInput';
import { Select } from '../../components/common/Select';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';

export const RecurringTransactions = () => {
  const { user } = useAuth();
  const [categories, setCategories] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [runningManual, setRunningManual] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');

  // Form
  const [type, setType] = useState('EXPENSE');
  const [categoryId, setCategoryId] = useState('');
  const [amount, setAmount] = useState('');
  const [frequency, setFrequency] = useState('MONTHLY');
  const [nextRunDate, setNextRunDate] = useState(new Date().toISOString().slice(0, 10));
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [cRes, rRes] = await Promise.all([
        api.get('/api/categories?format=flat'),
        api.get('/api/finance/recurring'),
      ]);
      setCategories(cRes.data || []);
      setRules(rRes.data || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!amount || Number(amount) <= 0) {
      setError('Số tiền phải lớn hơn 0');
      return;
    }
    if (!categoryId) {
      setError('Vui lòng chọn danh mục');
      return;
    }

    setSubmitting(true);
    setError('');

    try {
      await api.post('/api/finance/recurring', {
        category_id: categoryId,
        amount: Number(amount),
        type,
        frequency,
        next_run_date: nextRunDate,
        note,
      });

      await loadData();
      setModalOpen(false);
      setStatusMessage('Thêm quy tắc giao dịch định kỳ thành công!');
      setTimeout(() => setStatusMessage(''), 3000);
    } catch (err) {
      setError(err.message || 'Lỗi tạo lịch lặp');
    } finally {
      setSubmitting(false);
    }
  };

  const handleTriggerManualCron = async () => {
    setRunningManual(true);
    setStatusMessage('');
    try {
      const res = await api.post('/api/finance/recurring/execute-due');
      setStatusMessage(`Tiến trình quét tự động đã hoàn tất: ${res.data?.executed_count || 0} giao dịch đến hạn được tạo tự động!`);
    } catch (err) {
      setStatusMessage('Không thể thực thi quét định kỳ lúc này: ' + (err.message || 'Thất bại'));
    } finally {
      setRunningManual(false);
    }
  };

  const frequencyLabel = {
    DAILY: 'Hàng ngày',
    WEEKLY: 'Hàng tuần',
    MONTHLY: 'Hàng tháng',
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Giao dịch định kỳ
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Lập lịch tự động cho các khoản thu chi cố định theo chu kỳ.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            icon={Play}
            loading={runningManual}
            onClick={handleTriggerManualCron}
            title="Kích hoạt kiểm tra tác vụ tự động ngay lập tức"
          >
            Chạy quét định kỳ thủ công
          </Button>
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            onClick={() => {
              setAmount('');
              setNote('');
              setModalOpen(true);
            }}
          >
            Tạo quy tắc mới
          </Button>
        </div>
      </div>

      {statusMessage && (
        <div className="p-3 rounded bg-accent-primary/10 border border-accent-primary/30 text-xs text-text-primary flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-accent-primary shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Rules Table */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-bg-elevated border-b border-border-subtle text-text-secondary uppercase text-[11px] font-semibold tracking-wider">
              <tr>
                <th className="py-3 px-4">Ghi chú</th>
                <th className="py-3 px-4">Loại</th>
                <th className="py-3 px-4">Danh mục</th>
                <th className="py-3 px-4">Tần suất</th>
                <th className="py-3 px-4">Ngày chạy tiếp theo</th>
                <th className="py-3 px-4 text-right">Số tiền</th>
                <th className="py-3 px-4 text-right">Trạng thái</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-text-secondary">
                    Đang tải danh sách giao dịch định kỳ...
                  </td>
                </tr>
              ) : rules.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-text-secondary">
                    Chưa có quy tắc giao dịch định kỳ nào. Nhấn &ldquo;Tạo quy tắc mới&rdquo; để bắt đầu.
                  </td>
                </tr>
              ) : (
                rules.map((rule) => {
                  const isIncome = rule.type === 'INCOME';
                  const catName =
                    rule.category_name ||
                    categories.find((c) => c.category_id === rule.category_id)?.name ||
                    'Chưa phân loại';
                  return (
                    <tr key={rule.recurring_id} className="hover:bg-bg-elevated/60 transition-colors">
                      <td className="py-3 px-4 font-medium text-text-primary">
                        {rule.note || '—'}
                      </td>
                      <td className="py-3 px-4">
                        <Badge variant={isIncome ? 'positive' : 'negative'}>
                          {isIncome ? 'Thu nhập' : 'Chi tiêu'}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-text-secondary">
                        {catName}
                      </td>
                      <td className="py-3 px-4 font-medium text-text-primary">
                        {frequencyLabel[rule.frequency] || rule.frequency}
                      </td>
                      <td className="py-3 px-4 text-text-secondary tabular-nums">
                        {formatDate(rule.next_run_date)}
                      </td>
                      <td
                        className={`py-3 px-4 text-right font-semibold tabular-nums ${
                          isIncome ? 'text-status-positive' : 'text-status-negative'
                        }`}
                      >
                        {isIncome ? '+' : '-'}{formatCurrency(rule.amount, user?.currency)}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <Badge variant={rule.is_active ? 'positive' : 'neutral'}>
                          {rule.is_active ? 'Đang hoạt động' : 'Tạm dừng'}
                        </Badge>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Thiết lập giao dịch định kỳ mới"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {error && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {error}
            </div>
          )}

          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Loại giao dịch
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setType('EXPENSE')}
                className={`py-2 px-3 text-xs font-semibold rounded border cursor-pointer ${
                  type === 'EXPENSE'
                    ? 'bg-status-negative/15 text-status-negative border-status-negative/40'
                    : 'bg-bg-elevated text-text-secondary border-border-subtle'
                }`}
              >
                Chi tiêu cố định (-)
              </button>
              <button
                type="button"
                onClick={() => setType('INCOME')}
                className={`py-2 px-3 text-xs font-semibold rounded border cursor-pointer ${
                  type === 'INCOME'
                    ? 'bg-status-positive/15 text-status-positive border-status-positive/40'
                    : 'bg-bg-elevated text-text-secondary border-border-subtle'
                }`}
              >
                Thu nhập định kỳ (+)
              </button>
            </div>
          </div>

          <Input
            label="Ghi chú"
            placeholder="Ví dụ: Tiền thuê nhà, Tiền mạng, Lương..."
            value={note}
            onChange={(e) => setNote(e.target.value)}
            required
          />

          <CurrencyInput
            label="Số tiền phát sinh"
            placeholder="Ví dụ: 3.500.000"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            quickPresets
            required
          />

          <Select
            label="Danh mục liên quan"
            value={categoryId}
            emptyText="Chưa có danh mục nào"
            onChange={(e) => setCategoryId(e.target.value)}
            required
          >
            <option value="">
              {categories.filter((c) => c.type === type).length === 0
                ? '-- Chưa có danh mục nào --'
                : '-- Chọn danh mục --'}
            </option>
            {categories
              .filter((c) => c.type === type)
              .map((c) => (
                <option key={c.category_id} value={c.category_id}>
                  {c.parent_id ? `↳ ${c.name}` : c.name}
                </option>
              ))}
          </Select>

          <Select
            label="Tần suất lặp"
            value={frequency}
            onChange={(e) => setFrequency(e.target.value)}
          >
            <option value="MONTHLY">Hàng tháng</option>
            <option value="WEEKLY">Hàng tuần</option>
            <option value="DAILY">Hàng ngày</option>
          </Select>

          <Input
            label="Ngày bắt đầu chạy đầu tiên"
            type="date"
            value={nextRunDate}
            onChange={(e) => setNextRunDate(e.target.value)}
            required
          />

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              Lưu quy tắc lặp
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
