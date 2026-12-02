import React, { useState, useEffect } from 'react';
import {
  Wallet,
  Plus,
  ArrowRightLeft,
  Edit2,
  Trash2,
  AlertCircle,
  Coins,
  Link2,
  RefreshCw,
  Unlink,
  Zap,
} from 'lucide-react';
import api, { createIdempotencyKey } from '../../services/api';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { CurrencyInput } from '../../components/common/CurrencyInput';
import { Select } from '../../components/common/Select';
import { Modal } from '../../components/common/Modal';
import {
  WalletFormModal,
  WALLET_TYPE_OPTIONS,
  WALLET_ICONS,
} from '../../components/wallets/WalletFormModal';
import { BankHubConnectModal } from '../../components/wallets/BankHubConnectModal';
import { SandboxMockTxModal } from '../../components/wallets/SandboxMockTxModal';
import { BankLogo, inferBankBrand } from '../../components/wallets/BankLogo';

export const Wallets = () => {
  const { user } = useAuth();
  const [wallets, setWallets] = useState([]);
  const [connections, setConnections] = useState([]);
  const [bankhubStatus, setBankhubStatus] = useState({ env: 'sandbox' });
  const [totalBalance, setTotalBalance] = useState(0);
  const [loading, setLoading] = useState(true);
  const [syncingId, setSyncingId] = useState(null);
  const [togglingId, setTogglingId] = useState(null);

  // Modal states
  const [walletModalOpen, setWalletModalOpen] = useState(false);
  const [walletTarget, setWalletTarget] = useState('destination');
  const [transferModalOpen, setTransferModalOpen] = useState(false);
  const [editingWallet, setEditingWallet] = useState(null);
  const [bankHubModalOpen, setBankHubModalOpen] = useState(false);
  const [bankHubModalMode, setBankHubModalMode] = useState(null);
  const [mockTxConnection, setMockTxConnection] = useState(null);

  // Transfer form state
  const [fromWalletId, setFromWalletId] = useState('');
  const [toWalletId, setToWalletId] = useState('');
  const [transferAmount, setTransferAmount] = useState('');
  const [transferNote, setTransferNote] = useState('');
  const [transferSubmitting, setTransferSubmitting] = useState(false);
  const [transferError, setTransferError] = useState('');
  const [transferIdempotencyKey, setTransferIdempotencyKey] = useState(() => createIdempotencyKey());

  const loadWallets = async () => {
    setLoading(true);
    try {
      const [wRes, cRes, sRes] = await Promise.allSettled([
        api.get('/api/finance/wallets'),
        api.get('/api/bankhub/connections'),
        api.get('/api/bankhub/status'),
      ]);
      if (wRes.status === 'fulfilled') {
        const data = wRes.value.data || {};
        setWallets(data.wallets || []);
        setTotalBalance(data.total_balance || 0);
      }
      if (cRes.status === 'fulfilled') {
        setConnections(cRes.value.data || []);
      }
      if (sRes.status === 'fulfilled' && sRes.value.data) {
        setBankhubStatus(sRes.value.data);
      }
    } catch (err) {
      console.error('Error loading wallets:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get('sepay') === 'callback') {
      api.post('/api/bankhub/connections/refresh')
        .catch(() => {})
        .finally(() => {
          window.history.replaceState({}, '', window.location.pathname);
          loadWallets();
        });
    } else {
      loadWallets();
    }
  }, []);

  const openBankHubConnect = (mode = null) => {
    setBankHubModalMode(mode);
    setBankHubModalOpen(true);
  };

  const handleSyncConnection = async (conn) => {
    if (!conn?.connection_id || syncingId === conn.connection_id) return;
    setSyncingId(conn.connection_id);
    try {
      await api.post(`/api/bankhub/connections/${conn.connection_id}/sync`);
      await loadWallets();
    } catch (err) {
      alert(err.message || 'Không thể đồng bộ giao dịch');
    } finally {
      setSyncingId(null);
    }
  };

  const handleToggleConnection = async (conn) => {
    if (!conn?.connection_id || togglingId === conn.connection_id) return;
    const isConnected = conn.status === 'CONNECTED';
    if (isConnected && !window.confirm(`Ngắt đồng bộ SePay Bank Hub cho ${conn.bank_brand} (${conn.account_number_masked})?`)) {
      return;
    }
    setTogglingId(conn.connection_id);
    try {
      const action = isConnected ? 'unlink' : 'reactivate';
      const res = await api.post(`/api/bankhub/connections/${conn.connection_id}/${action}`);
      if (res.data?.hosted_link_url) {
        openBankHubConnect({
          purpose: isConnected ? 'UNLINK_BANK_ACCOUNT' : 'REACTIVATE_BANK_ACCOUNT',
          connectionId: conn.connection_id,
          title: isConnected ? 'Ngắt kết nối SePay Bank Hub' : 'Kích hoạt lại SePay Bank Hub',
        });
      } else {
        await loadWallets();
      }
    } catch (err) {
      alert(err.message || 'Thao tác thất bại');
    } finally {
      setTogglingId(null);
    }
  };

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
    const initialFromId = defaultFromId || (wallets[0]?.wallet_id || '');
    setFromWalletId(initialFromId);
    const nextWallet = wallets.find((w) => w.wallet_id !== initialFromId);
    setToWalletId(nextWallet ? nextWallet.wallet_id : '');
    setTransferAmount('');
    setTransferNote('');
    setTransferError('');
    setTransferIdempotencyKey(createIdempotencyKey());
    setTransferModalOpen(true);
  };

  const handleArchiveWallet = async (w) => {
    const conn = connectionByWalletId[w.wallet_id];
    const isLinkedBankHub = w.sync_provider === 'SEPAY_BANKHUB' && conn && conn.status === 'CONNECTED';

    if (isLinkedBankHub) {
      if (
        !window.confirm(
          `Ví "${w.name}" đang liên kết với SePay Bank Hub. Hệ thống sẽ mở giao diện SePay để hủy liên kết tài khoản trước khi xóa/lưu trữ ví. Tiếp tục?`
        )
      ) {
        return;
      }
      openBankHubConnect({
        purpose: 'UNLINK_BANK_ACCOUNT',
        connectionId: conn.connection_id,
        archiveWalletIdAfter: w.wallet_id,
        title: `Hủy liên kết & xóa ví ${w.name}`,
      });
      return;
    }

    if (!window.confirm(`Bạn có chắc chắn muốn lưu trữ ví "${w.name}"? Ví sẽ bị ẩn khỏi danh sách chọn.`)) {
      return;
    }
    try {
      await api.delete(`/api/finance/wallets/${w.wallet_id}`);
      await loadWallets();
    } catch (err) {
      alert(err.message || 'Không thể lưu trữ ví');
    }
  };

  const handleExecuteTransfer = async (e) => {
    e.preventDefault();
    if (transferSubmitting) return;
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
      await api.post(
        '/api/finance/transfers',
        {
          from_wallet_id: fromWalletId,
          to_wallet_id: toWalletId,
          amount: Number(transferAmount),
          note: transferNote.trim() || undefined,
        },
        { headers: { 'Idempotency-Key': transferIdempotencyKey } }
      );
      setTransferModalOpen(false);
      await loadWallets();
    } catch (err) {
      setTransferError(err.message || 'Lỗi thực hiện chuyển tiền');
    } finally {
      setTransferSubmitting(false);
    }
  };

  const fromWalletObj = wallets.find((w) => w.wallet_id === fromWalletId);
  const toWalletObj = wallets.find((w) => w.wallet_id === toWalletId);
  const connectionByWalletId = connections.reduce((acc, c) => {
    if (c.wallet_id) acc[c.wallet_id] = c;
    return acc;
  }, {});
  const manualBankWallets = wallets.filter(
    (w) => w.wallet_type === 'BANK' && w.sync_provider !== 'SEPAY_BANKHUB'
  );
  const isSandboxMode = bankhubStatus?.env === 'sandbox';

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
        <div className="flex flex-wrap items-center gap-2">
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
            variant="secondary"
            size="sm"
            icon={Link2}
            onClick={() => openBankHubConnect()}
          >
            Kết nối SePay Bank Hub
          </Button>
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
            const typeLabel = WALLET_TYPE_OPTIONS.find((t) => t.value === w.wallet_type)?.label || 'Khác';
            const isBankHub = w.sync_provider === 'SEPAY_BANKHUB';
            const resolvedBankBrand = w.bank_brand || (w.wallet_type === 'BANK' ? inferBankBrand(w.name) : '');
            const conn = connectionByWalletId[w.wallet_id];
            const isConnected = (conn?.status || w.sync_status) === 'CONNECTED';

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
                      {(isBankHub || resolvedBankBrand) ? (
                        <BankLogo brand={resolvedBankBrand} size="md" />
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
                          <h3 className="text-sm font-bold text-text-primary truncate">{w.name}</h3>
                          {Boolean(w.is_default) && (
                            <span className="text-[10px] bg-accent-primary/10 text-accent-primary font-medium px-1.5 py-0.2 rounded shrink-0">
                              Mặc định
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 flex-wrap mt-0.5">
                          <span className="text-[11px] text-text-secondary">{typeLabel}</span>
                          {isBankHub ? (
                            <span
                              className={`text-[10px] font-medium px-1.5 py-0.2 rounded ${
                                isConnected
                                  ? 'bg-status-positive/10 text-status-positive'
                                  : 'bg-status-warning/10 text-status-warning'
                              }`}
                            >
                              SePay Bank Hub • {isConnected ? 'Đã kết nối' : 'Ngắt kết nối'}
                            </span>
                          ) : (
                            w.wallet_type === 'BANK' && (
                              <span className="text-[10px] font-medium px-1.5 py-0.2 rounded bg-bg-elevated text-text-secondary">
                                Thủ công
                              </span>
                            )
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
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
                        onClick={() => handleArchiveWallet(w)}
                        className="text-text-secondary hover:text-status-negative p-1 rounded hover:bg-bg-elevated transition-colors"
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

                  {isBankHub && conn && (
                    <div className="mt-3 pt-2.5 border-t border-border-subtle/60 flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        disabled={!isConnected || syncingId === conn.connection_id}
                        onClick={() => handleSyncConnection(conn)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium rounded-sm border border-border-subtle bg-bg-elevated hover:border-accent-primary text-text-primary disabled:opacity-50 transition-colors cursor-pointer"
                      >
                        <RefreshCw className={`w-3 h-3 ${syncingId === conn.connection_id ? 'animate-spin' : ''}`} />
                        Đồng bộ
                      </button>
                      <button
                        type="button"
                        disabled={togglingId === conn.connection_id}
                        onClick={() => handleToggleConnection(conn)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium rounded-sm border border-border-subtle bg-bg-surface hover:bg-bg-elevated text-text-secondary disabled:opacity-50 transition-colors cursor-pointer"
                      >
                        <Unlink className="w-3 h-3" />
                        {isConnected ? 'Ngắt kết nối' : 'Kết nối lại'}
                      </button>
                      {isSandboxMode && isConnected && (
                        <button
                          type="button"
                          onClick={() => setMockTxConnection(conn)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium rounded-sm border border-accent-primary/30 bg-accent-primary/10 text-accent-primary hover:bg-accent-primary/15 transition-colors cursor-pointer"
                        >
                          <Zap className="w-3 h-3" />
                          Giả lập GD
                        </button>
                      )}
                    </div>
                  )}
                </div>

                <div className="mt-3 flex items-center justify-between text-[11px] text-text-secondary pt-2 border-t border-border-subtle/50">
                  <span>
                    {isBankHub && w.last_synced_at
                      ? `Đồng bộ: ${formatDate(w.last_synced_at, true)}`
                      : `Số dư ban đầu: ${formatCurrency(w.initial_balance, user?.currency || 'VND')}`}
                  </span>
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

          <div className={`grid grid-cols-1 ${wallets.length >= 2 ? 'sm:grid-cols-2' : ''} gap-3`}>
            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                Từ ví nguồn <span className="text-status-negative">*</span>
              </label>
              <div className="flex items-center gap-2">
                <Select
                  containerClassName="flex-1 min-w-0"
                  className="w-full"
                  value={fromWalletId}
                  emptyText="Chưa có ví tài chính nào"
                  onChange={(e) => {
                    if (e.target.value === '__ADD_WALLET__') {
                      openCreateWalletModal('source');
                      return;
                    }
                    const nextId = e.target.value;
                    setFromWalletId(nextId);
                    if (nextId === toWalletId) {
                      const other = wallets.find((w) => w.wallet_id !== nextId);
                      setToWalletId(other ? other.wallet_id : '');
                    }
                  }}
                  placeholder={
                    !fromWalletId
                      ? wallets.length === 0
                        ? '-- Chưa có ví nào --'
                        : '-- Chọn ví nguồn --'
                      : undefined
                  }
                  options={[
                    ...wallets.map((w) => ({
                      value: w.wallet_id,
                      label: `${w.name} (${formatCurrency(w.balance, user?.currency || 'VND')})`,
                    })),
                    { value: '__ADD_WALLET__', label: '+ Thêm Ví mới...' },
                  ]}
                />
                {wallets.length === 0 && (
                  <button
                    type="button"
                    onClick={() => openCreateWalletModal('source')}
                    className="h-9 px-2.5 shrink-0 inline-flex items-center gap-1 text-xs font-medium rounded border border-dashed border-accent-primary/60 bg-accent-primary/10 text-accent-primary hover:bg-accent-primary/15 transition-colors cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Thêm Ví
                  </button>
                )}
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                Đến ví đích <span className="text-status-negative">*</span>
              </label>
              <div className="flex items-center gap-2">
                <Select
                  containerClassName="flex-1 min-w-0"
                  className="w-full"
                  value={toWalletId}
                  emptyText="Chưa có ví đích phù hợp"
                  onChange={(e) => {
                    if (e.target.value === '__ADD_WALLET__') {
                      openCreateWalletModal('destination');
                      return;
                    }
                    setToWalletId(e.target.value);
                  }}
                  placeholder={
                    !toWalletId
                      ? wallets.length < 2
                        ? '-- Chưa có ví đích --'
                        : '-- Chọn ví đích --'
                      : undefined
                  }
                  options={[
                    ...wallets.map((w) => ({
                      value: w.wallet_id,
                      label: `${w.name} (${formatCurrency(w.balance, user?.currency || 'VND')})`,
                      disabled: w.wallet_id === fromWalletId,
                    })),
                    { value: '__ADD_WALLET__', label: '+ Thêm Ví mới...' },
                  ]}
                />
                {wallets.length < 2 && (
                  <button
                    type="button"
                    onClick={() => openCreateWalletModal('destination')}
                    className="h-9 px-2.5 shrink-0 inline-flex items-center gap-1 text-xs font-medium rounded border border-dashed border-accent-primary/60 bg-accent-primary/10 text-accent-primary hover:bg-accent-primary/15 transition-colors cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Thêm Ví
                  </button>
                )}
              </div>
            </div>
          </div>

          <div>
            <CurrencyInput
              label="Số tiền chuyển (VNĐ)"
              placeholder="0"
              value={transferAmount}
              onChange={(e) => setTransferAmount(e.target.value)}
              quickPresets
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

          {/* Transfer Preview Card */}
          {fromWalletObj && toWalletObj && transferAmount && Number(transferAmount) > 0 && (
            <div className="bg-bg-elevated border border-border-subtle rounded-md p-3 text-xs space-y-1.5">
              <div className="flex justify-between text-text-secondary">
                <span>Số dư {fromWalletObj.name} sau chuyển:</span>
                <span className="font-semibold text-status-negative tabular-nums">
                  {formatCurrency(Number(fromWalletObj.balance) - Number(transferAmount), user?.currency || 'VND')}
                </span>
              </div>
              <div className="flex justify-between text-text-secondary">
                <span>Số dư {toWalletObj.name} sau chuyển:</span>
                <span className="font-semibold text-status-positive tabular-nums">
                  {formatCurrency(Number(toWalletObj.balance) + Number(transferAmount), user?.currency || 'VND')}
                </span>
              </div>
              <p className="text-[11px] text-text-secondary/70 italic pt-1 border-t border-border-subtle">
                * Giao dịch chuyển tiền nội bộ không ảnh hưởng đến báo cáo Ngân sách chi tiêu hàng tháng.
              </p>
            </div>
          )}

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
        onConnectBankHub={() => openBankHubConnect()}
      />

      {/* SePay Bank Hub Connect Modal */}
      <BankHubConnectModal
        isOpen={bankHubModalOpen}
        onClose={() => setBankHubModalOpen(false)}
        onSuccess={loadWallets}
        manualBankWallets={manualBankWallets}
        initialMode={bankHubModalMode}
      />

      {/* Sandbox Mock Transaction Modal */}
      <SandboxMockTxModal
        isOpen={Boolean(mockTxConnection)}
        onClose={() => setMockTxConnection(null)}
        connection={mockTxConnection}
        onSuccess={loadWallets}
      />
    </div>
  );
};

export default Wallets;
