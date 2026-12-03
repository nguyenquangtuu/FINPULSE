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

  const buildOptions = (side) => [
    ...wallets.map((w) => ({
      value: w.wallet_id,
      label: w.name,
      disabled: side === 'destination' && w.wallet_id === fromWalletId,
    })),
    { value: ADD_WALLET_OPTION, label: '+ Thêm Ví mới...' },
  ];

  const placeholderFor = (side) => {
    if (side === 'source') {
      if (wallets.length === 0) return '-- Chưa có ví nào --';
      return fromWalletId ? undefined : '-- Chọn ví nguồn --';
    }
    if (wallets.length < 2) return '-- Chưa có ví đích --';
    return toWalletId ? undefined : '-- Chọn ví đích --';
  };

  const handleSelect = (side, handler) => (event) => {
    const nextId = event.target.value;
    if (nextId === ADD_WALLET_OPTION) {
      onQuickAdd?.(side);
      return;
    }
    handler?.(nextId);
  };

  const swapWalletDirection = () => {
    if (!canSwap) return;
    onFromChange?.(toWalletId);
    onToChange?.(fromWalletId);
  };

  const renderSide = ({ side, label, sign, tone, value, handler, wallet }) => {
    const showQuickAdd = side === 'source' ? wallets.length === 0 : wallets.length < 2;

    return (
      <div className="min-w-0">
        <label className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-text-secondary">
          <span
            aria-hidden="true"
            className={`inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[11px] leading-none font-bold ${tone}`}
          >
            {sign}
          </span>
          <span className="truncate">{label}</span>
          <span className="shrink-0 normal-case tracking-normal text-status-negative">*</span>
        </label>

        <div className="flex items-center gap-1.5">
          <Select
            containerClassName="flex-1 min-w-0"
            className="w-full"
            value={value}
            required={required}
            emptyText="Chưa có ví tài chính nào"
            onChange={handleSelect(side, handler)}
            placeholder={placeholderFor(side)}
            options={buildOptions(side)}
          />
          {showQuickAdd && (
            <button
              type="button"
              onClick={() => onQuickAdd?.(side)}
              title="Thêm ví mới"
              className="h-9 w-9 shrink-0 inline-flex items-center justify-center rounded border border-dashed border-accent-primary bg-bg-surface text-accent-primary hover:bg-bg-elevated transition-colors cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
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
    <div className="rounded-lg border border-border-subtle bg-bg-surface p-2.5 sm:p-3">
      <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-start gap-1.5 sm:gap-2.5">
        {renderSide({
          side: 'source',
          label: 'Từ ví nguồn',
          sign: '−',
          tone: 'bg-bg-main text-status-negative',
          value: fromWalletId,
          handler: onFromChange,
          wallet: fromWallet,
        })}

        <div className="flex items-center justify-center pt-6">
          <button
            type="button"
            onClick={swapWalletDirection}
            disabled={!canSwap}
            title="Đảo chiều: đổi ví nguồn và ví đích"
            className="h-7 w-7 inline-flex items-center justify-center rounded-full border border-border-subtle bg-bg-main text-text-secondary transition-colors hover:border-accent-primary hover:bg-bg-elevated hover:text-accent-primary disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <ArrowLeftRight className="w-3.5 h-3.5" />
          </button>
        </div>

        {renderSide({
          side: 'destination',
          label: 'Đến ví đích',
          sign: '+',
          tone: 'bg-bg-main text-status-positive',
          value: toWalletId,
          handler: onToChange,
          wallet: toWallet,
        })}
      </div>

      {fromWallet && toWallet && (
        <div className="mt-2 space-y-1">
          <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 rounded-md border border-border-subtle bg-bg-elevated px-2.5 py-1.5 text-[11px] leading-tight">
            <span className="max-w-[38%] truncate font-semibold text-text-primary">{fromWallet.name}</span>
            <span className={`shrink-0 tabular-nums ${insufficientBalance ? 'text-status-negative' : 'text-text-secondary'}`}>
              {formatCurrency(sourceAfter, currency)}
            </span>
            <ArrowRight className="w-3.5 h-3.5 shrink-0 text-accent-primary" />
            <span className="shrink-0 tabular-nums text-status-positive">
              {formatCurrency(Number(toWallet.balance) + transferAmount, currency)}
            </span>
            <span className="max-w-[38%] truncate font-semibold text-text-primary">{toWallet.name}</span>
            {transferAmount > 0 && (
              <span className="ml-auto shrink-0 font-semibold tabular-nums text-accent-primary">
                {formatCurrency(transferAmount, currency)}
              </span>
            )}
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
