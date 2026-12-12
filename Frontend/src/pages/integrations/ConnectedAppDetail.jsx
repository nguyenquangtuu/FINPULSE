import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Plus,
  RefreshCw,
  Edit2,
  Link2,
  Unlink,
  Wallet,
  ExternalLink,
  ArrowDownLeft,
  ArrowUpRight,
  BookOpenCheck,
  CheckCircle2,
  Clock3,
  AlertCircle,
  WifiOff,
  User,
  MapPin,
  Calendar,
  Info,
  StickyNote,
  Settings,
  MoreVertical,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Modal } from '../../components/common/Modal';
import { Select } from '../../components/common/Select';
import { AppLogo } from '../../components/integrations/AppLogo';
import { LinkAppModal } from '../../components/integrations/LinkAppModal';
import { ProviderLogo } from '../../components/wallets/ProviderLogo';
import { useAccountCatalog } from '../../hooks/useAccountCatalog';

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}/;

/** "2026-12-05T10:20:00" -> "05/12/2026"; trả về '' nếu không phải ngày hợp lệ (VD: "HK1 2026-2027"). */
const formatShortDate = (raw) => {
  const s = String(raw || '');
  if (!ISO_DATE_RE.test(s)) return '';
  const [y, m, d] = s.slice(0, 10).split('-');
  return `${d}/${m}/${y}`;
};

