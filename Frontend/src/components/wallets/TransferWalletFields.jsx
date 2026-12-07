import React from 'react';
import { ArrowRight, ArrowLeftRight, Plus } from 'lucide-react';
import { Select } from '../common/Select';
import { formatCurrency } from '../../utils/formatters';

const ADD_WALLET_OPTION = '__ADD_WALLET__';

/**
 * Cụm "Ví nguồn → Ví đích" cho form chuyển tiền nội bộ.
 *
 * Đặt 2 ô chọn trên CÙNG MỘT HÀNG (trái = tiền ra, phải = tiền vào) kèm nút đảo chiều ở giữa
 * và dải tóm tắt "số dư sau chuyển" bên dưới, để người dùng hiểu ngay tiền đi từ đâu đến đâu.
 *
 * @param {Array}    wallets       danh sách ví đang hoạt động
 * @param {string}   fromWalletId  ví nguồn đang chọn
 * @param {string}   toWalletId    ví đích đang chọn
 * @param {Function} onFromChange  (walletId) => void
 * @param {Function} onToChange    (walletId) => void
 * @param {Function} onQuickAdd    ('source'|'destination') => void — mở modal thêm ví nhanh
 * @param {string|number} amount   số tiền đang nhập (để hiện số dư sau chuyển)
 * @param {string}   currency      đơn vị tiền tệ hiển thị
 * @param {boolean}  required      bật validate required cho Select
 */
export const TransferWalletFields = ({
  wallets = [],
  fromWalletId = '',
  toWalletId = '',
  onFromChange,
  onToChange,
  onQuickAdd,
  amount = '',
  currency = 'VND',
  required = false,
}) => {
  const fromWallet = wallets.find((w) => w.wallet_id === fromWalletId) || null;
  const toWallet = wallets.find((w) => w.wallet_id === toWalletId) || null;
  const transferAmount = Number(amount) > 0 ? Number(amount) : 0;
  const canSwap = Boolean(fromWallet && toWallet);

  const buildOptions = () => [
    ...wallets.map((w) => ({
      value: w.wallet_id,
      label: w.name,
    })),
    { value: ADD_WALLET_OPTION, label: '+ Thêm Ví mới...' },
  ];

  const placeholderFor = (side) => {
    if (side === 'source') {
      if (wallets.length === 0) return 'Chưa có ví nào';
      return fromWalletId ? undefined : 'Chọn ví nguồn';
    }
    if (wallets.length < 2) return 'Chưa có ví đích';
    return toWalletId ? undefined : 'Chọn ví đích';
  };

  const handleSelect = (side, handler) => (event) => {
    const nextId = event.target.value;
    if (nextId === ADD_WALLET_OPTION) {
      onQuickAdd?.(side);
      return;
    }
    handler?.(nextId);

    // Tự động điều chỉnh ví còn lại để không bao giờ trùng ví nguồn và ví đích
    if (side === 'source' && nextId && nextId === toWalletId) {
      const fallback =
        fromWalletId && fromWalletId !== nextId
          ? fromWalletId
          : wallets.find((w) => w.wallet_id !== nextId)?.wallet_id || '';
      onToChange?.(fallback);
    } else if (side === 'destination' && nextId && nextId === fromWalletId) {
      const fallback =
        toWalletId && toWalletId !== nextId
          ? toWalletId
          : wallets.find((w) => w.wallet_id !== nextId)?.wallet_id || '';
      onFromChange?.(fallback);
    }
  };

  const swapWalletDirection = () => {
    if (!canSwap) return;
    onFromChange?.(toWalletId);
    onToChange?.(fromWalletId);
  };

  const renderSide = ({ side, label, value, handler, wallet }) => {
    const showQuickAdd = side === 'source' ? wallets.length === 0 : wallets.length < 2;

    return (
      <div className="min-w-0">
        <label className="mb-1.5 block text-xs font-medium text-text-secondary">
          {label} <span className="text-status-negative">*</span>
        </label>

        <div className="flex items-center gap-1.5">
          <Select
            containerClassName="flex-1 min-w-0"
            className="w-full"
            value={value}
            required={required}
            emptyText="Chưa có ví tiền nào"
            onChange={handleSelect(side, handler)}
            placeholder={placeholderFor(side)}
            options={buildOptions()}
          />
          {showQuickAdd && (
            <button
              type="button"
              onClick={() => onQuickAdd?.(side)}
              title="Thêm ví mới"
              aria-label="Thêm ví mới"
              className="h-10 w-10 sm:h-9 sm:w-9 shrink-0 inline-flex items-center justify-center rounded border border-dashed border-accent-primary bg-bg-surface text-accent-primary hover:bg-bg-elevated transition-colors cursor-pointer"
            >
              <Plus className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
            </button>
          )}
        </div>

        <p className="mt-1 truncate text-[11px] text-text-secondary">
          Số dư:{' '}
          <span className="font-semibold tabular-nums text-text-primary">
            {wallet ? formatCurrency(wallet.balance, currency) : '—'}
          </span>
        </p>
      </div>
    );
  };

  const sourceAfter = fromWallet ? Number(fromWallet.balance) - transferAmount : 0;
  const insufficientBalance = Boolean(fromWallet) && transferAmount > Number(fromWallet.balance);

  return (
    <div className="space-y-2.5">
      <div className="grid grid-cols-1 sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-start gap-2">
        {renderSide({
          side: 'source',
          label: 'Từ ví',
          value: fromWalletId,
          handler: onFromChange,
          wallet: fromWallet,
        })}

        <div className="flex items-center justify-center py-0.5 sm:py-0 sm:pt-7">
          <button
            type="button"
            onClick={swapWalletDirection}
            disabled={!canSwap}
            title="Đảo chiều: đổi ví nguồn và ví đích"
            aria-label="Đảo chiều ví nguồn và ví đích"
            className="h-9 w-9 sm:h-8 sm:w-8 inline-flex items-center justify-center rounded-full border border-border-subtle bg-bg-elevated text-text-secondary transition-colors hover:border-accent-primary hover:text-accent-primary disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <ArrowLeftRight className="w-4 h-4 sm:w-3.5 sm:h-3.5 rotate-90 sm:rotate-0 transition-transform" />
          </button>
        </div>

        {renderSide({
          side: 'destination',
          label: 'Đến ví',
          value: toWalletId,
          handler: onToChange,
          wallet: toWallet,
        })}
      </div>

      {fromWallet && toWallet && transferAmount > 0 && (
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 rounded bg-bg-elevated px-2.5 py-1.5 text-[11px] leading-tight">
            <span className="max-w-[38%] truncate font-semibold text-text-primary">{fromWallet.name}</span>
            <span className={`shrink-0 tabular-nums ${insufficientBalance ? 'text-status-negative' : 'text-text-secondary'}`}>
              {formatCurrency(sourceAfter, currency)}
            </span>
            <ArrowRight className="w-3.5 h-3.5 shrink-0 text-accent-primary" />
            <span className="shrink-0 tabular-nums text-status-positive">
              {formatCurrency(Number(toWallet.balance) + transferAmount, currency)}
            </span>
            <span className="max-w-[38%] truncate font-semibold text-text-primary">{toWallet.name}</span>
          </div>
          {insufficientBalance && (
            <p className="text-[11px] font-medium text-status-negative">
              Số dư ví nguồn không đủ để chuyển số tiền này.
            </p>
          )}
        </div>
      )}
    </div>
  );
};
