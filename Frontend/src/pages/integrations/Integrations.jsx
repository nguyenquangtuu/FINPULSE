import React, { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Plus,
  Link2,
  Building2,
  Smartphone,
  Receipt,
  Trash2,
  Wallet,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  RefreshCw,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
import { Modal } from '../../components/common/Modal';
import { AppLogo } from '../../components/integrations/AppLogo';
import { LinkAppModal } from '../../components/integrations/LinkAppModal';
import { ProviderLogo } from '../../components/wallets/ProviderLogo';
import { useAccountCatalog } from '../../hooks/useAccountCatalog';

const GROUP_LABELS = {
  BANKING: { label: 'Ngân hàng', icon: Building2 },
  E_WALLET: { label: 'Ví điện tử', icon: Smartphone },
  UTILITY_BILL: { label: 'Hóa đơn & Tiện ích', icon: Receipt },
};

export const Integrations = () => {
  const { showToast } = useNotifications();
  const catalog = useAccountCatalog();
  const [searchParams, setSearchParams] = useSearchParams();

  const [apps, setApps] = useState([]);
  const [connections, setConnections] = useState([]);
  const [wallets, setWallets] = useState([]);
  const [loading, setLoading] = useState(true);

  const [linkModalOpen, setLinkModalOpen] = useState(false);
  const [modalInitialApp, setModalInitialApp] = useState(null);
  const [modalInitialGroup, setModalInitialGroup] = useState('ALL');
  const [modalInitialProvider, setModalInitialProvider] = useState('');

  const [unlinkTarget, setUnlinkTarget] = useState(null);
  const [unlinking, setUnlinking] = useState(false);
  const [unlinkError, setUnlinkError] = useState('');
  const [syncingId, setSyncingId] = useState('');
  const [syncedItemsMap, setSyncedItemsMap] = useState({});

  const providersByCode = useMemo(() => {
    const map = new Map();
    (catalog.banks || []).forEach((b) => map.set(b.code.toUpperCase(), b));
    (catalog.eWallets || []).forEach((w) => map.set(w.code.toUpperCase(), w));
    return map;
  }, [catalog]);

  const walletsById = useMemo(() => {
    const map = new Map();
    wallets.forEach((w) => map.set(w.wallet_id, w));
    return map;
  }, [wallets]);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [appsRes, connsRes, walletsRes] = await Promise.all([
        api.get('/api/integrations/apps'),
        api.get('/api/integrations/connections'),
        api.get('/api/finance/wallets'),
      ]);
      setApps(appsRes.data || []);
      setConnections(connsRes.data || []);
      setWallets(walletsRes.data?.wallets || []);
    } catch (err) {
      showToast('Không thể tải dữ liệu ứng dụng liên kết', err.message || 'Lỗi kết nối', 'ERROR');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  // Auto-open "+" link modal when navigated from Wallets ("Đồng bộ số dư tự động")
  useEffect(() => {
    if (loading) return;
    if (searchParams.get('openLink') === '1') {
      const grp = searchParams.get('group') || 'ALL';
      const prov = searchParams.get('provider') || '';
      setModalInitialApp(null);
      setModalInitialGroup(grp);
      setModalInitialProvider(prov);
      setLinkModalOpen(true);

      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete('openLink');
      nextParams.delete('group');
      nextParams.delete('provider');
      setSearchParams(nextParams, { replace: true });
    }
  }, [loading, searchParams]);

  const openPickerModal = (group = 'ALL', app = null) => {
    setModalInitialApp(app);
    setModalInitialGroup(group);
    setModalInitialProvider('');
    setLinkModalOpen(true);
  };

  const handleLinkedSuccess = async () => {
    showToast('Đã liên kết ứng dụng thành công');
    await loadAll();
  };

  const handleSyncConnection = async (conn) => {
    setSyncingId(conn.connection_id);
    try {
      const res = await api.post(`/api/integrations/connections/${conn.connection_id}/sync`);
      const items = res.data?.items || [];
      setSyncedItemsMap((prev) => ({ ...prev, [conn.connection_id]: items }));
      showToast(`Đã nhận ${items.length} bản ghi dữ liệu qua API từ ${conn.app_name}`);
    } catch (err) {
      showToast('Chưa thể lấy dữ liệu từ API đối tác', err.message || 'Kiểm tra service đối tác', 'ERROR');
    } finally {
      setSyncingId('');
    }
  };

  const handleConfirmUnlink = async () => {
    if (!unlinkTarget || unlinking) return;
    setUnlinking(true);
    setUnlinkError('');
    try {
      await api.delete(`/api/integrations/connections/${unlinkTarget.connection_id}`);
      setUnlinkTarget(null);
      showToast('Đã gỡ liên kết ứng dụng');
      await loadAll();
    } catch (err) {
      setUnlinkError(err.message || 'Không thể gỡ liên kết');
    } finally {
      setUnlinking(false);
    }
  };

  // Group user's active connections by App so 1 App clearly displays its N linked accounts/bills
  const groupedConnections = useMemo(() => {
    const groups = new Map();
    connections.forEach((conn) => {
      if (!groups.has(conn.app_id)) {
        const appDef = apps.find((a) => a.app_id === conn.app_id);
        groups.set(conn.app_id, {
          app_id: conn.app_id,
          app_name: conn.app_name,
          app_group: conn.app_group,
          app_brand_color: conn.app_brand_color,
          app_logo_url: appDef?.logo_url || conn.app_logo_url,
          appDef: appDef || null,
          items: [],
        });
      }
      groups.get(conn.app_id).items.push(conn);
    });
    return Array.from(groups.values());
  }, [connections, apps]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Ứng dụng & Nguồn dữ liệu liên kết
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Kết nối Ngân hàng (SePay, OpenBanking...), Ví điện tử và các mã Hóa đơn Điện, Nước, Internet để quản lý tập trung.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            onClick={() => openPickerModal('ALL', null)}
          >
            Liên kết ứng dụng
          </Button>
        </div>
      </div>

      {/* Active Linked Apps & Their Multiple Accounts */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-text-primary">
            Danh sách liên kết của bạn ({connections.length})
          </h2>
        </div>

        {loading ? (
          <div className="py-16 text-center text-xs text-text-secondary bg-bg-surface border border-border-subtle rounded-lg">
            Đang tải danh sách ứng dụng liên kết...
          </div>
        ) : groupedConnections.length === 0 ? (
          <div className="bg-bg-surface border border-border-subtle rounded-lg p-10 text-center space-y-3">
            <div className="w-11 h-11 rounded-full bg-accent-primary/10 text-accent-primary flex items-center justify-center mx-auto">
              <Link2 className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-text-primary">
                Chưa có ứng dụng hoặc tài khoản nào được liên kết
              </h3>
              <p className="text-xs text-text-secondary mt-1 max-w-md mx-auto">
                Bấm nút <strong>+ Liên kết ứng dụng</strong> để chọn cổng kết nối Ngân hàng (SePay, OpenBanking...), Ví điện tử hoặc thêm mã Hóa đơn Điện, Nước.
              </p>
            </div>
            <Button
              variant="primary"
              size="sm"
              icon={Plus}
              onClick={() => openPickerModal('ALL', null)}
            >
              Liên kết ứng dụng đầu tiên
            </Button>
          </div>
        ) : (
          <div className="space-y-4">
            {groupedConnections.map((grp) => {
              const groupMeta = GROUP_LABELS[grp.app_group] || GROUP_LABELS.BANKING;
              return (
                <div
                  key={grp.app_id}
                  className="bg-bg-surface border border-border-subtle rounded-lg overflow-hidden shadow-xs"
                >
                  {/* App Group Header */}
                  <div className="px-4 py-3.5 bg-bg-elevated/50 border-b border-border-subtle flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <AppLogo
                        appId={grp.app_id}
                        name={grp.app_name}
                        logoUrl={grp.app_logo_url}
                        brandColor={grp.app_brand_color}
                        size="md"
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-bold text-text-primary truncate">
                            {grp.app_name}
                          </h3>
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-bg-surface border border-border-subtle text-text-secondary">
                            {groupMeta.label}
                          </span>
                        </div>
                        <p className="text-[11px] text-text-secondary">
                          Đang gắn {grp.items.length} {grp.app_group === 'UTILITY_BILL' ? 'mã hóa đơn' : 'tài khoản'}
                        </p>
                      </div>
                    </div>

                    {grp.appDef && (
                      <Button
                        variant="secondary"
                        size="sm"
                        icon={Plus}
                        onClick={() => openPickerModal(grp.app_group, grp.appDef)}
                      >
                        {grp.app_group === 'UTILITY_BILL' ? 'Thêm mã hóa đơn' : 'Thêm tài khoản'}
                      </Button>
                    )}
                  </div>

                  {/* Linked Accounts / Bills under this App */}
                  <div className="divide-y divide-border-subtle">
                    {grp.items.map((conn) => {
                      const provider = conn.provider_code
                        ? providersByCode.get(String(conn.provider_code).toUpperCase())
                        : null;
                      const linkedWallet = conn.linked_wallet_id
                        ? walletsById.get(conn.linked_wallet_id)
                        : null;

                      return (
                        <div key={conn.connection_id}>
                          <div className="px-4 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-bg-elevated/30 transition-colors">
                          <div className="flex items-center gap-3 min-w-0">
                            {provider ? (
                              <div className="w-9 h-9 rounded-md bg-bg-elevated border border-border-subtle flex items-center justify-center shrink-0">
                                <ProviderLogo provider={provider} size="sm" />
                              </div>
                            ) : (
                              <AppLogo
                                appId={conn.app_id}
                                name={conn.app_name}
                                logoUrl={grp.app_logo_url}
                                brandColor={conn.app_brand_color}
                                size="sm"
                              />
                            )}

                            <div className="min-w-0">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="text-xs font-bold text-text-primary">
                                  {conn.label ||
                                    (provider ? provider.shortName : conn.app_name)}
                                </span>
                                <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-bg-elevated border border-border-subtle text-text-primary">
                                  {conn.masked_identifier}
                                </span>
                                <span className="inline-flex items-center gap-1 text-[10px] font-medium px-1.5 py-0.5 rounded bg-status-positive/10 text-status-positive">
                                  <CheckCircle2 className="w-3 h-3" />
                                  Đã liên kết
                                </span>
                              </div>

                              <div className="flex items-center gap-3 mt-1 text-[11px] text-text-secondary flex-wrap">
                                {provider && (
                                  <span>Thương hiệu: {provider.shortName} ({provider.code})</span>
                                )}
                                {conn.metadata?.address_note && (
                                  <span>Địa điểm: {conn.metadata.address_note}</span>
                                )}
                                {conn.metadata?.isp_name && (
                                  <span>Nhà mạng: {conn.metadata.isp_name}</span>
                                )}
                                {linkedWallet && (
                                  <Link
                                    to="/wallets"
                                    className="inline-flex items-center gap-1 text-accent-primary hover:underline font-medium"
                                  >
                                    <Wallet className="w-3 h-3" />
                                    <span>Ví: {linkedWallet.name}</span>
                                    <ExternalLink className="w-2.5 h-2.5" />
                                  </Link>
                                )}
                                <span>Ngày gắn: {formatDate(conn.created_at)}</span>
                              </div>
                            </div>
                          </div>

                          <div className="flex items-center justify-end gap-2 shrink-0">
                            <Button
                              type="button"
                              variant="secondary"
                              size="sm"
                              icon={RefreshCw}
                              loading={syncingId === conn.connection_id}
                              onClick={() => handleSyncConnection(conn)}
                            >
                              Kiểm tra API
                            </Button>
                            <Button
                              type="button"
                              variant="secondary"
                              size="sm"
                              icon={Trash2}
                              onClick={() => {
                                setUnlinkError('');
                                setUnlinkTarget(conn);
                              }}
                            >
                              Gỡ liên kết
                            </Button>
                          </div>
                        </div>

                        {syncedItemsMap[conn.connection_id]?.length > 0 && (
                          <div className="px-4 pb-3.5 pt-1 bg-bg-elevated/40 border-t border-border-subtle/50 space-y-1.5">
                            <div className="text-[11px] font-semibold text-text-secondary">
                              Dữ liệu nhận qua API ({syncedItemsMap[conn.connection_id].length} bản ghi):
                            </div>
                            {syncedItemsMap[conn.connection_id].map((it) => {
                              const isPaid = ['PAID', 'INCOME', 'COMPLETED'].includes(String(it.item_status).toUpperCase());
                              return (
                                <div
                                  key={it.external_item_id}
                                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-2 rounded bg-bg-surface border border-border-subtle text-xs"
                                >
                                  <div className="min-w-0">
                                    <span className="font-medium text-text-primary block truncate">{it.title}</span>
                                    <span className="text-[10px] text-text-secondary">
                                      Mã tham chiếu: {it.external_item_id} {it.period_label ? `• Kỳ: ${it.period_label}` : ''}
                                    </span>
                                  </div>
                                  <div className="flex items-center gap-2 shrink-0">
                                    <span className="font-bold tabular-nums text-text-primary">
                                      {formatCurrency(it.amount, 'VND')}
                                    </span>
                                    <span
                                      className={`text-[10px] font-semibold px-1.5 py-0.5 rounded ${
                                        isPaid
                                          ? 'bg-status-positive/10 text-status-positive'
                                          : 'bg-status-warning/10 text-status-warning'
                                      }`}
                                    >
                                      {it.item_status === 'PAID'
                                        ? 'Đã thanh toán'
                                        : it.item_status === 'UNPAID'
                                        ? 'Chưa thanh toán'
                                        : it.item_status}
                                    </span>
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Quick Directory Preview of Available Apps */}
      {!loading && apps.length > 0 && (
        <div className="space-y-3 pt-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-text-primary">
              Kho ứng dụng hỗ trợ tích hợp ({apps.length})
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {apps.map((app) => (
              <div
                key={app.app_id}
                className="bg-bg-surface border border-border-subtle rounded-lg p-3.5 flex flex-col justify-between gap-3 hover:border-accent-primary/40 transition-colors"
              >
                <div className="flex items-start gap-2.5">
                  <AppLogo
                    appId={app.app_id}
                    name={app.name}
                    logoUrl={app.logo_url}
                    brandColor={app.brand_color}
                    size="md"
                  />
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-text-primary truncate">{app.name}</div>
                    <div className="text-[10px] text-text-secondary truncate">{app.vendor}</div>
                  </div>
                </div>

                <p className="text-[11px] text-text-secondary line-clamp-2 leading-relaxed">
                  {app.description}
                </p>

                <div className="flex items-center justify-between pt-2 border-t border-border-subtle/60">
                  <span className="text-[10px] text-text-secondary">
                    {app.supports_all_providers
                      ? '40+ ngân hàng'
                      : app.provider_codes?.length
                        ? `${app.provider_codes.length} thương hiệu`
                        : app.badge_text || 'Trực tiếp'}
                  </span>
                  <button
                    type="button"
                    onClick={() => openPickerModal(app.app_group, app)}
                    className="text-xs font-semibold text-accent-primary hover:underline cursor-pointer"
                  >
                    + Liên kết
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* "+" Multi-App Link Wizard Modal */}
      <LinkAppModal
        isOpen={linkModalOpen}
        onClose={() => setLinkModalOpen(false)}
        apps={apps}
        wallets={wallets}
        initialApp={modalInitialApp}
        initialGroup={modalInitialGroup}
        initialProviderCode={modalInitialProvider}
        onLinkedSuccess={handleLinkedSuccess}
      />

      {/* Two-way Cascade Unlink Confirmation Modal */}
      <Modal
        isOpen={Boolean(unlinkTarget)}
        onClose={() => !unlinking && setUnlinkTarget(null)}
        title="Gỡ liên kết ứng dụng"
        maxWidth="max-w-sm"
      >
        <div className="space-y-4">
          <p className="text-xs text-text-secondary leading-relaxed">
            Bạn có chắc chắn muốn gỡ liên kết{' '}
            <strong className="text-text-primary">
              {unlinkTarget?.label || unlinkTarget?.app_name} ({unlinkTarget?.masked_identifier})
            </strong>{' '}
            khỏi <strong>{unlinkTarget?.app_name}</strong>?
          </p>

          {unlinkTarget?.linked_wallet_id && (
            <div className="p-2.5 rounded-md bg-status-warning/10 border border-status-warning/30 text-[11px] text-text-primary flex items-start gap-2">
              <Wallet className="w-3.5 h-3.5 text-status-warning shrink-0 mt-0.5" />
              <span>
                Liên kết này đang đồng bộ với Ví tiền trên trang <strong>Ví tiền (/wallets)</strong>.
                Khi gỡ liên kết, <strong>Ví tương ứng cũng sẽ tự động bị xóa/lưu trữ theo</strong>.
              </span>
            </div>
          )}

          {unlinkError && (
            <div className="p-2.5 rounded-md bg-status-negative/10 border border-status-negative/30 text-[11px] text-status-negative flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" />
              <span>{unlinkError}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={unlinking}
              onClick={() => setUnlinkTarget(null)}
            >
              Hủy
            </Button>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              icon={Trash2}
              loading={unlinking}
              onClick={handleConfirmUnlink}
            >
              Gỡ liên kết
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default Integrations;
