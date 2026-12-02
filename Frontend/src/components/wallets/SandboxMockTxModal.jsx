import React, { useState, useEffect } from 'react';
import { Zap, AlertCircle } from 'lucide-react';
import api from '../../services/api';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Input } from '../common/Input';
import { CurrencyInput } from '../common/CurrencyInput';
import { Select } from '../common/Select';
import { BankLogo } from './BankLogo';

const QUICK_PRESETS = [
  { label: 'Thu lương', type: 'in', amount: '12000000', content: 'Chuyen khoan tra luong thang' },
  { label: 'Cà phê', type: 'out', amount: '55000', content: 'Thanh toan Highlands Coffee' },
  { label: 'Ăn uống', type: 'out', amount: '185000', content: 'GrabFood dat com trua' },
  { label: 'Tiền điện', type: 'out', amount: '650000', content: 'Thanh toan hoa don tien dien EVN' },
];

export const SandboxMockTxModal = ({ isOpen, onClose, connection, onSuccess }) => {
  const [transferType, setTransferType] = useState('in');
  const [amount, setAmount] = useState('150000');
  const [content, setContent] = useState('Chuyen khoan ngan hang');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      setTransferType('out');
      setAmount('85000');
      setContent('Thanh toan Highlands Coffee');
      setError('');
    }
  }, [isOpen]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!connection?.connection_id) return;
    if (!amount || Number(amount) <= 0) {
      setError('Số tiền giao dịch phải lớn hơn 0');
      return;
    }

    setSubmitting(true);
    setError('');
    try {
      await api.post('/api/bankhub/sandbox/mock-transaction', {
        connection_id: connection.connection_id,
        transfer_type: transferType,
        amount: Number(amount),
        content: content.trim() || 'Giao dich ngan hang Sandbox',
      });
      await onSuccess?.();
      onClose?.();
    } catch (err) {
      setError(err.message || 'Không thể giả lập giao dịch Sandbox');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Giả lập biến động số dư — ${connection?.bank_brand || 'Ngân hàng'}`}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-center gap-1.5">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="text-xs text-text-secondary bg-bg-elevated p-2.5 rounded border border-border-subtle flex items-center gap-2.5">
          <BankLogo brand={connection?.bank_brand} size="sm" />
          <div>
            Tài khoản: <strong className="text-text-primary">{connection?.bank_brand} ({connection?.account_number_masked})</strong>
          </div>
        </div>

        <div>
          <span className="text-[11px] font-medium text-text-secondary block mb-1.5">Mẫu nhanh (Auto-categorize test):</span>
          <div className="flex flex-wrap gap-1.5">
            {QUICK_PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => {
                  setTransferType(p.type);
                  setAmount(p.amount);
                  setContent(p.content);
                }}
                className="px-2.5 py-1 text-[11px] rounded border border-border-subtle bg-bg-surface hover:border-accent-primary text-text-primary transition-colors cursor-pointer"
              >
                {p.label} ({p.type === 'in' ? '+' : '-'}{Number(p.amount).toLocaleString('vi-VN')}đ)
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Loại biến động
          </label>
          <Select
            value={transferType}
            onChange={(e) => setTransferType(e.target.value)}
            options={[
              { value: 'in', label: 'Tiền vào (+ Thu nhập)' },
              { value: 'out', label: 'Tiền ra (- Chi tiêu)' },
            ]}
          />
        </div>

        <div>
          <CurrencyInput
            label="Số tiền (VNĐ)"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            quickPresets
            required
          />
        </div>

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Nội dung chuyển khoản
          </label>
          <Input
            type="text"
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="VD: Thanh toan an uong, Luong thang..."
            required
          />
        </div>

        <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
          <Button type="button" variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          <Button type="submit" variant="primary" icon={Zap} loading={submitting}>
            Bắn giao dịch Sandbox
          </Button>
        </div>
      </form>
    </Modal>
  );
};
