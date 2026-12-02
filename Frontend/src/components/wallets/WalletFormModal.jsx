import React, { useState, useEffect } from 'react';
import {
  Wallet,
  Building2,
  Smartphone,
  PiggyBank,
  CreditCard,
  AlertCircle,
  Link2,
} from 'lucide-react';
import api from '../../services/api';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Input } from '../common/Input';
import { CurrencyInput } from '../common/CurrencyInput';
import { Select } from '../common/Select';
import { BANK_CATALOG, BankLogo, inferBankBrand } from './BankLogo';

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
  onConnectBankHub = null,
}) => {
  const [name, setName] = useState('');
  const [walletType, setWalletType] = useState('CASH');
  const [bankMethod, setBankMethod] = useState('MANUAL');
  const [bankBrand, setBankBrand] = useState('');
  const [initialBalance, setInitialBalance] = useState('');
  const [color, setColor] = useState('#10B981');
  const [icon, setIcon] = useState('Wallet');
  const [isDefault, setIsDefault] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen) return;
    if (editingWallet) {
      const wType = editingWallet.wallet_type || 'CASH';
      setName(editingWallet.name || '');
      setWalletType(wType);
      setBankMethod(editingWallet.sync_provider || 'MANUAL');
      setBankBrand(
        editingWallet.bank_brand || (wType === 'BANK' ? inferBankBrand(editingWallet.name) : '')
      );
      setInitialBalance(String(Math.round(editingWallet.initial_balance || 0)));
      setColor(editingWallet.color || '#10B981');
      setIcon(editingWallet.icon || (wType === 'BANK' ? 'Building2' : 'Wallet'));
      setIsDefault(Boolean(editingWallet.is_default));
    } else {
      setName('');
      setWalletType('CASH');
      setBankMethod('MANUAL');
      setBankBrand('');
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
      const resolvedBrand =
        walletType === 'BANK' ? bankBrand || inferBankBrand(name) || null : null;
      let savedWallet = null;
      if (editingWallet) {
        const res = await api.put(`/api/finance/wallets/${editingWallet.wallet_id}`, {
          name: name.trim(),
          wallet_type: walletType,
          color,
          icon,
          is_default: isDefault,
          bank_brand: resolvedBrand,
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
          bank_brand: resolvedBrand,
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
            Loại ví / Nguồn tiền
          </label>
          <Select
            value={walletType}
            onChange={(e) => {
              const next = e.target.value;
              setWalletType(next);
              if (next !== 'BANK') {
                setBankMethod('MANUAL');
                setBankBrand('');
                if (icon === 'Building2') setIcon('Wallet');
              } else {
                if (icon === 'Wallet') setIcon('Building2');
                if (!bankBrand && name) {
                  setBankBrand(inferBankBrand(name));
                }
              }
            }}
            options={WALLET_TYPE_OPTIONS}
          />
        </div>

        {!editingWallet && walletType === 'BANK' && onConnectBankHub && (
          <div className="space-y-2 p-3 rounded-lg bg-bg-elevated border border-border-subtle">
            <label className="text-xs font-medium text-text-primary block">
              Phương pháp thêm tài khoản ngân hàng
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setBankMethod('MANUAL')}
                className={`p-2.5 rounded-md border text-left transition-colors cursor-pointer ${
                  bankMethod === 'MANUAL'
                    ? 'border-accent-primary bg-accent-primary/10'
                    : 'border-border-subtle bg-bg-surface hover:border-text-secondary'
                }`}
              >
                <div className="text-xs font-semibold text-text-primary">Thủ công (Truyền thống)</div>
                <div className="text-[11px] text-text-secondary mt-0.5">
                  Tự nhập số dư và tự ghi nhận giao dịch thu/chi.
                </div>
              </button>
              <button
                type="button"
                onClick={() => setBankMethod('SEPAY_BANKHUB')}
                className={`p-2.5 rounded-md border text-left transition-colors cursor-pointer ${
                  bankMethod === 'SEPAY_BANKHUB'
                    ? 'border-accent-primary bg-accent-primary/10'
                    : 'border-border-subtle bg-bg-surface hover:border-text-secondary'
                }`}
              >
                <div className="text-xs font-semibold text-accent-primary flex items-center gap-1">
                  <Link2 className="w-3.5 h-3.5" /> SePay Bank Hub
                </div>
                <div className="text-[11px] text-text-secondary mt-0.5">
                  Kết nối ngân hàng và nhận giao dịch tự động.
                </div>
              </button>
            </div>
          </div>
        )}

        {!editingWallet && walletType === 'BANK' && bankMethod === 'SEPAY_BANKHUB' && onConnectBankHub ? (
          <div className="space-y-4">
            <div className="p-3.5 rounded-lg bg-accent-primary/5 border border-accent-primary/20 text-xs text-text-secondary leading-relaxed">
              Hệ thống sẽ mở cửa sổ <strong className="text-text-primary">SePay Bank Hub Hosted Link</strong> để bạn liên kết tài khoản ngân hàng. Sau khi hoàn tất, ví ngân hàng sẽ được tạo tự động và cập nhật giao dịch theo thời gian thực.
            </div>
            <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
              <Button type="button" variant="secondary" onClick={onClose}>
                Hủy
              </Button>
              <Button
                type="button"
                variant="primary"
                icon={Link2}
                onClick={() => {
                  onClose?.();
                  onConnectBankHub();
                }}
              >
                Tiếp tục với SePay Bank Hub
              </Button>
            </div>
          </div>
        ) : (
          <>
        {!editingWallet && (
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
        )}

        {editingWallet && (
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
        )}

        {!editingWallet && (
          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Số dư ban đầu (VNĐ)
            </label>
            <CurrencyInput
              placeholder="0"
              value={initialBalance}
              onChange={(e) => setInitialBalance(e.target.value)}
            />
            <p className="text-[11px] text-text-secondary mt-1">
              Số tiền thực tế hiện có trong ví tại thời điểm tạo.
            </p>
          </div>
        )}

        {walletType === 'BANK' && (
          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Chọn ngân hàng (Logo hiển thị)
            </label>
            <div className="grid grid-cols-4 sm:grid-cols-5 gap-2">
              {BANK_CATALOG.map((bank) => {
                const selected = bankBrand === bank.code;
                return (
                  <button
                    key={bank.code}
                    type="button"
                    onClick={() => {
                      const prevBank = BANK_CATALOG.find((b) => b.code === bankBrand);
                      setBankBrand(bank.code);
                      setColor(bank.color);
                      setIcon('Building2');
                      if (!name.trim() || (prevBank && name.trim() === prevBank.label)) {
                        setName(bank.label);
                      }
                    }}
                    className={`flex flex-col items-center gap-1 p-2 rounded-md border text-center transition-colors cursor-pointer ${
                      selected
                        ? 'border-accent-primary bg-accent-primary/10 text-accent-primary'
                        : 'border-border-subtle bg-bg-surface hover:border-text-secondary text-text-secondary'
                    }`}
                  >
                    <BankLogo brand={bank.code} size="sm" />
                    <span className="text-[10px] font-medium leading-tight truncate w-full">
                      {bank.label}
                    </span>
                  </button>
                );
              })}
              <button
                type="button"
                onClick={() => {
                  setBankBrand('');
                  setIcon('Building2');
                }}
                className={`flex flex-col items-center justify-center gap-1 p-2 rounded-md border text-center transition-colors cursor-pointer ${
                  !bankBrand
                    ? 'border-accent-primary bg-accent-primary/10 text-accent-primary'
                    : 'border-border-subtle bg-bg-surface hover:border-text-secondary text-text-secondary'
                }`}
              >
                <div className="w-7 h-7 rounded-md bg-bg-elevated flex items-center justify-center">
                  <Building2 className="w-4 h-4" />
                </div>
                <span className="text-[10px] font-medium leading-tight truncate w-full">Khác</span>
              </button>
            </div>
          </div>
        )}

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            {walletType === 'BANK' ? 'Biểu tượng dự phòng' : 'Biểu tượng đại diện'}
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
          </>
        )}
      </form>
    </Modal>
  );
};
