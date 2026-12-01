import React, { useState, useEffect } from 'react';
import {
  Wallet,
  Building2,
  Smartphone,
  PiggyBank,
  CreditCard,
  AlertCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Input } from '../common/Input';
import { CurrencyInput } from '../common/CurrencyInput';
import { Select } from '../common/Select';

export const WALLET_TYPE_OPTIONS = [
  { value: 'CASH', label: 'Tiền mặt' },
  { value: 'BANK', label: 'Tài khoản Ngân hàng' },
  { value: 'E_WALLET', label: 'Ví điện tử (MoMo, ZaloPay...)' },
  { value: 'SAVINGS', label: 'Sổ tiết kiệm' },
  { value: 'OTHER', label: 'Khác' },
];

export const WALLET_ICONS = {
  Wallet,
  Building2,
  Smartphone,
  PiggyBank,
  CreditCard,
};

export const WALLET_COLOR_PRESETS = [
  '#10B981',
  '#3B82F6',
  '#EC4899',
  '#F59E0B',
  '#8B5CF6',
  '#6366F1',
  '#14B8A6',
];

/**
 * Reusable modal for creating or editing a wallet/account.
 */
export const WalletFormModal = ({
  isOpen,
  onClose,
  onSuccess,
  editingWallet = null,
  defaultIsDefault = false,
}) => {
  const [name, setName] = useState('');
  const [walletType, setWalletType] = useState('CASH');
  const [initialBalance, setInitialBalance] = useState('');
  const [color, setColor] = useState('#10B981');
  const [icon, setIcon] = useState('Wallet');
  const [isDefault, setIsDefault] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen) return;
    if (editingWallet) {
      setName(editingWallet.name || '');
      setWalletType(editingWallet.wallet_type || 'CASH');
      setInitialBalance(String(Math.round(editingWallet.initial_balance || 0)));
      setColor(editingWallet.color || '#10B981');
      setIcon(editingWallet.icon || 'Wallet');
      setIsDefault(Boolean(editingWallet.is_default));
    } else {
      setName('');
      setWalletType('CASH');
      setInitialBalance('');
      setColor('#10B981');
      setIcon('Wallet');
      setIsDefault(defaultIsDefault);
    }
    setError('');
  }, [isOpen, editingWallet, defaultIsDefault]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    e.stopPropagation();

    if (!name.trim()) {
      setError('Vui lòng nhập tên ví / tài khoản');
      return;
    }

    setSubmitting(true);
    setError('');

    try {
      let savedWallet = null;
      if (editingWallet) {
        const res = await api.put(`/api/finance/wallets/${editingWallet.wallet_id}`, {
          name: name.trim(),
          wallet_type: walletType,
          color,
          icon,
          is_default: isDefault,
        });
        savedWallet = res.data;
      } else {
        const res = await api.post('/api/finance/wallets', {
          name: name.trim(),
          wallet_type: walletType,
          initial_balance: Number(initialBalance) || 0,
          currency: 'VND',
          color,
          icon,
          is_default: isDefault,
        });
        savedWallet = res.data;
      }
      await onSuccess?.(savedWallet);
      onClose?.();
    } catch (err) {
      setError(err.message || 'Không thể lưu ví tài khoản');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={editingWallet ? 'Chỉnh sửa ví tài chính' : 'Thêm ví tài chính mới'}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-center gap-1.5">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Tên ví / Tài khoản <span className="text-status-negative">*</span>
          </label>
          <Input
            type="text"
            placeholder="Ví dụ: Tiền mặt, Vietcombank, Ví MoMo..."
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
        </div>

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Loại ví / Nguồn tiền
          </label>
          <Select
            value={walletType}
            onChange={(e) => setWalletType(e.target.value)}
            options={WALLET_TYPE_OPTIONS}
          />
        </div>

        {!editingWallet && (
          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Số dư ban đầu (VNĐ)
            </label>
            <CurrencyInput
              placeholder="0"
              value={initialBalance}
              onChange={(val) => setInitialBalance(val)}
            />
            <p className="text-[11px] text-text-secondary mt-1">
              Số tiền thực tế hiện có trong ví tại thời điểm tạo.
            </p>
          </div>
        )}

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Biểu tượng đại diện
          </label>
          <div className="flex items-center gap-2">
            {Object.keys(WALLET_ICONS).map((iconKey) => {
              const Icn = WALLET_ICONS[iconKey];
              return (
                <button
                  key={iconKey}
                  type="button"
                  onClick={() => setIcon(iconKey)}
                  className={`p-2 rounded border transition-colors cursor-pointer ${
                    icon === iconKey
                      ? 'border-accent-primary bg-accent-primary/10 text-accent-primary'
                      : 'border-border-subtle text-text-secondary hover:border-text-primary'
                  }`}
                >
                  <Icn className="w-4 h-4" />
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Mã màu hiển thị
          </label>
          <div className="flex items-center gap-2">
            {WALLET_COLOR_PRESETS.map((hex) => (
              <button
                key={hex}
                type="button"
                onClick={() => setColor(hex)}
                className={`w-6 h-6 rounded-full border-2 transition-transform cursor-pointer ${
                  color === hex ? 'scale-110 border-text-primary shadow-xs' : 'border-transparent'
                }`}
                style={{ backgroundColor: hex }}
              />
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 pt-1">
          <input
            type="checkbox"
            id="wallet_form_is_default"
            checked={isDefault}
            onChange={(e) => setIsDefault(e.target.checked)}
            className="rounded border-border-subtle text-accent-primary focus:ring-accent-primary"
          />
          <label htmlFor="wallet_form_is_default" className="text-xs text-text-primary cursor-pointer">
            Đặt làm ví mặc định khi ghi nhận chi tiêu & thu nhập
          </label>
        </div>

        <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
          <Button type="button" variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          <Button type="submit" variant="primary" loading={submitting}>
            {editingWallet ? 'Cập nhật ví' : 'Tạo ví mới'}
          </Button>
        </div>
      </form>
    </Modal>
  );
};
