import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Wallet,
  Building2,
  Smartphone,
  PiggyBank,
  CreditCard,
  AlertCircle,
  Link2,
  ArrowRight,
} from 'lucide-react';
import api from '../../services/api';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Input } from '../common/Input';
import { CurrencyInput } from '../common/CurrencyInput';
import { Select } from '../common/Select';
import { ProviderPicker } from './ProviderPicker';
import { AccountNumberBadge } from './AccountNumberBadge';
import { useAccountCatalog } from '../../hooks/useAccountCatalog';
import {
  buildWalletName,
  extractLast4,
  findProviderByName,
  getProviderByToken,
  sanitizeAccountNumber,
} from '../../services/accountCatalog';

export const WALLET_TYPE_OPTIONS = [
  { value: 'CASH', label: 'Tiền mặt' },
  { value: 'BANK', label: 'Tài khoản Ngân hàng' },
  { value: 'E_WALLET', label: 'Ví điện tử (MoMo, ZaloPay...)' },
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
  const [name, setName] = useState('');
  const [walletType, setWalletType] = useState('CASH');
  const [initialBalance, setInitialBalance] = useState('');
  const [color, setColor] = useState('#10B981');
  const [icon, setIcon] = useState('Wallet');
  const [providerToken, setProviderToken] = useState('');
  const [accountNumber, setAccountNumber] = useState('');
  const [nameTouched, setNameTouched] = useState(false);
  const [isDefault, setIsDefault] = useState(false);
  const [autoSyncMode, setAutoSyncMode] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const catalog = useAccountCatalog();
  const isProviderType = PROVIDER_WALLET_TYPES.includes(walletType);
  const providers = walletType === 'BANK' ? catalog.banks : walletType === 'E_WALLET' ? catalog.eWallets : [];
  const selectedProvider = getProviderByToken(providerToken);

  useEffect(() => {
    if (!isOpen) return;
    if (editingWallet) {
      const savedType = editingWallet.wallet_type || 'CASH';
      const savedProvider =
        getProviderByToken(editingWallet.icon) ||
        findProviderByName(editingWallet.name, savedType);
      setName(editingWallet.name || '');
      setWalletType(savedType);
      setInitialBalance(String(Math.round(editingWallet.initial_balance || 0)));
      setColor(editingWallet.color || '#10B981');
      setIcon(editingWallet.icon || 'Wallet');
      setProviderToken(savedProvider ? savedProvider.token : '');
      // Ưu tiên số tài khoản đã lưu trong DB, fallback 4 số cuối trong tên ví (dữ liệu cũ)
      setAccountNumber(
        sanitizeAccountNumber(editingWallet.account_number) ||
          (savedProvider ? extractLast4(editingWallet.name) : '')
      );
      setNameTouched(true);
      setIsDefault(Boolean(editingWallet.is_default));
    } else {
      setName('');
      setWalletType('CASH');
      setInitialBalance('');
      setColor('#10B981');
      setIcon('Wallet');
      setProviderToken('');
      setAccountNumber('');
      setNameTouched(false);
      setIsDefault(defaultIsDefault);
      setAutoSyncMode(false);
    }
    setError('');
  }, [isOpen, editingWallet, defaultIsDefault]);

  /** Chọn ngân hàng / ví điện tử -> tự điền tên + màu thương hiệu. */
  const applyProvider = (provider) => {
    if (!provider) {
      // Người dùng bấm "x" để bỏ chọn thương hiệu
      setProviderToken('');
      setIcon(walletType === 'BANK' ? 'Building2' : 'Smartphone');
      setAccountNumber('');
      setNameTouched(false);
      setName('');
      return;
    }
    setProviderToken(provider.token);
    setIcon(provider.token);
    if (provider.color) setColor(provider.color);
    setNameTouched(false);
    setName(buildWalletName(provider, accountNumber));
  };

  /** Người dùng muốn tự nhập tên (ngân hàng/ví không có trong danh mục). */
  const handleManualEntry = () => {
    setProviderToken('');
    setIcon(walletType === 'BANK' ? 'Building2' : 'Smartphone');
    setNameTouched(true);
    setName('');
  };

  /**
   * Nhận cả số tài khoản đầy đủ (dán từ app ngân hàng) — chỉ giữ chữ số.
   * Tên ví luôn được ẩn về 4 số cuối: "MBBank (****3210)".
   */
  const handleAccountNumberChange = (rawValue) => {
    const digits = sanitizeAccountNumber(rawValue);
    setAccountNumber(digits);
    if (selectedProvider && !nameTouched) {
      setName(buildWalletName(selectedProvider, digits));
    }
  };

  const handleWalletTypeChange = (nextType) => {
    setWalletType(nextType);
    setError('');
    if (PROVIDER_WALLET_TYPES.includes(nextType)) {
      setProviderToken('');
      setAccountNumber('');
      setNameTouched(false);
      setName('');
      setIcon(nextType === 'BANK' ? 'Building2' : 'Smartphone');
    } else {
      setProviderToken('');
      setAccountNumber('');
      setNameTouched(false);
      setName('');
      setIcon('Wallet');
    }
  };

  const handleContinueToApps = () => {
    const params = new URLSearchParams({ openLink: '1' });
    if (walletType === 'E_WALLET') {
      params.set('group', 'E_WALLET');
    } else if (walletType === 'BANK') {
      params.set('group', 'BANKING');
    }
    if (selectedProvider?.code) {
      params.set('provider', selectedProvider.code);
    }
    onClose?.();
    navigate(`/integrations?${params.toString()}`);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    e.stopPropagation();

    if (!editingWallet && autoSyncMode) {
      handleContinueToApps();
      return;
    }

    if (!name.trim()) {
      setError(
        isProviderType && !selectedProvider
          ? `Vui lòng chọn ${walletType === 'BANK' ? 'ngân hàng' : 'ví điện tử'} hoặc tự nhập tên ví`
          : 'Vui lòng nhập tên ví / tài khoản'
      );
      return;
    }

    setSubmitting(true);
    setError('');

    const iconValue = isProviderType && providerToken ? providerToken : icon;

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

        {!editingWallet && (
          <div className="p-3 rounded-lg border border-border-subtle bg-bg-elevated/60 space-y-2">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-md bg-accent-primary/10 text-accent-primary flex items-center justify-center shrink-0">
                  <Link2 className="w-3.5 h-3.5" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-text-primary block">
                    Đồng bộ số dư tự động qua Ứng dụng
                  </span>
                  <span className="text-[11px] text-text-secondary">
                    Liên kết qua SePay, OpenBanking, MoMo, ZaloPay...
                  </span>
                </div>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={autoSyncMode}
                onClick={() => setAutoSyncMode((prev) => !prev)}
                className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                  autoSyncMode ? 'bg-accent-primary' : 'bg-border-subtle'
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${
                    autoSyncMode ? 'translate-x-4' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>
            {autoSyncMode && (
              <div className="text-[11px] text-text-secondary bg-bg-surface border border-accent-primary/25 rounded-md p-2.5 leading-relaxed">
                Khi bật đồng bộ tự động, bạn sẽ được chuyển tới <strong>Trang Ứng dụng liên kết</strong> để chọn cổng kết nối (SePay, OpenBanking, Ví điện tử...) và tự động khởi tạo ví này.
              </div>
            )}
          </div>
        )}

        <div>
          <label className="text-xs font-medium text-text-secondary mb-1.5 block">
            Loại ví / Nguồn tiền
          </label>
          <Select
            value={walletType}
            onChange={(e) => handleWalletTypeChange(e.target.value)}
            options={WALLET_TYPE_OPTIONS}
          />
        </div>

        {isProviderType && (
          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              {walletType === 'BANK' ? 'Chọn ngân hàng' : 'Chọn ví điện tử'}{' '}
              <span className="text-status-negative">*</span>
            </label>
            <ProviderPicker
              providers={providers}
              value={providerToken}
              onSelect={applyProvider}
              onManual={handleManualEntry}
              placeholder={walletType === 'BANK' ? 'Chọn ngân hàng' : 'Chọn ví điện tử'}
              searchPlaceholder={
                walletType === 'BANK'
                  ? 'Tìm ngân hàng: Vietcombank, MB, ACB...'
                  : 'Tìm ví điện tử: MoMo, ZaloPay, ShopeePay...'
              }
              emptyText={
                walletType === 'BANK'
                  ? 'Không tìm thấy ngân hàng phù hợp'
                  : 'Không tìm thấy ví điện tử phù hợp'
              }
            />
          </div>
        )}

        {autoSyncMode && !editingWallet ? null : (
          <>
            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                Tên ví / Tài khoản <span className="text-status-negative">*</span>
              </label>
              <Input
                type="text"
                placeholder={
                  isProviderType
                    ? `${walletType === 'BANK' ? 'Vietcombank' : 'Ví MoMo'} (****1234)`
                    : 'Ví dụ: Tiền mặt, Sổ tiết kiệm...'
                }
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  setNameTouched(true);
                }}
                required={!autoSyncMode}
              />
              {isProviderType && (
                <p className="text-[11px] text-text-secondary mt-1">
                  Tên được điền tự động theo thương hiệu, bạn vẫn có thể sửa lại.
                </p>
              )}
            </div>

            {isProviderType && (
              <div>
                <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                  Số tài khoản{' '}
                  <span className="text-text-secondary/70 font-normal">(không bắt buộc)</span>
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

            {!isProviderType && (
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
            )}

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
          </>
        )}

        <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
          <Button type="button" variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          {!editingWallet && autoSyncMode ? (
            <Button type="button" variant="primary" icon={ArrowRight} onClick={handleContinueToApps}>
              Tiếp tục ở Trang Ứng dụng
            </Button>
          ) : (
            <Button type="submit" variant="primary" loading={submitting}>
              {editingWallet ? 'Cập nhật ví' : 'Tạo ví mới'}
            </Button>
          )}
        </div>
      </form>
    </Modal>
  );
};
