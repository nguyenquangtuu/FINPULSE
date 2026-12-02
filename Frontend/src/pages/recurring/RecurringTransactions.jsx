import React, { useState, useEffect, useMemo } from 'react';
import {
  Repeat,
  Plus,
  Clock,
  Play,
  CheckCircle2,
  Edit2,
  Trash2,
  PauseCircle,
  PlayCircle,
  Wallet,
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

const FREQUENCY_LABEL = {
  DAILY: 'Hàng ngày',
  WEEKLY: 'Hàng tuần',
  MONTHLY: 'Hàng tháng',
};

export const RecurringTransactions = () => {
  const { user } = useAuth();
  const [rules, setRules] = useState([]);
  const [categories, setCategories] = useState([]);
  const [wallets, setWallets] = useState([]);
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState(null);
  const [runningManual, setRunningManual] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');

  // Form state
  const [type, setType] = useState('EXPENSE');
  const [categoryId, setCategoryId] = useState('');
  const [walletId, setWalletId] = useState('');
  const [amount, setAmount] = useState('');
  const [frequency, setFrequency] = useState('MONTHLY');
  const [nextRunDate, setNextRunDate] = useState(new Date().toISOString().slice(0, 10));
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [rRes, cRes, wRes] = await Promise.allSettled([
        api.get('/api/finance/recurring'),
        api.get('/api/categories?format=flat'),
        api.get('/api/finance/wallets'),
      ]);
      if (rRes.status === 'fulfilled') {
        setRules(rRes.value.data || []);
      }
      if (cRes.status === 'fulfilled') {
        setCategories(cRes.value.data || []);
      }
      if (wRes.status === 'fulfilled') {
        setWallets(wRes.value.data?.wallets || []);
      }
    } catch (err) {
      console.error('Error loading recurring rules:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const categoryMap = useMemo(
    () =>
      categories.reduce((acc, c) => {
        acc[c.category_id] = c;
        return acc;
      }, {}),
    [categories]
  );

  const walletMap = useMemo(
    () =>
      wallets.reduce((acc, w) => {
        acc[w.wallet_id] = w;
        return acc;
      }, {}),
    [wallets]
  );

  const filteredCategories = useMemo(
    () => categories.filter((c) => c.type === type),
    [categories, type]
  );

  const openCreateModal = () => {
    setEditingRule(null);
    setType('EXPENSE');
    setCategoryId('');
    setWalletId('');
    setAmount('');
    setFrequency('MONTHLY');
    setNextRunDate(new Date().toISOString().slice(0, 10));
    setNote('');
    setError('');
    setModalOpen(true);
  };

  const openEditModal = (rule) => {
    setEditingRule(rule);
    setType(rule.type || 'EXPENSE');
    setCategoryId(rule.category_id || '');
    setWalletId(rule.wallet_id || '');
    setAmount(String(Math.round(Number(rule.amount) || 0)));
    setFrequency(rule.frequency || 'MONTHLY');
    setNextRunDate(String(rule.next_run_date || '').slice(0, 10));
    setNote(rule.note || '');
    setError('');
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (submitting) return;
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

    const payload = {
      category_id: categoryId,
      wallet_id: walletId || null,
      amount: Number(amount),
      type,
      frequency,
      next_run_date: nextRunDate,
      note: note.trim(),
    };

    try {
      if (editingRule) {
        const res = await api.put(`/api/finance/recurring/${editingRule.recurring_id}`, payload);
        setRules((prev) =>
          prev.map((r) => (r.recurring_id === editingRule.recurring_id ? res.data : r))
        );
        setStatusMessage('Đã cập nhật lịch giao dịch định kỳ.');
      } else {
        const res = await api.post('/api/finance/recurring', payload);
        setRules((prev) => [res.data, ...prev]);
        setStatusMessage('Đã thêm lịch giao dịch định kỳ mới.');
      }
      setModalOpen(false);
      setTimeout(() => setStatusMessage(''), 4000);
    } catch (err) {
      setError(err.message || 'Không thể lưu giao dịch định kỳ');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleActive = async (rule) => {
    try {
      const res = await api.put(`/api/finance/recurring/${rule.recurring_id}`, {
        is_active: !rule.is_active,
      });
      setRules((prev) =>
        prev.map((r) => (r.recurring_id === rule.recurring_id ? res.data : r))
      );
      setStatusMessage(
        res.data?.is_active
          ? 'Đã kích hoạt lại lịch giao dịch định kỳ.'
          : 'Đã tạm dừng lịch giao dịch định kỳ.'
      );
      setTimeout(() => setStatusMessage(''), 3000);
    } catch (err) {
      alert(err.message || 'Không thể cập nhật trạng thái');
    }
  };

  const handleDelete = async (rule) => {
    if (!window.confirm(`Xóa lịch giao dịch định kỳ "${rule.note || 'này'}"?`)) return;
    try {
      await api.delete(`/api/finance/recurring/${rule.recurring_id}`);
      setRules((prev) => prev.filter((r) => r.recurring_id !== rule.recurring_id));
      setStatusMessage('Đã xóa lịch giao dịch định kỳ.');
      setTimeout(() => setStatusMessage(''), 3000);
    } catch (err) {
      alert(err.message || 'Không thể xóa lịch giao dịch định kỳ');
    }
  };

  const handleTriggerManualCron = async () => {
    if (runningManual) return;
    setRunningManual(true);
    setStatusMessage('');
    try {
      const res = await api.post('/api/finance/recurring/execute-due');
      const count = res.data?.executed_count || 0;
      setStatusMessage(
        count > 0
          ? `Đã tạo tự động ${count} giao dịch đến hạn và cập nhật ngày chạy kế tiếp.`
          : 'Hiện chưa có giao dịch định kỳ nào đến hạn thực thi hôm nay.'
      );
      await loadData();
    } catch (err) {
      setStatusMessage('Không thể thực thi quét định kỳ lúc này: ' + (err.message || 'Thất bại'));
    } finally {
      setRunningManual(false);
    }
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
            Thiết lập các khoản thu chi cố định (tiền thuê nhà, internet, lương...) để hệ thống tự động ghi nhận đúng chu kỳ.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            icon={Play}
            loading={runningManual}
            onClick={handleTriggerManualCron}
            title="Kiểm tra và ghi nhận ngay các khoản định kỳ đã đến hạn"
          >
            Chạy kỳ đến hạn
          </Button>
          <Button variant="primary" size="sm" icon={Plus} onClick={openCreateModal}>
            Thêm lịch định kỳ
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
        {loading ? (
          <div className="py-12 text-center text-xs text-text-secondary">
            Đang tải danh sách giao dịch định kỳ...
          </div>
        ) : rules.length === 0 ? (
          <div className="py-14 px-4 text-center">
            <Repeat className="w-10 h-10 text-text-secondary/40 mx-auto mb-3" />
            <h3 className="text-sm font-semibold text-text-primary">
              Chưa có lịch giao dịch định kỳ nào
            </h3>
            <p className="text-xs text-text-secondary mt-1 max-w-md mx-auto">
              Tạo lịch thu chi định kỳ theo ngày, tuần hoặc tháng để hệ thống tự động hạch toán mà không cần nhập tay lại.
            </p>
            <Button variant="primary" size="sm" className="mt-4" icon={Plus} onClick={openCreateModal}>
              Tạo lịch đầu tiên
            </Button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-bg-elevated border-b border-border-subtle text-text-secondary uppercase text-[11px] font-semibold tracking-wider">
                <tr>
                  <th className="py-3 px-4">Tên khoản / Ghi chú</th>
                  <th className="py-3 px-4">Loại</th>
                  <th className="py-3 px-4">Danh mục</th>
                  <th className="py-3 px-4">Ví áp dụng</th>
                  <th className="py-3 px-4">Tần suất</th>
                  <th className="py-3 px-4">Kỳ chạy tiếp theo</th>
                  <th className="py-3 px-4 text-right">Số tiền</th>
                  <th className="py-3 px-4 text-center">Trạng thái</th>
                  <th className="py-3 px-4 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {rules.map((rule) => {
                  const isIncome = rule.type === 'INCOME';
                  const catName = categoryMap[rule.category_id]?.name || 'Danh mục';
                  const walletObj = rule.wallet_id ? walletMap[rule.wallet_id] : null;
                  return (
                    <tr key={rule.recurring_id} className="hover:bg-bg-elevated/60 transition-colors">
                      <td className="py-3 px-4 font-medium text-text-primary">
                        {rule.note || catName}
                      </td>
                      <td className="py-3 px-4">
                        <Badge variant={isIncome ? 'positive' : 'negative'}>
                          {isIncome ? 'Thu nhập' : 'Chi tiêu'}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-text-secondary">{catName}</td>
                      <td className="py-3 px-4 text-text-secondary">
                        <span className="inline-flex items-center gap-1">
                          <Wallet className="w-3.5 h-3.5 text-text-secondary/70" />
                          {walletObj ? walletObj.name : 'Ví mặc định'}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <span className="inline-flex items-center gap-1 font-medium text-text-primary">
                          <Clock className="w-3.5 h-3.5 text-text-secondary" />
                          {FREQUENCY_LABEL[rule.frequency] || rule.frequency}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-text-secondary tabular-nums">
                        {formatDate(rule.next_run_date)}
                      </td>
                      <td
                        className={`py-3 px-4 text-right font-semibold tabular-nums ${
                          isIncome ? 'text-status-positive' : 'text-status-negative'
                        }`}
                      >
                        {isIncome ? '+' : '-'}
                        {formatCurrency(rule.amount, user?.currency)}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <Badge variant={rule.is_active ? 'positive' : 'neutral'}>
                          {rule.is_active ? 'Đang chạy' : 'Tạm dừng'}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => handleToggleActive(rule)}
                            className="p-1.5 rounded text-text-secondary hover:text-accent-primary hover:bg-bg-elevated transition-colors cursor-pointer"
                            title={rule.is_active ? 'Tạm dừng' : 'Kích hoạt lại'}
                          >
                            {rule.is_active ? (
                              <PauseCircle className="w-4 h-4" />
                            ) : (
                              <PlayCircle className="w-4 h-4 text-status-positive" />
                            )}
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditModal(rule)}
                            className="p-1.5 rounded text-text-secondary hover:text-accent-primary hover:bg-bg-elevated transition-colors cursor-pointer"
                            title="Chỉnh sửa"
                          >
                            <Edit2 className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDelete(rule)}
                            className="p-1.5 rounded text-text-secondary hover:text-status-negative hover:bg-bg-elevated transition-colors cursor-pointer"
                            title="Xóa lịch định kỳ"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create / Edit Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingRule ? 'Cập nhật giao dịch định kỳ' : 'Thiết lập giao dịch định kỳ mới'}
      >
        <form onSubmit={handleSave} className="space-y-4">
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
                onClick={() => {
                  setType('EXPENSE');
                  if (categoryMap[categoryId]?.type !== 'EXPENSE') setCategoryId('');
                }}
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
                onClick={() => {
                  setType('INCOME');
                  if (categoryMap[categoryId]?.type !== 'INCOME') setCategoryId('');
                }}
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
            label="Tên khoản / Mô tả"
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
              {filteredCategories.length === 0 ? '-- Chưa có danh mục nào --' : '-- Chọn danh mục --'}
            </option>
            {filteredCategories.map((c) => (
              <option key={c.category_id} value={c.category_id}>
                {c.parent_id ? `↳ ${c.name}` : c.name}
              </option>
            ))}
          </Select>

          <Select
            label="Ví / Tài khoản áp dụng"
            value={walletId}
            onChange={(e) => setWalletId(e.target.value)}
          >
            <option value="">Ví mặc định của hệ thống</option>
            {wallets.map((w) => (
              <option key={w.wallet_id} value={w.wallet_id}>
                {w.name} ({formatCurrency(w.balance, user?.currency || 'VND')})
              </option>
            ))}
          </Select>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Select
              label="Tần suất"
              value={frequency}
              onChange={(e) => setFrequency(e.target.value)}
            >
              <option value="MONTHLY">Hàng tháng (Monthly)</option>
              <option value="WEEKLY">Hàng tuần (Weekly)</option>
              <option value="DAILY">Hàng ngày (Daily)</option>
            </Select>

            <Input
              label="Ngày chạy tiếp theo"
              type="date"
              value={nextRunDate}
              onChange={(e) => setNextRunDate(e.target.value)}
              required
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              {editingRule ? 'Cập nhật' : 'Lưu lịch định kỳ'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
