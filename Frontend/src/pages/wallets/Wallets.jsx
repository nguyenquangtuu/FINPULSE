import React, { useState, useEffect, useRef } from 'react';
import {
  Wallet,
  Plus,
  ArrowRightLeft,
  Edit2,
  Trash2,
  AlertCircle,
  Coins,
  RotateCcw,
  SlidersHorizontal,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { CurrencyInput } from '../../components/common/CurrencyInput';
import { Modal } from '../../components/common/Modal';
import { Skeleton, CardGridSkeleton } from '../../components/common/Skeleton';
import {
  WalletFormModal,
  WALLET_TYPE_OPTIONS,
  WALLET_ICONS,
} from '../../components/wallets/WalletFormModal';
import { AccountNumberBadge } from '../../components/wallets/AccountNumberBadge';
import { TransferWalletFields } from '../../components/wallets/TransferWalletFields';
import { getOrCreateAttemptIdempotencyKey } from '../../utils/idempotency';

/**
 * Tên ví hiển thị trên thẻ: bỏ hậu tố "(****1234)" khi thẻ đã có AccountNumberBadge
 * hiển thị 4 số cuối ngay cạnh loại ví (tránh lặp lại 4 số ở hai chỗ).
 */
const cleanWalletName = (wallet = {}) => {
  const name = String(wallet.name || '');
  if (!wallet.account_number) return name;
  return name.replace(/\s*\(\*+\d{1,4}\)\s*$/, '').trim() || name;
};

export const Wallets = () => {
  const { user } = useAuth();
  const { showToast } = useNotifications();
  const [wallets, setWallets] = useState([]);
  const [totalBalance, setTotalBalance] = useState(0);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('ACTIVE'); // 'ACTIVE' | 'ARCHIVED'

  // Modal states
  const [walletModalOpen, setWalletModalOpen] = useState(false);
  const [walletTarget, setWalletTarget] = useState('destination');
  const [transferModalOpen, setTransferModalOpen] = useState(false);
  const [editingWallet, setEditingWallet] = useState(null);

  // Adjust Balance state
  const [adjustTarget, setAdjustTarget] = useState(null);
  const [actualBalance, setActualBalance] = useState('');
  const [adjustNote, setAdjustNote] = useState('');
  const [adjusting, setAdjusting] = useState(false);
  const [adjustError, setAdjustError] = useState('');

  // Archive (lưu trữ / xoá mềm) state — dùng modal xác nhận trong app thay cho window.confirm
  const [archiveTarget, setArchiveTarget] = useState(null);
  const [archiving, setArchiving] = useState(false);
  const [archiveError, setArchiveError] = useState('');

  // Transfer form state
  const [fromWalletId, setFromWalletId] = useState('');
  const [toWalletId, setToWalletId] = useState('');
  const [transferAmount, setTransferAmount] = useState('');
  const [transferNote, setTransferNote] = useState('');
  const [transferSubmitting, setTransferSubmitting] = useState(false);
  const [transferError, setTransferError] = useState('');
  const transferIdempotencyRef = useRef(null);

  const loadWallets = async () => {
    setLoading(true);
    try {
      const res = await api.get('/api/finance/wallets?include_archived=true');
      const data = res.data || {};
      setWallets(data.wallets || []);
      setTotalBalance(data.total_balance || 0);
    } catch (err) {
      showToast('Không thể tải danh sách ví', err.message || 'Thất bại', 'ERROR');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadWallets();
  }, []);

  const openCreateWalletModal = (target = 'destination') => {
    setEditingWallet(null);
    setWalletTarget(target);
    setWalletModalOpen(true);
  };

  const handleWalletSaved = async (savedWallet) => {
    await loadWallets();
    if (transferModalOpen && savedWallet?.wallet_id) {
      if (walletTarget === 'source') {
        setFromWalletId(savedWallet.wallet_id);
      } else {
        setToWalletId(savedWallet.wallet_id);
      }
    }
  };

  const openEditWalletModal = (w) => {
    setEditingWallet(w);
    setWalletModalOpen(true);
  };

  const openTransferModal = (defaultFromId = '') => {
    const activeList = wallets.filter((w) => w.status === 'ACTIVE');
    const fromId = defaultFromId || (activeList[0]?.wallet_id || '');
    setFromWalletId(fromId);
    const nextWallet = activeList.find((w) => w.wallet_id !== fromId);
    setToWalletId(nextWallet ? nextWallet.wallet_id : '');
    setTransferAmount('');
    setTransferNote('');
    setTransferError('');
    transferIdempotencyRef.current = null;
    setTransferModalOpen(true);
  };

  const openAdjustBalanceModal = (w) => {
    setAdjustTarget(w);
    setActualBalance(String(Math.round(Number(w.balance) || 0)));
    setAdjustNote('');
    setAdjustError('');
  };

  const handleAdjustBalance = async (e) => {
    e.preventDefault();
    if (!adjustTarget || adjusting) return;
    if (actualBalance === '' || Number.isNaN(Number(actualBalance))) {
      setAdjustError('Vui lòng nhập số dư thực tế hợp lệ');
      return;
    }
    setAdjusting(true);
    setAdjustError('');
    try {
      await api.post(`/api/finance/wallets/${adjustTarget.wallet_id}/adjust-balance`, {
        actual_balance: Number(actualBalance),
        note: adjustNote.trim() || undefined,
      });
      setAdjustTarget(null);
      showToast('Đã đối soát và điều chỉnh số dư ví');
      await loadWallets();
    } catch (err) {
      setAdjustError(err.message || 'Không thể điều chỉnh số dư');
    } finally {
      setAdjusting(false);
    }
  };

  const handleRestoreWallet = async (w) => {
    try {
      await api.post(`/api/finance/wallets/${w.wallet_id}/restore`);
      showToast('Đã khôi phục ví');
      await loadWallets();
    } catch (err) {
      showToast('Không thể khôi phục ví', err.message || 'Thất bại', 'ERROR');
    }
  };

  const openArchiveWalletModal = (w) => {
    setArchiveError('');
    setArchiveTarget(w);
  };

  const closeArchiveWalletModal = () => {
    if (archiving) return;
    setArchiveTarget(null);
    setArchiveError('');
  };

  const handleArchiveWallet = async () => {
    if (!archiveTarget || archiving) return;
    const walletId = archiveTarget.wallet_id;
    setArchiving(true);
    setArchiveError('');
    try {
      await api.delete(`/api/finance/wallets/${walletId}`);
      // Cập nhật UI ngay để có phản hồi tức thì, sau đó đồng bộ lại danh sách + tổng số dư từ server
      setWallets((prev) => prev.filter((w) => w.wallet_id !== walletId));
      setArchiveTarget(null);
      showToast('Đã ẩn ví');
      await loadWallets();
    } catch (err) {
      setArchiveError(err.message || 'Không thể lưu trữ ví');
    } finally {
      setArchiving(false);
    }
  };

  const handleExecuteTransfer = async (e) => {
    e.preventDefault();
    if (!fromWalletId || !toWalletId) {
      setTransferError('Vui lòng chọn ví nguồn và ví đích');
      return;
    }
    if (fromWalletId === toWalletId) {
      setTransferError('Ví nguồn và ví đích không được trùng nhau');
      return;
    }
    if (!transferAmount || Number(transferAmount) <= 0) {
      setTransferError('Số tiền chuyển phải lớn hơn 0');
      return;
    }

    setTransferSubmitting(true);
    setTransferError('');

    const transferFingerprint = [
      fromWalletId,
      toWalletId,
      Number(transferAmount),
      transferNote.trim(),
    ].join('|');
    const idemKey = getOrCreateAttemptIdempotencyKey(transferIdempotencyRef, transferFingerprint);

    try {
      await api.post(
        '/api/finance/transfers',
        {
          from_wallet_id: fromWalletId,
          to_wallet_id: toWalletId,
          amount: Number(transferAmount),
          note: transferNote.trim() || undefined,
        },
        { headers: { 'Idempotency-Key': idemKey } }
      );
      transferIdempotencyRef.current = null;
      setTransferModalOpen(false);
      showToast('Chuyển tiền thành công');
      await loadWallets();
    } catch (err) {
      setTransferError(err.message || 'Lỗi thực hiện chuyển tiền');
    } finally {
      setTransferSubmitting(false);
    }
  };

  const activeWallets = wallets.filter((w) => w.status !== 'ARCHIVED');
  const archivedWallets = wallets.filter((w) => w.status === 'ARCHIVED');
  const displayedWallets = activeTab === 'ARCHIVED' ? archivedWallets : activeWallets;

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Ví tiền
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Quản lý số dư ví tiền mặt, ngân hàng và ví điện tử.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {activeWallets.length >= 2 && (
            <Button
              variant="secondary"
              size="sm"
              icon={ArrowRightLeft}
              onClick={() => openTransferModal()}
            >
              Chuyển tiền nội bộ
            </Button>
          )}
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            onClick={() => openCreateWalletModal()}
          >
            Thêm ví mới
          </Button>
        </div>
      </div>

      {/* Net Worth Summary Banner */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5 min-w-0">
            <div className="w-12 h-12 rounded-lg bg-accent-primary/10 text-accent-primary flex items-center justify-center shrink-0">
              <Coins className="w-6 h-6" />
            </div>
            <div className="min-w-0">
              <span className="text-xs text-text-secondary font-medium">Tổng tài sản khả dụng</span>
              {loading ? (
                <Skeleton className="mt-1.5 h-7 w-44" />
              ) : (
                <div
                  className="text-xl sm:text-2xl font-bold text-text-primary tabular-nums tracking-tight truncate"
                  title={formatCurrency(totalBalance, 'VND')}
                >
                  {formatCurrency(totalBalance, 'VND')}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-6 border-t md:border-t-0 md:border-l border-border-subtle pt-3 md:pt-0 md:pl-6 text-xs text-text-secondary">
            <div>
              <span className="block text-[11px]">Số lượng ví</span>
              <span className="text-sm font-semibold text-text-primary tabular-nums">{activeWallets.length} ví hoạt động</span>
            </div>
            <div>
              <span className="block text-[11px]">Đơn vị tiền tệ</span>
              <span className="text-sm font-semibold text-text-primary">VND</span>
            </div>
          </div>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex border-b border-border-subtle text-xs gap-5 overflow-x-auto no-scrollbar">
        <button
          type="button"
          onClick={() => setActiveTab('ACTIVE')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            activeTab === 'ACTIVE'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Đang hoạt động ({activeWallets.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('ARCHIVED')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            activeTab === 'ARCHIVED'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Đã lưu trữ ({archivedWallets.length})
        </button>
      </div>

      {/* Wallets Grid */}
      {loading ? (
        <CardGridSkeleton count={3} columns={3} />
      ) : displayedWallets.length === 0 ? (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-12 text-center">
          <Wallet className="w-10 h-10 text-text-secondary/40 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-text-primary">
            {activeTab === 'ARCHIVED'
              ? 'Không có ví nào trong mục lưu trữ'
              : 'Chưa có ví tiền hoặc tài khoản nào'}
          </h3>
          {activeTab !== 'ARCHIVED' && (
            <>
              <p className="text-xs text-text-secondary mt-1 max-w-sm mx-auto">
                Tạo các ví tiền mặt, tài khoản ngân hàng hoặc ví điện tử để bắt đầu quản lý ví tiền.
              </p>
              <Button
                variant="primary"
                size="sm"
                className="mt-4"
                icon={Plus}
                onClick={() => openCreateWalletModal()}
              >
                Tạo ví đầu tiên
              </Button>
            </>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {displayedWallets.map((w) => {
            const IconComponent = WALLET_ICONS[w.icon] || Wallet;
            const typeLabel = WALLET_TYPE_OPTIONS.find((t) => t.value === w.wallet_type)?.label || 'Khác';
            const isArchived = w.status === 'ARCHIVED';

            return (
              <div
                key={w.wallet_id}
                className={`bg-bg-surface border border-border-subtle rounded-lg p-5 flex flex-col justify-between hover:border-accent-primary/40 transition-colors shadow-xs relative overflow-hidden ${
                  isArchived ? 'opacity-75' : ''
                }`}
              >
                {/* Accent top stripe */}
                <div
                  className="absolute top-0 left-0 right-0 h-1"
                  style={{ backgroundColor: w.color || '#10B981' }}
                />

                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div
                        className="w-9 h-9 rounded-md flex items-center justify-center shrink-0"
                        style={{
                          backgroundColor: `${w.color || '#10B981'}15`,
                          color: w.color || '#10B981',
                        }}
                      >
                        <IconComponent className="w-5 h-5" />
                      </div>
                      <div className="min-w-0 truncate">
                        <div className="flex items-center gap-1.5">
                          <h3 className="text-sm font-bold text-text-primary truncate">{cleanWalletName(w)}</h3>
                          {Boolean(w.is_default) && !isArchived && (
                            <span className="text-[10px] bg-accent-primary/10 text-accent-primary font-medium px-1.5 py-0.5 leading-none rounded shrink-0">
                              Mặc định
                            </span>
                          )}
                          {isArchived && (
                            <span className="text-[10px] bg-bg-elevated text-text-secondary font-medium px-1.5 py-0.5 leading-none rounded shrink-0">
                              Đã lưu trữ
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 mt-0.5 min-w-0">
                          <span className="text-[11px] text-text-secondary shrink-0">{typeLabel}</span>
                          {w.account_number && <AccountNumberBadge value={w.account_number} />}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-0.5 sm:gap-1 shrink-0">
                      {isArchived ? (
                        <button
                          type="button"
                          onClick={() => handleRestoreWallet(w)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 sm:px-2 sm:py-1 rounded text-xs font-medium text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer"
                          title="Khôi phục ví này"
                        >
                          <RotateCcw className="w-3.5 h-3.5" /> Khôi phục
                        </button>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => openAdjustBalanceModal(w)}
                            className="text-text-secondary hover:text-accent-primary p-2 sm:p-1.5 rounded hover:bg-bg-elevated transition-colors cursor-pointer"
                            title="Điều chỉnh số dư thực tế"
                          >
                            <SlidersHorizontal className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => openTransferModal(w.wallet_id)}
                            className="text-text-secondary hover:text-accent-primary p-2 sm:p-1.5 rounded hover:bg-bg-elevated transition-colors cursor-pointer"
                            title="Chuyển tiền từ ví này"
                          >
                            <ArrowRightLeft className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditWalletModal(w)}
                            className="text-text-secondary hover:text-accent-primary p-2 sm:p-1.5 rounded hover:bg-bg-elevated transition-colors cursor-pointer"
                            title="Chỉnh sửa thông tin ví"
                          >
                            <Edit2 className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => openArchiveWalletModal(w)}
                            disabled={archiving}
                            className="text-text-secondary hover:text-status-negative p-2 sm:p-1.5 rounded hover:bg-bg-elevated transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                            title="Lưu trữ ví này"
                          >
                            <Trash2 className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="mt-4 min-w-0">
                    <span className="text-[11px] text-text-secondary">Số dư hiện tại</span>
                    <div
                      className="text-lg sm:text-xl font-bold text-text-primary tabular-nums mt-0.5 truncate"
                      title={formatCurrency(w.balance, user?.currency || 'VND')}
                    >
                      {formatCurrency(w.balance, user?.currency || 'VND')}
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-text-secondary pt-2 border-t border-border-subtle/50">
                  <span className="truncate">Số dư ban đầu: {formatCurrency(w.initial_balance, user?.currency || 'VND')}</span>
                  <span className="shrink-0">{formatDate(w.created_at)}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Transfer Modal */}
      <Modal
        isOpen={transferModalOpen}
        onClose={() => {
          if (!walletModalOpen) setTransferModalOpen(false);
        }}
        title="Chuyển tiền nội bộ"
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleExecuteTransfer} className="space-y-4">
          {transferError && (
            <div className="p-3 rounded bg-red-500/10 border border-red-500/30 text-xs text-status-negative flex items-center gap-1.5">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{transferError}</span>
            </div>
          )}

          {/* Cặp ví nguồn → đích: 2 ô chung MỘT hàng, nằm TRÊN phần số tiền */}
          <TransferWalletFields
            wallets={activeWallets}
            fromWalletId={fromWalletId}
            toWalletId={toWalletId}
            onFromChange={(nextId) => {
              setFromWalletId(nextId);
              if (nextId === toWalletId) {
                const other = activeWallets.find((w) => w.wallet_id !== nextId);
                setToWalletId(other ? other.wallet_id : '');
              }
            }}
            onToChange={setToWalletId}
            onQuickAdd={(target) => openCreateWalletModal(target)}
            amount={transferAmount}
            currency="VND"
          />

          <CurrencyInput
            label="Số tiền"
            placeholder="0"
            value={transferAmount}
            onChange={(e) => setTransferAmount(e.target.value)}
            quickPresets
            required
          />

          <Input
            label="Ghi chú"
            type="text"
            placeholder="Nhập ghi chú"
            value={transferNote}
            onChange={(e) => setTransferNote(e.target.value)}
          />

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setTransferModalOpen(false)}
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={transferSubmitting}>
              Chuyển tiền
            </Button>
          </div>
        </form>
      </Modal>

      {/* Create / Edit Wallet Modal (stacked above Transfer Modal when opened from it) */}
      <WalletFormModal
        isOpen={walletModalOpen}
        onClose={() => setWalletModalOpen(false)}
        onSuccess={handleWalletSaved}
        editingWallet={editingWallet}
        defaultIsDefault={activeWallets.length === 0}
      />

      {/* Adjust Balance Modal */}
      <Modal
        isOpen={Boolean(adjustTarget)}
        onClose={() => {
          if (!adjusting) setAdjustTarget(null);
        }}
        title={`Điều chỉnh số dư: ${adjustTarget ? cleanWalletName(adjustTarget) : ''}`}
        maxWidth="max-w-md"
      >
        <form onSubmit={handleAdjustBalance} className="space-y-4">
          {adjustError && (
            <div className="p-2.5 rounded bg-red-500/10 border border-red-500/30 text-xs text-status-negative">
              {adjustError}
            </div>
          )}

          <div className="p-3 rounded bg-bg-elevated border border-border-subtle text-xs flex items-center justify-between">
            <span className="text-text-secondary">Số dư ghi sổ hiện tại</span>
            <span className="font-semibold text-text-primary tabular-nums">
              {formatCurrency(adjustTarget?.balance || 0, 'VND')}
            </span>
          </div>

          <CurrencyInput
            label="Số dư thực tế hiện có"
            placeholder="0"
            value={actualBalance}
            onChange={(e) => setActualBalance(e.target.value)}
            quickPresets
            required
          />

          {actualBalance !== '' && adjustTarget && Number(actualBalance) !== Number(adjustTarget.balance) && (
            <div className="text-xs text-text-secondary">
              Chênh lệch đối soát:{' '}
              <span
                className={`font-semibold tabular-nums ${
                  Number(actualBalance) - Number(adjustTarget.balance) > 0
                    ? 'text-status-positive'
                    : 'text-status-negative'
                }`}
              >
                {Number(actualBalance) - Number(adjustTarget.balance) > 0 ? '+' : '-'}
                {formatCurrency(Math.abs(Number(actualBalance) - Number(adjustTarget.balance)), 'VND')}
              </span>{' '}
              (hệ thống sẽ tự ghi nhận bút toán đối soát vào sổ giao dịch)
            </div>
          )}

          <Input
            label="Ghi chú đối soát"
            placeholder="VD: Kiểm đếm tiền mặt cuối tuần"
            value={adjustNote}
            onChange={(e) => setAdjustNote(e.target.value)}
          />

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setAdjustTarget(null)}
              disabled={adjusting}
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={adjusting}>
              Cập nhật số dư
            </Button>
          </div>
        </form>
      </Modal>

      {/* Archive Wallet Confirmation Modal */}
      <Modal
        isOpen={Boolean(archiveTarget)}
        onClose={closeArchiveWalletModal}
        title="Lưu trữ ví"
        maxWidth="max-w-sm"
      >
        <div className="space-y-4">
          <p className="text-xs text-text-secondary leading-relaxed">
            Bạn có chắc muốn lưu trữ ví{' '}
            <span className="font-semibold text-text-primary">
              {archiveTarget ? cleanWalletName(archiveTarget) : ''}
            </span>
            ? Ví sẽ ẩn khỏi danh sách chọn, các giao dịch cũ vẫn được giữ nguyên.
          </p>

          {archiveError && (
            <div className="p-2.5 rounded bg-red-500/10 border border-red-500/30 text-xs text-status-negative">
              {archiveError}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-1">
            <Button
              type="button"
              variant="secondary"
              onClick={closeArchiveWalletModal}
              disabled={archiving}
            >
              Hủy
            </Button>
            <Button
              type="button"
              variant="primary"
              loading={archiving}
              onClick={handleArchiveWallet}
            >
              Lưu trữ ví
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default Wallets;
