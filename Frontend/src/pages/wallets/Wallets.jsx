import React, { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import {
  Wallet,
  Plus,
  ArrowRightLeft,
  Edit2,
  Trash2,
  AlertCircle,
  Coins,
  QrCode,
  Link2,
} from 'lucide-react';
import { AppLogo } from '../../components/integrations/AppLogo';
import api from '../../services/api';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { CurrencyInput } from '../../components/common/CurrencyInput';
import { Modal } from '../../components/common/Modal';
import {
  WalletFormModal,
  WALLET_TYPE_OPTIONS,
  WALLET_ICONS,
} from '../../components/wallets/WalletFormModal';
import { ProviderLogo } from '../../components/wallets/ProviderLogo';
import { AccountNumberBadge } from '../../components/wallets/AccountNumberBadge';
import { WalletQrModal } from '../../components/wallets/WalletQrModal';
import { TransferWalletFields } from '../../components/wallets/TransferWalletFields';
import { findProviderByName, getProviderByToken } from '../../services/accountCatalog';
import { useAccountCatalog } from '../../hooks/useAccountCatalog';
import { getIdempotencyKey } from '../../utils/idempotency';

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
  // Đăng ký catalog thương hiệu (ngân hàng/ví điện tử) để logo luôn là bản mới nhất
  useAccountCatalog();
  const [wallets, setWallets] = useState([]);
  const [appsById, setAppsById] = useState({});
  const [totalBalance, setTotalBalance] = useState(0);
  const [loading, setLoading] = useState(true);

  // Modal states
  const [walletModalOpen, setWalletModalOpen] = useState(false);
  const [qrWallet, setQrWallet] = useState(null);
  const [walletTarget, setWalletTarget] = useState('destination');
  const [transferModalOpen, setTransferModalOpen] = useState(false);
  const [editingWallet, setEditingWallet] = useState(null);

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
  const transferAttempt = useRef(null);

  const loadWallets = async () => {
    setLoading(true);
    try {
      const [res, appsRes] = await Promise.all([
        api.get('/api/finance/wallets'),
        api.get('/api/integrations/apps').catch(() => ({ data: [] })),
      ]);
      const data = res.data || {};
      setWallets(data.wallets || []);
      setTotalBalance(data.total_balance || 0);
      const map = {};
      (appsRes.data || []).forEach((a) => {
        map[a.app_id] = a;
      });
      setAppsById(map);
    } catch (err) {
      console.error('Error loading wallets:', err);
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
    setFromWalletId(defaultFromId || (wallets[0]?.wallet_id || ''));
    const nextWallet = wallets.find((w) => w.wallet_id !== defaultFromId);
    setToWalletId(nextWallet ? nextWallet.wallet_id : '');
    setTransferAmount('');
    setTransferNote('');
    setTransferError('');
    setTransferModalOpen(true);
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

    try {
      const payload = {
        from_wallet_id: fromWalletId,
        to_wallet_id: toWalletId,
        amount: Number(transferAmount),
        note: transferNote.trim() || undefined,
      };
      await api.post('/api/finance/transfers', payload, {
        headers: {
          'Idempotency-Key': getIdempotencyKey(transferAttempt, payload),
        },
      });
      transferAttempt.current = null;
      setTransferModalOpen(false);
      await loadWallets();
    } catch (err) {
      setTransferError(err.message || 'Lỗi thực hiện chuyển tiền');
    } finally {
      setTransferSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Quản lý Ví & Nguồn tiền
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Theo dõi số dư khả dụng trên từng ví tiền mặt, thẻ ngân hàng, ví điện tử và luân chuyển dòng tiền.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {wallets.length >= 2 && (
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
          <div className="flex items-center gap-3.5">
            <div className="w-12 h-12 rounded-lg bg-accent-primary/10 text-accent-primary flex items-center justify-center">
              <Coins className="w-6 h-6" />
            </div>
            <div>
              <span className="text-xs text-text-secondary font-medium">Tổng tài sản khả dụng (Net Worth)</span>
              <div className="text-2xl font-bold text-text-primary tabular-nums tracking-tight">
                {formatCurrency(totalBalance, user?.currency || 'VND')}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-6 border-t md:border-t-0 md:border-l border-border-subtle pt-3 md:pt-0 md:pl-6 text-xs text-text-secondary">
            <div>
              <span className="block text-[11px]">Số lượng ví</span>
              <span className="text-sm font-semibold text-text-primary tabular-nums">{wallets.length} ví hoạt động</span>
            </div>
            <div>
              <span className="block text-[11px]">Đơn vị tiền tệ</span>
              <span className="text-sm font-semibold text-text-primary">{user?.currency || 'VND'}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Wallets Grid */}
      {loading ? (
        <div className="py-16 text-center text-xs text-text-secondary">
          Đang tải dữ liệu ví tài chính...
        </div>
      ) : wallets.length === 0 ? (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-12 text-center">
          <Wallet className="w-10 h-10 text-text-secondary/40 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-text-primary">
            Chưa có ví tiền hoặc tài khoản nào
          </h3>
          <p className="text-xs text-text-secondary mt-1 max-w-sm mx-auto">
            Tạo các ví tiền mặt, tài khoản ngân hàng hoặc ví điện tử để bắt đầu quản lý nguồn tiền.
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
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {wallets.map((w) => {
            const IconComponent = WALLET_ICONS[w.icon] || Wallet;
            const provider =
              getProviderByToken(w.icon) || findProviderByName(w.name, w.wallet_type);
            const typeLabel = WALLET_TYPE_OPTIONS.find((t) => t.value === w.wallet_type)?.label || 'Khác';

            return (
              <div
                key={w.wallet_id}
                className="bg-bg-surface border border-border-subtle rounded-lg p-5 flex flex-col justify-between hover:border-accent-primary/40 transition-colors shadow-xs relative overflow-hidden"
              >
                {/* Accent top stripe */}
                <div
                  className="absolute top-0 left-0 right-0 h-1"
                  style={{ backgroundColor: w.color || '#10B981' }}
                />

                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5 min-w-0">
                      {provider ? (
                        <div
                          className="w-9 h-9 rounded-md flex items-center justify-center shrink-0 bg-bg-elevated border border-border-subtle"
                          title={provider.name || provider.shortName}
                        >
                          <ProviderLogo provider={provider} size="sm" />
                        </div>
                      ) : (
                        <div
                          className="w-9 h-9 rounded-md flex items-center justify-center shrink-0"
                          style={{
                            backgroundColor: `${w.color || '#10B981'}15`,
                            color: w.color || '#10B981',
                          }}
                        >
                          <IconComponent className="w-5 h-5" />
                        </div>
                      )}
                      <div className="min-w-0 truncate">
                        <div className="flex items-center gap-1.5">
                          <h3 className="text-sm font-bold text-text-primary truncate">{cleanWalletName(w)}</h3>
                          {Boolean(w.is_default) && (
                            <span className="text-[10px] bg-accent-primary/10 text-accent-primary font-medium px-1.5 py-0.2 rounded shrink-0">
                              Mặc định
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 mt-0.5 min-w-0 flex-wrap">
                          <span className="text-[11px] text-text-secondary shrink-0">{typeLabel}</span>
                          {w.account_number && <AccountNumberBadge value={w.account_number} />}
                          {w.linked_app_id && (
                            <Link
                              to={
                                w.linked_connection_id
                                  ? `/integrations/connections/${w.linked_connection_id}`
                                  : `/integrations/${w.linked_app_id}`
                              }
                              className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-accent-primary/10 text-accent-primary text-[10px] font-medium hover:bg-accent-primary/15 transition-colors"
                              title="Ví đang kết nối tự động — bấm để xem ở trang Ứng dụng liên kết"
                            >
                              <AppLogo
                                appId={w.linked_app_id}
                                name={appsById[w.linked_app_id]?.name || w.linked_app_id}
                                brandColor={appsById[w.linked_app_id]?.brand_color}
                                size="xs"
                              />
                              <span>{appsById[w.linked_app_id]?.name || w.linked_app_id}</span>
                            </Link>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
                      {w.wallet_type === 'BANK' && (
                        <button
                          type="button"
                          onClick={() => setQrWallet(w)}
                          aria-label={`Hiện mã QR nhận tiền cho ${cleanWalletName(w)}`}
                          className="text-text-secondary hover:text-accent-primary p-1 rounded hover:bg-bg-elevated transition-colors"
                          title="Hiện mã QR nhận chuyển khoản"
                        >
                          <QrCode className="w-3.5 h-3.5" />
                        </button>
                      )}
                      <button
                        onClick={() => openTransferModal(w.wallet_id)}
                        className="text-text-secondary hover:text-accent-primary p-1 rounded hover:bg-bg-elevated transition-colors"
                        title="Chuyển tiền từ ví này"
                      >
                        <ArrowRightLeft className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => openEditWalletModal(w)}
                        className="text-text-secondary hover:text-accent-primary p-1 rounded hover:bg-bg-elevated transition-colors"
                        title="Chỉnh sửa thông tin ví"
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => openArchiveWalletModal(w)}
                        disabled={archiving}
                        className="text-text-secondary hover:text-status-negative p-1 rounded hover:bg-bg-elevated transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                        title="Lưu trữ ví này"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  <div className="mt-4 pt-3 border-t border-border-subtle">
                    <span className="text-[11px] text-text-secondary">Số dư hiện tại</span>
                    <div className="text-xl font-bold text-text-primary tabular-nums mt-0.5">
                      {formatCurrency(w.balance, user?.currency || 'VND')}
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex items-center justify-between text-[11px] text-text-secondary pt-2 border-t border-border-subtle/50">
                  <span>Số dư ban đầu: {formatCurrency(w.initial_balance, user?.currency || 'VND')}</span>
                  <span>{formatDate(w.created_at)}</span>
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
        title="Chuyển tiền nội bộ giữa các ví"
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleExecuteTransfer} className="space-y-4">
          {transferError && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-center gap-1.5">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{transferError}</span>
            </div>
          )}

          {/* Cặp ví nguồn → đích: 2 ô chung MỘT hàng, nằm TRÊN phần số tiền */}
          <TransferWalletFields
            wallets={wallets}
            fromWalletId={fromWalletId}
            toWalletId={toWalletId}
            onFromChange={(nextId) => {
              setFromWalletId(nextId);
              if (nextId === toWalletId) {
                const other = wallets.find((w) => w.wallet_id !== nextId);
                setToWalletId(other ? other.wallet_id : '');
              }
            }}
            onToChange={setToWalletId}
            onQuickAdd={(target) => openCreateWalletModal(target)}
            amount={transferAmount}
            currency={user?.currency || 'VND'}
          />

          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Số tiền chuyển (VNĐ) <span className="text-status-negative">*</span>
            </label>
            <CurrencyInput
              placeholder="0"
              value={transferAmount}
              onChange={(e) => setTransferAmount(e.target.value)}
              required
            />
          </div>

          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Ghi chú chuyển tiền
            </label>
            <Input
              type="text"
              placeholder="Ví dụ: Rút tiền ATM, Nạp tiền MoMo..."
              value={transferNote}
              onChange={(e) => setTransferNote(e.target.value)}
            />
          </div>

          {/* Dải "số dư sau chuyển" đã nằm trong TransferWalletFields ở trên */}
          <p className="text-[11px] text-text-secondary/70 italic">
            * Giao dịch chuyển tiền nội bộ không ảnh hưởng đến báo cáo Ngân sách chi tiêu hàng tháng.
          </p>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setTransferModalOpen(false)}
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={transferSubmitting}>
              Xác nhận chuyển tiền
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
        defaultIsDefault={wallets.length === 0}
      />

      <WalletQrModal
        wallet={qrWallet}
        provider={
          qrWallet
            ? getProviderByToken(qrWallet.icon) ||
            findProviderByName(qrWallet.name, qrWallet.wallet_type)
            : null
        }
        onClose={() => setQrWallet(null)}
        onEdit={(wallet) => {
          setQrWallet(null);
          openEditWalletModal(wallet);
        }}
      />

      {/* Archive Wallet Confirmation Modal */}
      <Modal
        isOpen={Boolean(archiveTarget)}
        onClose={closeArchiveWalletModal}
        title="Lưu trữ ví này?"
        maxWidth="max-w-sm"
      >
        <div className="space-y-4">
          <p className="text-xs text-text-secondary leading-relaxed">
            Ví{' '}
            <span className="font-semibold text-text-primary">
              {archiveTarget ? cleanWalletName(archiveTarget) : ''}
            </span>
            {' '}sẽ được chuyển vào lưu trữ: ví không còn hiển thị trong danh sách và trong ô chọn ví khi ghi
            giao dịch. Toàn bộ giao dịch cũ vẫn được giữ nguyên.
          </p>
          {archiveTarget?.linked_connection_id && (
            <div className="p-2.5 rounded-md bg-status-warning/10 border border-status-warning/30 text-[11px] text-text-primary flex items-start gap-2">
              <Link2 className="w-3.5 h-3.5 text-status-warning shrink-0 mt-0.5" />
              <span>
                Ví này đang kết nối với{' '}
                <strong>{appsById[archiveTarget.linked_app_id]?.name || archiveTarget.linked_app_id}</strong>.
                Lưu trữ ví cũng sẽ <strong>ngắt kết nối</strong> này — số dư và giao dịch sẽ không còn được tự động cập nhật.
              </span>
            </div>
          )}

          {archiveError && (
            <div className="flex items-start gap-2 bg-status-negative/10 border border-status-negative/30 rounded-md p-2.5">
              <AlertCircle className="w-3.5 h-3.5 text-status-negative mt-0.5 shrink-0" />
              <p className="text-[11px] text-status-negative">{archiveError}</p>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={closeArchiveWalletModal}
              disabled={archiving}
            >
              Hủy
            </Button>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              icon={Trash2}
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
