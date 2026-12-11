import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Plus,
  Link2,
  Building2,
  Smartphone,
  Receipt,
  ChevronRight,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatCurrency } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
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
  const navigate = useNavigate();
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

  const providersByCode = useMemo(() => {
    const map = new Map();
    (catalog.banks || []).forEach((b) => map.set(b.code.toUpperCase(), b));
    (catalog.eWallets || []).forEach((w) => map.set(w.code.toUpperCase(), w));
    return map;
  }, [catalog]);

  const appsById = useMemo(() => {
    const map = new Map();
    apps.forEach((a) => map.set(a.app_id, a));
    return map;
  }, [apps]);

  const walletsById = useMemo(() => {
    const map = new Map();
    wallets.forEach((w) => map.set(w.wallet_id, w));
    return map;
  }, [wallets]);

  const connectedApps = useMemo(() => {
    const map = new Map();
    connections.forEach((conn) => {
      if (!map.has(conn.app_id)) {
        const appDef = appsById.get(conn.app_id);
        map.set(conn.app_id, {
          app_id: conn.app_id,
          name: appDef?.name || conn.app_name,
          vendor: appDef?.vendor || '',
          app_group: conn.app_group,
          brand_color: appDef?.brand_color || conn.app_brand_color || '#10B981',
          logo_url: appDef?.logo_url || conn.app_logo_url,
          connections: [],
          unpaidCount: 0,
          unpaidTotal: 0,
          totalWalletBalance: 0,
          hasLinkedWallets: false,
        });
      }
      const entry = map.get(conn.app_id);
      entry.connections.push(conn);
      entry.unpaidCount += Number(conn.unpaid_bill_count || 0);
      entry.unpaidTotal += Number(conn.unpaid_bill_total || 0);
      if (conn.linked_wallet_id && walletsById.has(conn.linked_wallet_id)) {
        entry.hasLinkedWallets = true;
        entry.totalWalletBalance += Number(walletsById.get(conn.linked_wallet_id).balance || 0);
      }
    });
    return Array.from(map.values());
  }, [connections, appsById, walletsById]);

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
      showToast(
        'Không thể tải danh sách ứng dụng',
        err.message || 'Vui lòng kiểm tra kết nối mạng và thử lại.',
        'ERROR'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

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

  const handleLinkedSuccess = async (createdConn) => {
    const appName = appsById.get(createdConn?.app_id)?.name;
    showToast(
      appName ? `Đã kết nối ${appName}` : 'Kết nối thành công',
      'Dữ liệu mới nhất đã được tải về. Bạn có thể xem chi tiết ngay bây giờ.'
    );
    if (createdConn?.app_id) {
      navigate(`/integrations/${createdConn.app_id}`);
    } else {
      await loadAll();
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Ứng dụng liên kết
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Kết nối ngân hàng, ví điện tử và hóa đơn để FINPULSE tự động cập nhật số dư, giao dịch và nhắc bạn khi đến hạn thanh toán.
          </p>
        </div>
        <Button
          variant="primary"
          size="sm"
          icon={Plus}
          onClick={() => openPickerModal('ALL', null)}
        >
          Kết nối ứng dụng
        </Button>
      </div>

      {/* Connected Apps Grid — Click any App Card to navigate to its dedicated page `/integrations/:appId` */}
      {loading ? (
        <div className="py-16 text-center text-xs text-text-secondary bg-bg-surface border border-border-subtle rounded-lg">
          Đang tải danh sách ứng dụng...
        </div>
      ) : connectedApps.length === 0 ? (
        <div className="bg-bg-surface border border-border-subtle rounded-xl p-12 text-center space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-accent-primary/10 text-accent-primary flex items-center justify-center mx-auto">
            <Link2 className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-text-primary">
              Bạn chưa kết nối ứng dụng nào
            </h3>
            <p className="text-xs text-text-secondary mt-1 max-w-md mx-auto leading-relaxed">
              Liên kết tài khoản ngân hàng, ví MoMo/ZaloPay hoặc mã hóa đơn điện, nước, internet, học phí — FINPULSE sẽ tự cập nhật số dư và nhắc bạn trước hạn đóng tiền.
            </p>
          </div>
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            onClick={() => openPickerModal('ALL', null)}
          >
            Kết nối ngay
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {connectedApps.map((appGrp) => {
            const groupMeta = GROUP_LABELS[appGrp.app_group] || GROUP_LABELS.BANKING;
            const isUtility = appGrp.app_group === 'UTILITY_BILL';
            const countLabel = isUtility
              ? `${appGrp.connections.length} mã khách hàng`
              : `${appGrp.connections.length} tài khoản`;

            const distinctProviders = [];
            appGrp.connections.forEach((c) => {
              if (c.provider_code) {
                const p = providersByCode.get(String(c.provider_code).toUpperCase());
                if (p && !distinctProviders.some((x) => x.code === p.code)) {
                  distinctProviders.push(p);
                }
              }
            });

            const hasNeedsRelink = appGrp.connections.some((c) => c.status === 'NEEDS_RELINK');
            const hasSyncError = appGrp.connections.some((c) => c.status === 'ERROR');
            const statusMeta = hasNeedsRelink
              ? {
                  textClass: 'text-status-warning',
                  dotClass: 'bg-status-warning',
                  label: `Cần kết nối lại · ${countLabel}`,
                  borderClass: 'border-status-warning/40',
                }
              : hasSyncError
              ? {
                  textClass: 'text-status-negative',
                  dotClass: 'bg-status-negative',
                  label: `Mất kết nối · ${countLabel}`,
                  borderClass: 'border-status-negative/40',
                }
              : {
                  textClass: 'text-status-positive',
                  dotClass: 'bg-status-positive',
                  label: `Đang kết nối · ${countLabel}`,
                  borderClass: 'border-border-subtle',
                };

            return (
              <div
                key={appGrp.app_id}
                onClick={() => navigate(`/integrations/${appGrp.app_id}`)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    navigate(`/integrations/${appGrp.app_id}`);
                  }
                }}
                className={`bg-bg-surface border ${statusMeta.borderClass} rounded-xl p-5 flex flex-col justify-between gap-4 hover:border-accent-primary hover:shadow-sm transition-all cursor-pointer group`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3.5 min-w-0">
                    <AppLogo
                      appId={appGrp.app_id}
                      name={appGrp.name}
                      logoUrl={appGrp.logo_url}
                      brandColor={appGrp.brand_color}
                      size="lg"
                    />
                    <div className="min-w-0">
                      <h3 className="text-sm font-bold text-text-primary truncate group-hover:text-accent-primary transition-colors">
                        {appGrp.name}
                      </h3>
                      {appGrp.vendor && (
                        <p className="text-[11px] text-text-secondary truncate mt-0.5">
                          {appGrp.vendor}
                        </p>
                      )}
                      <span className={`inline-flex items-center gap-1.5 text-[10px] font-semibold ${statusMeta.textClass} mt-1.5`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${statusMeta.dotClass}`} />
                        {statusMeta.label}
                      </span>
                    </div>
                  </div>

                  {distinctProviders.length > 0 && (
                    <div className="flex items-center -space-x-1.5 shrink-0">
                      {distinctProviders.slice(0, 3).map((p) => (
                        <div
                          key={p.code}
                          title={p.shortName}
                          className="w-6 h-6 rounded-full bg-bg-elevated border border-border-subtle flex items-center justify-center overflow-hidden"
                        >
                          <ProviderLogo provider={p} size="xs" />
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-3 border-t border-border-subtle/70 flex items-center justify-between gap-2 text-xs">
                  {isUtility ? (
                    appGrp.unpaidCount > 0 ? (
                      <span className="font-semibold text-status-warning">
                        {appGrp.unpaidCount} hóa đơn chưa thanh toán · {formatCurrency(appGrp.unpaidTotal, 'VND')}
                      </span>
                    ) : (
                      <span className="text-text-secondary font-medium">
                        Đã thanh toán hết
                      </span>
                    )
                  ) : appGrp.hasLinkedWallets ? (
                    <span className="text-text-secondary">
                      Tổng số dư:{' '}
                      <strong className="text-text-primary tabular-nums">
                        {formatCurrency(appGrp.totalWalletBalance, 'VND')}
                      </strong>
                    </span>
                  ) : (
                    <span className="text-text-secondary">{groupMeta.label}</span>
                  )}

                  <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-accent-primary shrink-0">
                    Xem chi tiết
                    <ChevronRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* "+" Connect New App Modal */}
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
    </div>
  );
};

export default Integrations;