/** "2026-12-10T21:05:00" -> "21:05, 10/12/2026" */
const formatDateTime = (raw) => {
  if (!raw) return '';
  const dt = new Date(raw);
  if (Number.isNaN(dt.getTime())) return '';
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(dt.getHours())}:${pad(dt.getMinutes())}, ${pad(dt.getDate())}/${pad(
    dt.getMonth() + 1
  )}/${dt.getFullYear()}`;
};

export const ConnectedAppDetail = () => {
  const { connectionId, appId: routeAppId } = useParams();
  const navigate = useNavigate();
  const { showToast } = useNotifications();
  const catalog = useAccountCatalog();

  const [apps, setApps] = useState([]);
  const [connections, setConnections] = useState([]);
  const [wallets, setWallets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);

  // Xem nhanh giao dịch đã ghi trong Sổ thu chi ngay tại chỗ
  const [inspectTxModal, setInspectTxModal] = useState(null); // { item, loading, tx, error }

  const [syncingId, setSyncingId] = useState('');
  const [relinkingId, setRelinkingId] = useState('');
  const [savingPolicy, setSavingPolicy] = useState(false);
  const [linkModalOpen, setLinkModalOpen] = useState(false);

  // Ghi hóa đơn ĐÃ THANH TOÁN vào Sổ thu chi (đơn lẻ hoặc hàng loạt)
  const [billRecordModal, setBillRecordModal] = useState(null); // { conn, items: [...] }
  const [billWalletId, setBillWalletId] = useState('');
  const [billDeductBalance, setBillDeductBalance] = useState(true);
  const [recordingBill, setRecordingBill] = useState(false);
  const [recordBillError, setRecordBillError] = useState('');
  const [selectedItemIds, setSelectedItemIds] = useState([]);

  // Xác nhận ngắt kết nối
  const [unlinkTarget, setUnlinkTarget] = useState(null);
  const [unlinking, setUnlinking] = useState(false);
  const [unlinkError, setUnlinkError] = useState('');

  // Chỉnh sửa tên gợi nhớ & ghi chú riêng
  const [editTarget, setEditTarget] = useState(null);
  const [editLabel, setEditLabel] = useState('');
  const [editAddressNote, setEditAddressNote] = useState('');
  const [editPersonalNote, setEditPersonalNote] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);
  const [editError, setEditError] = useState('');

  // Modal cấu hình tự động ghi sổ (dành cho hóa đơn tiện ích)
  const [policyModalOpen, setPolicyModalOpen] = useState(false);
  const [actionsMenuOpen, setActionsMenuOpen] = useState(false);

  const providersByCode = useMemo(() => {
    const map = new Map();
    (catalog.banks || []).forEach((b) => map.set(b.code.toUpperCase(), b));
    (catalog.eWallets || []).forEach((w) => map.set(w.code.toUpperCase(), w));
    return map;
  }, [catalog]);

  const activeWallets = useMemo(
    () => (wallets || []).filter((w) => w.status === 'ACTIVE'),
    [wallets]
  );

  const walletsById = useMemo(() => {
    const map = new Map();
    wallets.forEach((w) => map.set(w.wallet_id, w));
    return map;
  }, [wallets]);

  const categoriesById = useMemo(() => {
    const map = new Map();
    categories.forEach((c) => map.set(c.category_id, c));
    return map;
  }, [categories]);

  const activeConn = useMemo(() => {
    if (connectionId) {
      return connections.find((c) => c.connection_id === connectionId) || null;
    }
    if (routeAppId) {
      return connections.find((c) => c.app_id === routeAppId) || null;
    }
    return null;
  }, [connections, connectionId, routeAppId]);

  const resolvedAppId = activeConn?.app_id || routeAppId || '';
  const appDef = useMemo(
    () => apps.find((a) => a.app_id === resolvedAppId) || null,
    [apps, resolvedAppId]
  );

  const loadData = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const [appsRes, connsRes, walletsRes, catsRes] = await Promise.all([
        api.get('/api/integrations/apps'),
        api.get('/api/integrations/connections'),
        api.get('/api/finance/wallets?include_archived=true'),
        api.get('/api/categories?format=flat&include_archived=true').catch(() => ({ data: [] })),
      ]);
      const allConns = connsRes.data || [];
      setApps(appsRes.data || []);
      setConnections(allConns);
      setWallets(walletsRes.data?.wallets || []);
      setCategories(catsRes.data || []);

      // Legacy `/integrations/:appId` URL -> redirect to its first connection's dedicated URL
      if (!connectionId && routeAppId) {
        const firstMatch = allConns.find((c) => c.app_id === routeAppId);
        if (firstMatch) {
          navigate(`/integrations/connections/${firstMatch.connection_id}`, { replace: true });
        }
      }
    } catch (err) {
      showToast(
        'Không thể tải thông tin ứng dụng',
        err.message || 'Vui lòng kiểm tra kết nối mạng và thử lại.',
        'ERROR'
      );
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    setSelectedItemIds([]);
    loadData();
  }, [connectionId, routeAppId]);

  const getHolderName = (conn) =>
    conn?.metadata?.account_holder ||
    conn?.metadata?.customer_name ||
    conn?.metadata?.student_name ||
    conn?.metadata?.subscriber_name ||
    '';

  /** Tên ngắn gọn để nhắc tới 1 kết nối trong câu: "MBBank ****4321" / "Mã PE010029384". */
  const describeConn = (conn) => {
    if (!conn) return '';
    const prov = conn.provider_code
      ? providersByCode.get(String(conn.provider_code).toUpperCase())
      : null;
    if (prov) return `${prov.shortName} ${conn.masked_identifier}`;
    return conn.masked_identifier;
  };

  const handleSyncConnection = async (conn) => {
    if (!conn || syncingId) return;
    const name = appDef?.name || conn.app_name;
    setSyncingId(conn.connection_id);
    try {
      const res = await api.post(`/api/integrations/connections/${conn.connection_id}/sync`);
      const items = res.data?.items || [];
      const ledgerCnt = res.data?.ledger_synced_count || 0;
      const matchedCnt = res.data?.matched_existing_count || 0;
      const balReconciled = Boolean(res.data?.balance_reconciled);
      const unpaid = items.filter(
        (it) => it.item_kind === 'BILL' && String(it.item_status).toUpperCase() !== 'PAID'
      ).length;

      const parts = [];
      if (ledgerCnt > 0) parts.push(`Đã ghi thêm ${ledgerCnt} giao dịch mới vào Sổ thu chi`);
      if (matchedCnt > 0) parts.push(`Đã tự khớp ${matchedCnt} hóa đơn với giao dịch có sẵn`);
      if (balReconciled) parts.push('Số dư ví đã được đối chiếu khớp với ngân hàng');
      if (!parts.length) {
        if (conn.app_group === 'UTILITY_BILL') {
          parts.push(unpaid > 0 ? `Bạn còn ${unpaid} hóa đơn chưa thanh toán` : 'Không có hóa đơn mới');
        } else {
          parts.push('Không có phát sinh mới kể từ lần kiểm tra trước');
        }
      }
      showToast(`Đã cập nhật dữ liệu từ ${name}`, parts.join(' · ') + '.');
      await loadData(true);
    } catch (err) {
      const msg =
        err.message ||
        `Không kết nối được với ${name}. Dịch vụ của đối tác đang tạm gián đoạn, vui lòng thử lại sau ít phút.`;
      showToast(`Không thể đồng bộ với ${name}`, msg, 'ERROR');
      await loadData(true);
    } finally {
      setSyncingId('');
    }
  };

  const handleRelinkConnection = async (conn) => {
    if (!conn || relinkingId) return;
    const name = appDef?.name || conn.app_name;
    setRelinkingId(conn.connection_id);
    try {
      await api.post(`/api/integrations/connections/${conn.connection_id}/relink`, {});
      showToast(
        `Đã kết nối lại với ${name}`,
        'Ví và lịch sử giao dịch cũ vẫn được giữ nguyên. Dữ liệu mới nhất đã được cập nhật.'
      );
      await loadData(true);
    } catch (err) {
      showToast(
        `Chưa thể kết nối lại với ${name}`,
        err.message || 'Vui lòng kiểm tra thông tin tài khoản hoặc thử lại sau ít phút.',
        'ERROR'
      );
      await loadData(true);
    } finally {
      setRelinkingId('');
    }
  };

  const handleLinkedSuccess = async (createdConn) => {
    showToast(
      appDef?.name ? `Đã kết nối ${appDef.name}` : 'Đã thêm kết nối mới',
      createdConn?.masked_identifier ? `${describeConn(createdConn)} đã sẵn sàng đồng bộ.` : ''
    );
    if (createdConn?.connection_id) {
      navigate(`/integrations/connections/${createdConn.connection_id}`, { replace: true });
    } else {
      await loadData(true);
    }
  };

  const openRecordPaidBillModal = (conn, itemsInput) => {
    const itemsList = Array.isArray(itemsInput) ? itemsInput : [itemsInput];
    if (!itemsList.length) return;
    setRecordBillError('');
    const defaultW =
      (conn.default_expense_wallet_id && walletsById.get(conn.default_expense_wallet_id)) ||
      activeWallets.find((w) => w.is_default) ||
      activeWallets[0];
    setBillWalletId(defaultW ? defaultW.wallet_id : '');
    // Hóa đơn lịch sử (trước ngày liên kết) mặc định KHÔNG trừ số dư ví hiện tại
    const allNew = itemsList.every((it) => !it.is_historical);
    setBillDeductBalance(allNew);
    setBillRecordModal({ conn, items: itemsList });
  };

  const handleConfirmRecordBill = async () => {
    if (!billRecordModal || recordingBill) return;
    setRecordingBill(true);
    setRecordBillError('');
    const { conn, items } = billRecordModal;
    try {
      const w = walletsById.get(billWalletId);
      if (items.length === 1) {
        const it = items[0];
        const res = await api.post(
          `/api/integrations/connections/${conn.connection_id}/items/${it.item_id}/record-expense`,
          { wallet_id: billWalletId || null, adjust_wallet_balance: billDeductBalance }
        );
        setBillRecordModal(null);
        setSelectedItemIds((prev) => prev.filter((id) => id !== it.item_id));
        if (res?.data?.matched_existing) {
          showToast(
            'Đã khớp với giao dịch có sẵn',
            'Hóa đơn này trùng với một khoản chi đã có trong Sổ thu chi nên không bị ghi lặp.',
            'INFO'
          );
        } else if (res?.data?.already_recorded) {
          showToast('Hóa đơn đã có trong Sổ thu chi', 'Khoản chi này đã được ghi trước đó nên không bị trừ lại.', 'INFO');
        } else {
          showToast(
            'Đã ghi hóa đơn vào Sổ thu chi',
            billDeductBalance
              ? `${formatCurrency(it.amount || 0, 'VND')} đã được trừ khỏi ${w ? w.name : 'ví mặc định'}.`
              : `${formatCurrency(it.amount || 0, 'VND')} đã được ghi vào báo cáo (không làm thay đổi số dư ví hiện tại).`
          );
        }
      } else {
        const res = await api.post(`/api/integrations/connections/${conn.connection_id}/items/batch-record`, {
          item_ids: items.map((i) => i.item_id),
          wallet_id: billWalletId || null,
          adjust_wallet_balance: billDeductBalance,
        });
        const d = res?.data || {};
        setBillRecordModal(null);
        setSelectedItemIds([]);
        const summaryParts = [];
        if (d.recorded_count > 0) summaryParts.push(`ghi mới ${d.recorded_count} hóa đơn`);
        if (d.matched_count > 0) summaryParts.push(`tự khớp ${d.matched_count} giao dịch có sẵn`);
        if (d.failed_count > 0) summaryParts.push(`${d.failed_count} lỗi`);
        showToast(
          'Đã xử lý ghi sổ hàng loạt',
          summaryParts.length ? summaryParts.join(', ') + '.' : 'Các hóa đơn đã được xử lý trước đó.'
        );
      }
      await loadData(true);
    } catch (err) {
      setRecordBillError(err.message || 'Không thể ghi hóa đơn vào Sổ thu chi. Vui lòng thử lại.');
    } finally {
      setRecordingBill(false);
    }
  };

  const handleUpdateAutoRecordPolicy = async (conn, nextMode, nextWalletId) => {
    if (!conn || savingPolicy) return;
    setSavingPolicy(true);
    try {
      await api.put(`/api/integrations/connections/${conn.connection_id}`, {
        auto_record_mode: nextMode,
        default_expense_wallet_id: nextWalletId !== undefined ? nextWalletId : conn.default_expense_wallet_id || '',
      });
      showToast(
        nextMode === 'AUTO' ? 'Đã bật tự động ghi sổ hóa đơn' : 'Đã chuyển sang chế độ hỏi trước khi ghi',
        nextMode === 'AUTO'
          ? 'Hóa đơn mới thanh toán về sau sẽ tự động khớp hoặc ghi vào Sổ thu chi.'
          : 'Bạn có thể duyệt và ghi sổ hàng loạt theo ý muốn.'
      );
      await loadData(true);
    } catch (err) {
      showToast('Không thể lưu cấu hình ghi sổ', err.message || 'Vui lòng thử lại.', 'ERROR');
    } finally {
      setSavingPolicy(false);
    }
  };

  const handleSetItemResolution = async (conn, item, resolution) => {
    try {
      await api.patch(`/api/integrations/connections/${conn.connection_id}/items/${item.item_id}/resolution`, {
        resolution,
      });
      setSelectedItemIds((prev) => prev.filter((id) => id !== item.item_id));
      showToast(resolution === 'IGNORED' ? 'Đã bỏ qua hóa đơn này' : 'Đã khôi phục về danh sách chờ ghi sổ');
      await loadData(true);
    } catch (err) {
      showToast('Không thể cập nhật trạng thái', err.message || 'Vui lòng thử lại.', 'ERROR');
    }
  };

  const openEditConnModal = (conn) => {
    if (!conn) return;
    setEditError('');
    setEditLabel(conn.label || '');
    setEditAddressNote(conn.metadata?.address_note || conn.metadata?.student_note || '');
    setEditPersonalNote(conn.metadata?.personal_note || '');
    setEditTarget(conn);
  };

  const handleInspectLedgerTx = async (item) => {
    if (!item?.ledger_transaction_id) return;
    setInspectTxModal({ item, loading: true, tx: null, error: '' });
    try {
      const res = await api.get(`/api/finance/transactions/${item.ledger_transaction_id}`);
      setInspectTxModal({ item, loading: false, tx: res.data || null, error: '' });
    } catch (err) {
      setInspectTxModal({
        item,
        loading: false,
        tx: null,
        error:
          err.status === 404
            ? 'Giao dịch này đã bị xóa thủ công khỏi Sổ thu chi.'
            : err.message || 'Không thể tải chi tiết giao dịch.',
      });
    }
  };

  const handleSaveEditConn = async (e) => {
    e.preventDefault();
    if (!editTarget || savingEdit) return;
    setSavingEdit(true);
    setEditError('');
    try {
      const metaPatch = { personal_note: editPersonalNote.trim() };
      if (editTarget.app_id === 'tdtu_tuition') {
        metaPatch.student_note = editAddressNote.trim();
      } else if (editTarget.app_group === 'UTILITY_BILL') {
        metaPatch.address_note = editAddressNote.trim();
      }
      await api.put(`/api/integrations/connections/${editTarget.connection_id}`, {
        label: editLabel.trim(),
        metadata: metaPatch,
      });
      setEditTarget(null);
      showToast('Đã lưu thông tin gợi nhớ');
      await loadData(true);
    } catch (err) {
      setEditError(err.message || 'Không thể lưu thay đổi. Vui lòng thử lại.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleConfirmUnlink = async () => {
    if (!unlinkTarget || unlinking) return;
    const target = unlinkTarget;
    const label = describeConn(target);
    const linkedWallet = target.linked_wallet_id ? walletsById.get(target.linked_wallet_id) : null;

    setUnlinking(true);
    setUnlinkError('');
    try {
      const res = await api.delete(`/api/integrations/connections/${target.connection_id}`);
      const walletRemoved = Boolean(res?.data?.wallet_removed);
      setUnlinkTarget(null);

      if (target.linked_wallet_id && !walletRemoved) {
        showToast(
          `Đã ngắt kết nối ${label}`,
          `Chưa thể tự động lưu trữ ví “${linkedWallet?.name || 'liên kết'}”. Bạn có thể lưu trữ ví này thủ công ở trang Ví tiền.`,
          'INFO'
        );
      } else if (walletRemoved) {
        showToast(
          `Đã ngắt kết nối ${label}`,
          `Ví “${linkedWallet?.name || 'liên kết'}” đã được chuyển vào lưu trữ. Các giao dịch đã ghi trong Sổ thu chi vẫn được giữ nguyên.`
        );
      } else {
        showToast(
          `Đã ngắt kết nối ${label}`,
          'FINPULSE đã dừng theo dõi hóa đơn của mã này. Các khoản đã ghi trong Sổ thu chi vẫn được giữ nguyên.'
        );
      }

      navigate('/integrations', { replace: true });
    } catch (err) {
      setUnlinkError(err.message || 'Không thể ngắt kết nối lúc này. Vui lòng thử lại.');
    } finally {
      setUnlinking(false);
    }
  };

  if (loading) {
    return (
      <div className="py-16 text-center text-xs text-text-secondary bg-bg-surface border border-border-subtle rounded-lg">
        Đang tải thông tin ứng dụng...
      </div>
    );
  }

  const backButton = (
    <button
      type="button"
      onClick={() => navigate('/integrations')}
      className="inline-flex items-center gap-1.5 text-xs font-semibold text-text-secondary hover:text-accent-primary transition-colors cursor-pointer"
    >
      <ArrowLeft className="w-4 h-4" />
      Ứng dụng liên kết
    </button>
  );

  if (!activeConn) {
    const canReconnect = appDef && appDef.integration_status !== 'COMING_SOON';
    return (
      <div className="space-y-4">
        {backButton}
        <div className="bg-bg-surface border border-border-subtle rounded-xl p-12 text-center space-y-4">
          {appDef && (
            <div className="flex justify-center">
              <AppLogo
                appId={appDef.app_id}
                name={appDef.name}
                logoUrl={appDef.logo_url}
                brandColor={appDef.brand_color}
                size="lg"
              />
            </div>
          )}
          <div>
            <h1 className="text-sm font-bold text-text-primary">
              {appDef ? `Chưa có kết nối nào với ${appDef.name}` : 'Không tìm thấy kết nối này'}
            </h1>
            <p className="text-xs text-text-secondary mt-1 max-w-sm mx-auto">
              {canReconnect
                ? 'Kết nối để FINPULSE tự động cập nhật dữ liệu cho bạn.'
                : 'Kết nối có thể đã bị ngắt hoặc không tồn tại.'}
            </p>
          </div>
          <div className="flex items-center justify-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => navigate('/integrations')}>
              Về danh sách
            </Button>
            {canReconnect && (
              <Button variant="primary" size="sm" icon={Plus} onClick={() => setLinkModalOpen(true)}>
                Kết nối {appDef.name}
              </Button>
            )}
          </div>
        </div>

        <LinkAppModal
          isOpen={linkModalOpen}
          onClose={() => setLinkModalOpen(false)}
          apps={apps}
          wallets={wallets}
          initialApp={appDef}
          initialGroup={appDef?.app_group || 'ALL'}
          onLinkedSuccess={handleLinkedSuccess}
        />
      </div>
    );
  }

  const appName = appDef?.name || activeConn.app_name;
  const appLogoUrl = appDef?.logo_url || activeConn.app_logo_url;
  const appBrandColor = appDef?.brand_color || activeConn.app_brand_color;
  const isUtility = (appDef?.app_group || activeConn.app_group) === 'UTILITY_BILL';

  const activeProvider = activeConn.provider_code
    ? providersByCode.get(String(activeConn.provider_code).toUpperCase())
    : null;
  const activeWallet = activeConn.linked_wallet_id
    ? walletsById.get(activeConn.linked_wallet_id)
    : null;
  const activeHolder = getHolderName(activeConn);
  const activeItems = activeConn.synced_items || [];
  const pendingPaidBills = activeItems.filter(
    (it) =>
      it.item_kind === 'BILL' &&
      String(it.item_status || '').toUpperCase() === 'PAID' &&
      !it.ledger_transaction_id &&
      (it.sync_resolution || 'PENDING') === 'PENDING'
  );
  const selectedPendingBills = pendingPaidBills.filter((it) => selectedItemIds.includes(it.item_id));
  const activeStatus = activeConn.status || 'ACTIVE';
  const activeSyncError = activeConn.last_sync_error || '';
  const lastSyncedAt =
    activeConn.last_synced_at ||
    activeItems.reduce(
      (max, it) => (it.synced_at && (!max || it.synced_at > max) ? it.synced_at : max),
      ''
    );

  const connStatusBadge =
    activeStatus === 'NEEDS_RELINK'
      ? {
          bg: 'bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200',
          dot: 'bg-amber-600 dark:bg-amber-400',
          label: 'Cần kết nối lại',
        }
      : activeStatus === 'ERROR'
      ? {
          bg: 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-200',
          dot: 'bg-red-600 dark:bg-red-400',
          label: 'Mất kết nối',
        }
      : {
          bg: 'bg-status-positive/10 text-accent-hover dark:text-status-positive',
          dot: 'bg-status-positive',
          label: 'Đang kết nối',
        };

  const displayTitle =
    activeConn.label ||
    (activeProvider ? `${activeProvider.shortName}` : null) ||
    activeHolder ||
    appName;

  // Dữ liệu cho modal ngắt kết nối
  const unlinkWallet = unlinkTarget?.linked_wallet_id
    ? walletsById.get(unlinkTarget.linked_wallet_id)
    : null;
  const unlinkItemCount = unlinkTarget?.synced_items?.length || 0;
  const unlinkUnpaid = unlinkTarget?.unpaid_bill_count || 0;
  const unlinkIsUtility = unlinkTarget?.app_group === 'UTILITY_BILL';

  return (
    <div className="space-y-5">
      {backButton}

      {/* Unified Single Connection Header Card */}
      <div className="bg-bg-surface border border-border-subtle rounded-xl p-4 sm:p-5 space-y-3 shadow-xs">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3 sm:gap-3.5 min-w-0 flex-1">
            {activeProvider ? (
              <div className="w-11 h-11 rounded-xl bg-bg-elevated border border-border-subtle flex items-center justify-center shrink-0">
                <ProviderLogo provider={activeProvider} size="md" />
              </div>
            ) : (
              <AppLogo
                appId={resolvedAppId}
                name={appName}
                logoUrl={appLogoUrl}
                brandColor={appBrandColor}
                size="lg"
              />
            )}

            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-base sm:text-lg font-bold text-text-primary truncate">
                  {displayTitle}
                </h1>
                <span
                  className={`inline-flex items-center gap-1.5 text-xs font-semibold px-2 py-0.5 rounded-full shrink-0 ${connStatusBadge.bg}`}
                >
                  <span className={`w-1.5 h-1.5 rounded-full ${connStatusBadge.dot}`} />
                  {connStatusBadge.label}
                </span>
              </div>

              <div className="text-xs text-text-secondary mt-0.5 truncate">
                <span>{appName}</span>
                {activeConn.masked_identifier && (
                  <>
                    {' · '}
                    <span className="font-mono text-text-primary/80">{activeConn.masked_identifier}</span>
                  </>
                )}
              </div>

              {(activeHolder && activeHolder !== displayTitle) ||
              activeConn.metadata?.address_note ||
              activeConn.metadata?.personal_note ||
              activeConn.metadata?.isp_name ? (
                <div className="text-xs text-text-secondary mt-1.5 flex items-center gap-x-2 gap-y-0.5 flex-wrap">
                  {activeHolder && activeHolder !== displayTitle && <span>{activeHolder}</span>}
                  {activeConn.metadata?.address_note && (
                    <span>
                      {activeHolder && activeHolder !== displayTitle ? '· ' : ''}
                      {activeConn.metadata.address_note}
                    </span>
                  )}
                  {activeConn.metadata?.isp_name && (
                    <span>
                      · {activeConn.metadata.isp_name}
                      {activeConn.metadata?.plan_name ? ` (${activeConn.metadata.plan_name})` : ''}
                    </span>
                  )}
                  {activeConn.metadata?.personal_note && (
                    <span className="text-text-primary/85">· {activeConn.metadata.personal_note}</span>
                  )}
                </div>
              ) : null}
            </div>
          </div>

          {/* Overflow Menu (Edit / Unlink) */}
          <div className="relative shrink-0">
            <button
              type="button"
              onClick={() => setActionsMenuOpen((v) => !v)}
              aria-label="Tùy chọn kết nối"
              className="w-8 h-8 rounded-lg border border-border-subtle bg-bg-surface hover:bg-bg-elevated text-text-secondary hover:text-text-primary flex items-center justify-center transition-colors cursor-pointer"
            >
              <MoreVertical className="w-4 h-4" />
            </button>

            {actionsMenuOpen && (
              <>
                <div
                  className="fixed inset-0 z-20"
                  onClick={() => setActionsMenuOpen(false)}
                />
                <div className="absolute right-0 mt-1.5 w-48 bg-bg-surface border border-border-subtle rounded-lg shadow-lg py-1 z-30 text-xs">
                  <button
                    type="button"
                    onClick={() => {
                      setActionsMenuOpen(false);
                      openEditConnModal(activeConn);
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-text-primary hover:bg-bg-elevated transition-colors cursor-pointer text-left"
                  >
                    <Edit2 className="w-3.5 h-3.5 text-text-secondary" />
                    <span>Chỉnh sửa tên & ghi chú</span>
                  </button>
                  {isUtility && (
                    <button
                      type="button"
                      onClick={() => {
                        setActionsMenuOpen(false);
                        setPolicyModalOpen(true);
                      }}
                      className="w-full flex items-center gap-2 px-3 py-2 text-text-primary hover:bg-bg-elevated transition-colors cursor-pointer text-left"
                    >
                      <Settings className="w-3.5 h-3.5 text-text-secondary" />
                      <span>Cấu hình tự động</span>
                    </button>
                  )}
                  <div className="my-1 border-t border-border-subtle" />
                  <button
                    type="button"
                    onClick={() => {
                      setActionsMenuOpen(false);
                      setUnlinkError('');
                      setUnlinkTarget(activeConn);
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-[#B93833] dark:text-status-negative hover:bg-status-negative/10 transition-colors cursor-pointer text-left"
                  >
                    <Unlink className="w-3.5 h-3.5" />
                    <span>Ngắt kết nối</span>
                  </button>
                </div>
              </>
            )}
          </div>
        </div>

        {/* Clean Single-Row Footer Bar */}
        <div className="pt-3 border-t border-border-subtle/60 flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 min-w-0">
            {activeWallet ? (
              <Link
                to="/wallets"
                title="Mở trang Ví tiền"
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-accent-primary/10 text-accent-hover dark:text-accent-primary text-xs font-semibold hover:bg-accent-primary/15 transition-colors"
              >
                <Wallet className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">
                  {activeWallet.name}: {formatCurrency(activeWallet.balance, 'VND')}
                </span>
                <ExternalLink className="w-3 h-3 shrink-0" />
              </Link>
            ) : lastSyncedAt ? (
              <span className="text-xs text-text-secondary inline-flex items-center gap-1.5">
                <Clock3 className="w-3.5 h-3.5 shrink-0" />
                Cập nhật {formatDateTime(lastSyncedAt)}
              </span>
            ) : (
              <span className="text-xs text-text-secondary">
                Kết nối từ {formatDate(activeConn.created_at)}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {isUtility && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                icon={Settings}
                onClick={() => setPolicyModalOpen(true)}
                title="Cấu hình tự động ghi Sổ thu chi"
              >
                Cấu hình
              </Button>
            )}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              icon={RefreshCw}
              loading={syncingId === activeConn.connection_id}
              onClick={() => handleSyncConnection(activeConn)}
            >
              {syncingId === activeConn.connection_id ? 'Đang đồng bộ...' : 'Đồng bộ'}
            </Button>
          </div>
        </div>
      </div>

      <div className="space-y-4">

          {/* Trạng thái cần kết nối lại (lưu trên server, giữ nguyên khi tải lại trang) */}
          {activeStatus === 'NEEDS_RELINK' && (
            <div className="p-3.5 rounded-xl bg-status-warning/10 border border-status-warning/35 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 text-status-warning shrink-0 mt-0.5" />
                <div>
                  <div className="text-xs font-bold text-text-primary">
                    Cần kết nối lại với {appName}
                  </div>
                  <div className="text-xs text-text-secondary mt-0.5 leading-relaxed">
                    {activeSyncError || 'Phiên xác thực đã hết hạn hoặc cần xác minh lại thông tin.'} Kết nối lại sẽ
                    giữ nguyên ví và lịch sử giao dịch hiện có.
                  </div>
                </div>
              </div>
              <Button
                type="button"
                variant="primary"
                size="sm"
                icon={Link2}
                loading={relinkingId === activeConn.connection_id}
                onClick={() => handleRelinkConnection(activeConn)}
              >
                {relinkingId === activeConn.connection_id ? 'Đang kết nối lại...' : 'Kết nối lại'}
              </Button>
            </div>
          )}

          {/* Mất kết nối tới đối tác (lưu trên server, giữ nguyên khi tải lại trang) */}
          {activeStatus === 'ERROR' && (
            <div className="p-3.5 rounded-xl bg-status-negative/5 border border-status-negative/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <WifiOff className="w-4 h-4 text-status-negative shrink-0 mt-0.5" />
                <div>
                  <div className="text-xs font-bold text-text-primary">
                    Không kết nối được với {appName}
                  </div>
                  <div className="text-xs text-text-secondary mt-0.5 leading-relaxed">
                    {activeSyncError || `Dịch vụ của ${appName} đang tạm gián đoạn.`} Dữ liệu bên dưới là bản cập nhật
                    gần nhất{lastSyncedAt ? ` (${formatDateTime(lastSyncedAt)})` : ''}.
                  </div>
                </div>
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                icon={RefreshCw}
                loading={syncingId === activeConn.connection_id}
                onClick={() => handleSyncConnection(activeConn)}
              >
                Thử lại
              </Button>
            </div>
          )}

          {/* Danh sách hóa đơn / giao dịch */}
          <div className="bg-bg-surface border border-border-subtle rounded-xl overflow-hidden shadow-xs">
            <div className="px-5 py-3.5 border-b border-border-subtle flex items-center justify-between gap-2 flex-wrap">
              <h2 className="text-sm font-bold text-text-primary">
                {isUtility ? `Hóa đơn (${activeItems.length})` : `Giao dịch gần đây (${activeItems.length})`}
              </h2>

              {activeItems.some((i) => i.ledger_transaction_id) && (
                <Link
                  to={
                    activeConn.linked_wallet_id
                      ? `/transactions?wallet_id=${encodeURIComponent(activeConn.linked_wallet_id)}`
                      : `/transactions?keyword=${encodeURIComponent(activeConn.masked_identifier || appName)}`
                  }
                  className="text-xs font-semibold text-accent-primary hover:underline shrink-0"
                >
                  Lọc trong Sổ thu chi →
                </Link>
              )}
            </div>

            {/* Thanh thao tác hàng loạt khi có hóa đơn đã thanh toán chờ ghi sổ */}
            {isUtility && pendingPaidBills.length > 0 && (
              <div className="px-5 py-2.5 bg-bg-elevated/70 border-b border-border-subtle flex items-center justify-between gap-3 flex-wrap text-xs">
                <label className="inline-flex items-center gap-2 cursor-pointer select-none font-medium text-text-primary">
                  <input
                    type="checkbox"
                    checked={
                      pendingPaidBills.length > 0 &&
                      selectedPendingBills.length === pendingPaidBills.length
                    }
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSelectedItemIds(pendingPaidBills.map((it) => it.item_id));
                      } else {
                        setSelectedItemIds([]);
                      }
                    }}
                    className="rounded border-border-subtle text-accent-primary"
                  />
                  <span>
                    Chọn tất cả hóa đơn chờ ghi sổ ({selectedPendingBills.length}/{pendingPaidBills.length})
                  </span>
                </label>

                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="primary"
                    size="sm"
                    icon={Plus}
                    disabled={selectedPendingBills.length === 0}
                    onClick={() => openRecordPaidBillModal(activeConn, selectedPendingBills)}
                  >
                    Ghi {selectedPendingBills.length || pendingPaidBills.length} hóa đơn vào Sổ thu chi
                  </Button>
                </div>
              </div>
            )}

            {activeItems.length === 0 ? (
              <div className="py-12 text-center text-xs text-text-secondary">
                Chưa có dữ liệu. Bấm <strong>Đồng bộ ngay</strong> để tải {isUtility ? 'hóa đơn' : 'giao dịch'} mới
                nhất từ {appName}.
              </div>
            ) : (
              <div className="divide-y divide-border-subtle">
                {activeItems.map((it) => {
                  const stUpper = String(it.item_status || '').toUpperCase();
                  const isBill = it.item_kind === 'BILL';
                  const isPaid = stUpper === 'PAID';
                  const isIncome = stUpper === 'INCOME';
                  const hasLedgerTx = Boolean(it.ledger_transaction_id);
                  const resolution = String(it.sync_resolution || (hasLedgerTx ? 'RECORDED' : 'PENDING')).toUpperCase();
                  const isIgnored = resolution === 'IGNORED';
                  const isMatched = resolution === 'MATCHED_EXISTING';
                  const canSelectForBatch = isBill && isPaid && !hasLedgerTx && !isIgnored;
                  const dateText = formatShortDate(it.occurred_or_due_at);
                  const dateLabel = isBill ? (isPaid ? 'Đã thanh toán' : 'Hạn thanh toán') : '';

                  // Format clean contextual title (avoid repeating app name & holder already shown in header)
                  const billHeading = (() => {
                    if (!isBill) return it.title;
                    if (it.period_label) {
                      const periodStr = /^(kỳ|hk)/i.test(String(it.period_label).trim())
                        ? String(it.period_label).trim()
                        : `Kỳ ${it.period_label}`;
                      const parenMatch = String(it.title || '').match(/\(([^)]+)\)/);
                      return parenMatch ? `${periodStr} · ${parenMatch[1]}` : periodStr;
                    }
                    return String(it.title || '').replace(/\s*[—–-]\s*[^—–-]+$/, '').trim() || it.title;
                  })();

                  return (
                    <div
                      key={it.item_id || it.external_item_id}
                      className={`px-4 sm:px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-bg-elevated/35 transition-colors ${
                        isIgnored ? 'opacity-60' : ''
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        {canSelectForBatch && (
                          <input
                            type="checkbox"
                            checked={selectedItemIds.includes(it.item_id)}
                            onChange={(e) => {
                              setSelectedItemIds((prev) =>
                                e.target.checked
                                  ? [...prev, it.item_id]
                                  : prev.filter((id) => id !== it.item_id)
                              );
                            }}
                            className="rounded border-border-subtle text-accent-primary cursor-pointer shrink-0"
                          />
                        )}
                        {isBill ? (
                          <div
                            className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${
                              isPaid
                                ? 'bg-status-positive/10 text-accent-hover dark:text-status-positive'
                                : 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300'
                            }`}
                          >
                            {isPaid ? <CheckCircle2 className="w-4 h-4" /> : <Clock3 className="w-4 h-4" />}
                          </div>
                        ) : (
                          <div
                            className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 ${
                              isIncome ? 'bg-status-positive/15 text-status-positive' : 'bg-status-negative/15 text-status-negative'
                            }`}
                          >
                            {isIncome ? <ArrowDownLeft className="w-4 h-4" /> : <ArrowUpRight className="w-4 h-4" />}
                          </div>
                        )}

                        <div className="min-w-0">
                          <div className="text-sm font-semibold text-text-primary flex items-center gap-2 flex-wrap">
                            <span className="truncate">{billHeading}</span>
                            {isBill && it.is_historical && !hasLedgerTx && !isIgnored && (
                              <span className="text-[11px] font-medium px-1.5 py-0.2 rounded bg-bg-elevated border border-border-subtle text-text-secondary shrink-0">
                                Lịch sử cũ
                              </span>
                            )}
                          </div>
                          {dateText && (
                            <div className="text-xs text-text-secondary mt-0.5">
                              {dateLabel ? `${dateLabel} ` : ''}
                              {dateText}
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0 pt-2 sm:pt-0 border-t sm:border-t-0 border-border-subtle/50 flex-wrap">
                        <div className="flex items-center gap-1.5 flex-wrap sm:order-1 order-2 justify-end">
                          {isBill && !isPaid && (
                            <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200">
                              Chưa thanh toán
                            </span>
                          )}

                          {hasLedgerTx ? (
                            <button
                              type="button"
                              onClick={() => handleInspectLedgerTx(it)}
                              title="Bấm để xem nhanh giao dịch đã ghi trong Sổ thu chi"
                              className="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-0.5 rounded-full bg-accent-primary/10 text-accent-hover dark:text-accent-primary hover:bg-accent-primary/15 transition-colors cursor-pointer"
                            >
                              <BookOpenCheck className="w-3.5 h-3.5" />
                              {isMatched ? 'Đã khớp giao dịch' : 'Đã ghi Sổ thu chi'}
                            </button>
                          ) : isIgnored ? (
                            <div className="inline-flex items-center gap-2">
                              <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-bg-elevated text-text-secondary">
                                Đã bỏ qua
                              </span>
                              <button
                                type="button"
                                onClick={() => handleSetItemResolution(activeConn, it, 'PENDING')}
                                className="text-xs font-semibold text-accent-primary hover:underline cursor-pointer"
                              >
                                Khôi phục
                              </button>
                            </div>
                          ) : (
                            isBill &&
                            isPaid && (
                              <div className="inline-flex items-center gap-1.5">
                                <Button
                                  type="button"
                                  variant="primary"
                                  size="sm"
                                  icon={Plus}
                                  onClick={() => openRecordPaidBillModal(activeConn, it)}
                                >
                                  Ghi sổ
                                </Button>
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => handleSetItemResolution(activeConn, it, 'IGNORED')}
                                >
                                  Bỏ qua
                                </Button>
                              </div>
                            )
                          )}
                        </div>

                        <span
                          className={`text-sm font-bold tabular-nums sm:order-2 order-1 sm:min-w-[104px] sm:text-right ${
                            !isBill && isIncome ? 'text-status-positive' : 'text-text-primary'
                          }`}
                        >
                          {!isBill ? (isIncome ? '+' : '-') : ''}
                          {formatCurrency(it.amount, 'VND')}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

      <LinkAppModal
        isOpen={linkModalOpen}
        onClose={() => setLinkModalOpen(false)}
        apps={apps}
        wallets={wallets}
        initialApp={appDef}
        initialGroup={appDef?.app_group || 'ALL'}
        onLinkedSuccess={handleLinkedSuccess}
      />

      {/* Ghi hóa đơn đã thanh toán vào Sổ thu chi (đơn lẻ hoặc hàng loạt) */}
      <Modal
        isOpen={Boolean(billRecordModal)}
        onClose={() => !recordingBill && setBillRecordModal(null)}
        title={
          (billRecordModal?.items?.length || 0) > 1
            ? `Ghi ${billRecordModal.items.length} hóa đơn vào Sổ thu chi`
            : 'Ghi hóa đơn vào Sổ thu chi'
        }
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="p-3 rounded-lg bg-bg-elevated border border-border-subtle space-y-1 text-xs">
            {(billRecordModal?.items?.length || 0) === 1 ? (
              <div className="font-bold text-text-primary">{billRecordModal?.items?.[0]?.title}</div>
            ) : (
              <div className="font-bold text-text-primary">
                Đã chọn {billRecordModal?.items?.length || 0} hóa đơn đã thanh toán
              </div>
            )}
            <div className="text-text-secondary">
              Tổng số tiền:{' '}
              <strong className="text-status-negative">
                -{formatCurrency(
                  (billRecordModal?.items || []).reduce((sum, x) => sum + Number(x.amount || 0), 0),
                  'VND'
                )}
              </strong>
            </div>
          </div>

          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">Thanh toán từ ví</label>
            {activeWallets.length > 0 ? (
              <Select
                value={billWalletId}
                onChange={(e) => setBillWalletId(e.target.value)}
                options={activeWallets.map((w) => ({
                  value: w.wallet_id,
                  label: `${w.name} (${formatCurrency(w.balance, 'VND')})`,
                }))}
              />
            ) : (
              <p className="text-xs text-text-secondary">
                Bạn chưa có ví nào đang hoạt động. Khoản chi sẽ được ghi vào Ví tiền mặt mặc định.
              </p>
            )}
          </div>

          <label className="flex items-start gap-2.5 p-3 rounded-lg bg-bg-elevated/60 border border-border-subtle cursor-pointer">
            <input
              type="checkbox"
              checked={billDeductBalance}
              onChange={(e) => setBillDeductBalance(e.target.checked)}
              className="mt-0.5 rounded border-border-subtle text-accent-primary"
            />
            <div className="text-xs leading-relaxed">
              <div className="font-semibold text-text-primary">Trừ vào số dư ví hiện tại</div>
              <div className="text-text-secondary mt-0.5">
                Bỏ chọn nếu đây là hóa đơn cũ đã trả từ trước, hệ thống vẫn ghi nhận vào báo cáo chi tiêu nhưng không làm hụt tiền hiện có trong ví.
              </div>
            </div>
          </label>

          {recordBillError && (
            <div className="p-2.5 rounded-md bg-status-negative/10 border border-status-negative/30 text-[11px] text-status-negative flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" />
              <span>{recordBillError}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" size="sm" disabled={recordingBill} onClick={() => setBillRecordModal(null)}>
              Hủy
            </Button>
            <Button type="button" variant="primary" size="sm" loading={recordingBill} onClick={handleConfirmRecordBill}>
              {(billRecordModal?.items?.length || 0) > 1
                ? `Ghi ${billRecordModal.items.length} hóa đơn`
                : 'Ghi khoản chi'}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Xem nhanh chi tiết giao dịch trong Sổ thu chi */}
      <Modal
        isOpen={Boolean(inspectTxModal)}
        onClose={() => setInspectTxModal(null)}
        title="Giao dịch trong Sổ thu chi"
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          {inspectTxModal?.loading ? (
            <div className="py-8 text-center text-xs text-text-secondary">
              Đang tải thông tin giao dịch...
            </div>
          ) : inspectTxModal?.error ? (
            <div className="p-3 rounded-lg bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{inspectTxModal.error}</span>
            </div>
          ) : inspectTxModal?.tx ? (() => {
            const tx = inspectTxModal.tx;
            const isInc = tx.type === 'INCOME';
            const txWallet = tx.wallet_id ? walletsById.get(tx.wallet_id) : null;
            const txCat = tx.category_id ? categoriesById.get(tx.category_id) : null;
            const isMatchedItem = inspectTxModal.item?.sync_resolution === 'MATCHED_EXISTING';
            return (
              <>
                <div className="p-4 rounded-xl bg-bg-elevated border border-border-subtle flex items-center justify-between gap-3">
                  <div>
                    <div className="text-[11px] text-text-secondary font-medium">
                      {isInc ? 'Khoản thu' : 'Khoản chi'}
                      {isMatchedItem ? ' · Tự động khớp giao dịch có sẵn' : ' · Đã đồng bộ vào sổ'}
                    </div>
                    <div
                      className={`text-xl font-bold tabular-nums mt-0.5 ${
                        isInc ? 'text-status-positive' : 'text-status-negative'
                      }`}
                    >
                      {isInc ? '+' : '-'}
                      {formatCurrency(tx.amount, 'VND')}
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-1 rounded-full bg-status-positive/10 text-status-positive">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Đã ghi sổ
                  </span>
                </div>

                <div className="divide-y divide-border-subtle text-xs bg-bg-surface border border-border-subtle rounded-lg">
                  <div className="px-3.5 py-2.5 flex items-center justify-between gap-3">
                    <span className="text-text-secondary">Ví nguồn</span>
                    <span className="font-semibold text-text-primary text-right">
                      {txWallet ? txWallet.name : 'Ví mặc định'}
                    </span>
                  </div>
                  <div className="px-3.5 py-2.5 flex items-center justify-between gap-3">
                    <span className="text-text-secondary">Danh mục</span>
                    <span className="font-semibold text-text-primary text-right">
                      {txCat ? txCat.name : 'Chưa phân loại'}
                    </span>
                  </div>
                  <div className="px-3.5 py-2.5 flex items-center justify-between gap-3">
                    <span className="text-text-secondary">Thời gian</span>
                    <span className="font-semibold text-text-primary text-right">
                      {formatDateTime(tx.transaction_date) || formatDate(tx.transaction_date)}
                    </span>
                  </div>
                  <div className="px-3.5 py-2.5 space-y-1">
                    <span className="text-text-secondary block">Ghi chú trong Sổ thu chi</span>
                    <p className="font-medium text-text-primary leading-relaxed">
                      {tx.note || 'Không có ghi chú'}
                    </p>
                  </div>
                </div>
              </>
            );
          })() : null}

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" size="sm" onClick={() => setInspectTxModal(null)}>
              Đóng
            </Button>
            {inspectTxModal?.tx && (
              <Button
                type="button"
                variant="primary"
                size="sm"
                icon={MapPin}
                onClick={() => {
                  const tx = inspectTxModal.tx;
                  setInspectTxModal(null);
                  navigate(`/transactions?tx=${encodeURIComponent(tx.transaction_id)}`);
                }}
              >
                Xem vị trí trong Sổ thu chi
              </Button>
            )}
          </div>
        </div>
      </Modal>

      {/* Cấu hình tự động ghi sổ cho hóa đơn */}
      <Modal
        isOpen={policyModalOpen && Boolean(activeConn) && isUtility}
        onClose={() => !savingPolicy && setPolicyModalOpen(false)}
        title="Cấu hình tự động ghi sổ"
        maxWidth="max-w-md"
      >
        {activeConn && (
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0">
                <div className="text-sm font-semibold text-text-primary">
                  Tự động ghi Sổ thu chi
                </div>
                <p className="text-xs text-text-secondary mt-1">
                  Tự tạo khoản chi khi hóa đơn mới được thanh toán.
                </p>
              </div>
              <button
                type="button"
                role="switch"
                disabled={savingPolicy}
                aria-label="Bật tự động ghi Sổ thu chi"
                aria-checked={activeConn.auto_record_mode === 'AUTO'}
                onClick={() =>
                  handleUpdateAutoRecordPolicy(
                    activeConn,
                    activeConn.auto_record_mode === 'AUTO' ? 'MANUAL' : 'AUTO'
                  )
                }
                className={`relative inline-flex h-5 w-9 shrink-0 mt-0.5 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                  activeConn.auto_record_mode === 'AUTO' ? 'bg-accent-primary' : 'bg-border-subtle'
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${
                    activeConn.auto_record_mode === 'AUTO' ? 'translate-x-4' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            {activeConn.auto_record_mode === 'AUTO' && activeWallets.length > 0 && (
              <div className="pt-3 border-t border-border-subtle">
                <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                  Ví trừ tiền mặc định
                </label>
                <Select
                  value={activeConn.default_expense_wallet_id || ''}
                  onChange={(e) => handleUpdateAutoRecordPolicy(activeConn, 'AUTO', e.target.value)}
                  options={[
                    { value: '', label: 'Ví mặc định' },
                    ...activeWallets.map((w) => ({ value: w.wallet_id, label: w.name })),
                  ]}
                />
              </div>
            )}

            <div className="flex items-center justify-end pt-3 border-t border-border-subtle">
              <Button type="button" variant="primary" size="sm" onClick={() => setPolicyModalOpen(false)}>
                Xong
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Chỉnh sửa tên gợi nhớ & ghi chú riêng */}
      <Modal
        isOpen={Boolean(editTarget)}
        onClose={() => !savingEdit && setEditTarget(null)}
        title="Chỉnh sửa tên gợi nhớ & ghi chú"
        maxWidth="max-w-md"
      >
        <form onSubmit={handleSaveEditConn} className="space-y-4">
          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Tên gợi nhớ
            </label>
            <Input
              type="text"
              value={editLabel}
              onChange={(e) => setEditLabel(e.target.value)}
              placeholder={
                editTarget?.app_group === 'UTILITY_BILL'
                  ? 'VD: Nước nhà trọ Q.7, Điện nhà ba mẹ...'
                  : 'VD: MBBank Lương chính, Ví chi tiêu...'
              }
            />
            <p className="text-[11px] text-text-secondary mt-1">
              Để trống để dùng lại tên mặc định từ nhà cung cấp.
            </p>
          </div>

          {editTarget?.app_group === 'UTILITY_BILL' && (
            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                {editTarget?.app_id === 'tdtu_tuition' ? 'Thông tin sinh viên' : 'Địa điểm / Hộ tiêu thụ'}
              </label>
              <Input
                type="text"
                value={editAddressNote}
                onChange={(e) => setEditAddressNote(e.target.value)}
                placeholder={
                  editTarget?.app_id === 'tdtu_tuition'
                    ? 'VD: Nguyễn Văn An - Khoa CNTT'
                    : 'VD: 102 Nguyễn Thị Thập, Quận 7'
                }
              />
            </div>
          )}

          <div>
            <label className="text-xs font-medium text-text-secondary mb-1.5 block">
              Ghi chú riêng
            </label>
            <Input
              type="text"
              value={editPersonalNote}
              onChange={(e) => setEditPersonalNote(e.target.value)}
              placeholder="VD: Chia đôi tiền nước với bạn cùng phòng, đóng trước ngày 15..."
            />
          </div>

          {editError && (
            <div className="p-2.5 rounded-md bg-status-negative/10 border border-status-negative/30 text-[11px] text-status-negative flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" />
              <span>{editError}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" size="sm" disabled={savingEdit} onClick={() => setEditTarget(null)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" size="sm" loading={savingEdit}>
              Lưu thay đổi
            </Button>
          </div>
        </form>
      </Modal>

      {/* Xác nhận ngắt kết nối */}
      <Modal
        isOpen={Boolean(unlinkTarget)}
        onClose={() => !unlinking && setUnlinkTarget(null)}
        title={`Ngắt kết nối ${unlinkIsUtility ? 'mã' : 'tài khoản'} này?`}
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          {/* Đối tượng sẽ bị ngắt */}
          <div className="flex items-center gap-3 p-3 rounded-lg bg-bg-elevated border border-border-subtle">
            <AppLogo appId={resolvedAppId} name={appName} logoUrl={appLogoUrl} brandColor={appBrandColor} size="sm" />
            <div className="min-w-0">
              <div className="text-xs font-bold text-text-primary truncate">
                {unlinkTarget?.label || getHolderName(unlinkTarget) || appName}
              </div>
              <div className="text-[11px] text-text-secondary">
                {appName} · <span className="font-mono">{unlinkTarget?.masked_identifier}</span>
              </div>
            </div>
          </div>

          <div className="space-y-2">
            <div className="text-xs font-semibold text-text-primary">Sau khi ngắt kết nối:</div>
            <ul className="space-y-1.5 text-[11px] text-text-secondary leading-relaxed">
              <li className="flex gap-2">
                <span className="text-status-negative">•</span>
                <span>
                  FINPULSE sẽ dừng cập nhật {unlinkIsUtility ? 'hóa đơn' : 'số dư và giao dịch'} từ {appName}.
                </span>
              </li>
              {unlinkItemCount > 0 && (
                <li className="flex gap-2">
                  <span className="text-status-negative">•</span>
                  <span>
                    {unlinkItemCount} {unlinkIsUtility ? 'hóa đơn' : 'giao dịch'} đang hiển thị ở trang này sẽ bị xóa khỏi danh sách.
                  </span>
                </li>
              )}
              {unlinkIsUtility && unlinkUnpaid > 0 && (
                <li className="flex gap-2">
                  <span className="text-status-negative">•</span>
                  <span>
                    Bạn sẽ không còn được nhắc về <strong className="text-text-primary">{unlinkUnpaid} hóa đơn chưa thanh toán</strong>.
                  </span>
                </li>
              )}
              {unlinkTarget?.linked_wallet_id && (
                <li className="flex gap-2">
                  <span className="text-status-negative">•</span>
                  <span>
                    Ví <strong className="text-text-primary">“{unlinkWallet?.name || 'liên kết'}”</strong> sẽ được chuyển vào
                    lưu trữ và không còn hiển thị ở trang Ví tiền.
                  </span>
                </li>
              )}
              <li className="flex gap-2">
                <span className="text-status-positive">•</span>
                <span>Các giao dịch đã ghi vào Sổ thu chi vẫn được giữ nguyên.</span>
              </li>
            </ul>
          </div>

          <div className="flex items-start gap-2 text-[11px] text-text-secondary">
            <Info className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span>Bạn có thể kết nối lại bất cứ lúc nào.</span>
          </div>

          {unlinkError && (
            <div className="p-2.5 rounded-md bg-status-negative/10 border border-status-negative/30 text-[11px] text-status-negative flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" />
              <span>{unlinkError}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" size="sm" disabled={unlinking} onClick={() => setUnlinkTarget(null)}>
              Giữ kết nối
            </Button>
            <Button type="button" variant="destructive" size="sm" icon={Unlink} loading={unlinking} onClick={handleConfirmUnlink}>
              Ngắt kết nối
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default ConnectedAppDetail;
