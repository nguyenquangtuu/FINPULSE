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
import { useNotifications } from '../../contexts/NotificationContext';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Input } from '../common/Input';
import { CurrencyInput } from '../common/CurrencyInput';
import { Select } from '../common/Select';
import { AccountNumberBadge } from './AccountNumberBadge';
import { sanitizeAccountNumber } from '../../utils/accountNumber';

export const WALLET_TYPE_OPTIONS = [
  { value: 'CASH', label: 'Tiền mặt' },
  { value: 'BANK', label: 'Ngân hàng' },
  { value: 'E_WALLET', label: 'Ví điện tử' },
  { value: 'SAVINGS', label: 'Sổ tiết kiệm' },
  { value: 'OTHER', label: 'Khác' },
];

/** Hai loại ví cần chọn thương hiệu (ngân hàng / ví điện tử) và hiển thị logo. */
export const PROVIDER_WALLET_TYPES = ['BANK', 'E_WALLET'];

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
  const { showToast } = useNotifications();
  const [name, setName] = useState('');
  const [walletType, setWalletType] = useState('CASH');
  const [initialBalance, setInitialBalance] = useState('');
  const [color, setColor] = useState('#10B981');
  const [icon, setIcon] = useState('Wallet');
  const [accountNumber, setAccountNumber] = useState('');
  const [isDefault, setIsDefault] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const isProviderType = PROVIDER_WALLET_TYPES.includes(walletType);

  useEffect(() => {
    if (!isOpen) return;
    if (editingWallet) {
      const savedType = editingWallet.wallet_type || 'CASH';
      setName(editingWallet.name || '');
      setWalletType(savedType);
      setInitialBalance(String(Math.round(editingWallet.initial_balance || 0)));
      setColor(editingWallet.color || '#10B981');
      setIcon(editingWallet.icon && WALLET_ICONS[editingWallet.icon] ? editingWallet.icon : 'Wallet');
      setAccountNumber(sanitizeAccountNumber(editingWallet.account_number));
      setIsDefault(Boolean(editingWallet.is_default));
    } else {
      setName('');
      setWalletType('CASH');
      setInitialBalance('');
      setColor('#10B981');
      setIcon('Wallet');
      setAccountNumber('');
      setIsDefault(defaultIsDefault);
    }
    setError('');
  }, [isOpen, editingWallet, defaultIsDefault]);

  const handleAccountNumberChange = (rawValue) => {
    setAccountNumber(sanitizeAccountNumber(rawValue));
  };

  const handleWalletTypeChange = (nextType) => {
    setWalletType(nextType);
    setError('');
    if (PROVIDER_WALLET_TYPES.includes(nextType)) {
      setIcon(nextType === 'BANK' ? 'Building2' : 'Smartphone');
    } else {
      setAccountNumber('');
      setIcon('Wallet');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    e.stopPropagation();

    if (!name.trim()) {
      setError('Vui lòng nhập tên ví');
      return;
    }

    setSubmitting(true);
    setError('');

    const iconValue = icon;

    try {
      let savedWallet = null;
      if (editingWallet) {
        const res = await api.put(`/api/finance/wallets/${editingWallet.wallet_id}`, {
          name: name.trim(),
          wallet_type: walletType,
          color,
          icon: iconValue,
          account_number: accountNumber || null,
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
          icon: iconValue,
          account_number: accountNumber || null,
          is_default: isDefault,
        });
        savedWallet = res.data;
      }
      await onSuccess?.(savedWallet);
      showToast(editingWallet ? 'Đã cập nhật ví' : 'Đã tạo ví mới');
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
      title={editingWallet ? 'Chỉnh sửa ví' : 'Thêm ví'}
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
            Loại ví
          </label>
          <Select
            value={walletType}
            onChange={(e) => handleWalletTypeChange(e.target.value)}
            options={WALLET_TYPE_OPTIONS}
          />
        </div>

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Tên ví <span className="text-status-negative">*</span>
          </label>
          <Input
            type="text"
            placeholder={
              isProviderType
                ? `${walletType === 'BANK' ? 'VD: Tài khoản ngân hàng' : 'VD: Ví điện tử'}`
                : 'Nhập tên ví'
            }
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
        </div>

        {isProviderType && (
          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Số tài khoản
            </label>
            <Input
              type="text"
              inputMode="numeric"
              autoComplete="off"
              maxLength={25}
              placeholder={walletType === 'BANK' ? 'Dán đầy đủ số tài khoản, VD: 0123456789' : 'VD: 0901234567'}
              value={accountNumber}
              onChange={(e) => handleAccountNumberChange(e.target.value)}
            />

            {accountNumber && (
              <div className="mt-1">
                <AccountNumberBadge value={accountNumber} />
              </div>
            )}
          </div>
        )}

        {!editingWallet && (
          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Số dư ban đầu
            </label>
            <CurrencyInput
              placeholder="0"
              value={initialBalance}
              onChange={(e) => setInitialBalance(e.target.value)}
            />
          </div>
        )}

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Biểu tượng
          </label>
          <div className="flex flex-wrap items-center gap-2">
            {Object.keys(WALLET_ICONS).map((iconKey) => {
              const Icn = WALLET_ICONS[iconKey];
              return (
                <button
                  key={iconKey}
                  type="button"
                  onClick={() => setIcon(iconKey)}
                  className={`w-10 h-10 sm:w-9 sm:h-9 inline-flex items-center justify-center rounded border transition-colors cursor-pointer ${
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
            Màu sắc
          </label>
          <div className="flex flex-wrap items-center gap-2.5">
            {WALLET_COLOR_PRESETS.map((hex) => (
              <button
                key={hex}
                type="button"
                aria-label={`Chọn màu ${hex}`}
                onClick={() => setColor(hex)}
                className={`w-8 h-8 sm:w-7 sm:h-7 rounded-full border-2 transition-transform cursor-pointer ${
                  color === hex ? 'scale-110 border-text-primary shadow-xs' : 'border-transparent'
                }`}
                style={{ backgroundColor: hex }}
              />
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2.5 py-1">
          <input
            type="checkbox"
            id="wallet_form_is_default"
            checked={isDefault}
            onChange={(e) => setIsDefault(e.target.checked)}
            className="w-4 h-4 rounded border-border-subtle text-accent-primary focus:ring-accent-primary cursor-pointer"
          />
          <label htmlFor="wallet_form_is_default" className="text-xs text-text-primary cursor-pointer select-none">
            Đặt làm ví mặc định
          </label>
        </div>

        <div className="flex items-center justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          <Button type="submit" variant="primary" loading={submitting}>
            {editingWallet ? 'Lưu thay đổi' : 'Tạo ví'}
          </Button>
        </div>
      </form>
    </Modal>
  );
};
