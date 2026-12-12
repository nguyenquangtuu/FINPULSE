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

const GROUP_TABS = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'BANKING', label: 'Ngân hàng', icon: Building2 },
  { key: 'E_WALLET', label: 'Ví điện tử', icon: Smartphone },
  { key: 'UTILITY_BILL', label: 'Hóa đơn & Tiện ích', icon: Receipt },
];

const GROUP_LABELS = {
  BANKING: 'Ngân hàng',
  E_WALLET: 'Ví điện tử',
  UTILITY_BILL: 'Hóa đơn & Tiện ích',
};

const getHolderName = (conn) =>
  conn?.metadata?.account_holder ||
  conn?.metadata?.customer_name ||
  conn?.metadata?.student_name ||
  '';

export const Integrations = () => {
  const navigate = useNavigate();
  const { showToast } = useNotifications();
  const catalog = useAccountCatalog();
  const [searchParams, setSearchParams] = useSearchParams();

  const [apps, setApps] = useState([]);
  const [connections, setConnections] = useState([]);
  const [wallets, setWallets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [groupFilter, setGroupFilter] = useState('ALL');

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

  const groupCounts = useMemo(() => {
    const counts = { ALL: connections.length, BANKING: 0, E_WALLET: 0, UTILITY_BILL: 0 };
    connections.forEach((conn) => {
      if (counts[conn.app_group] !== undefined) {
        counts[conn.app_group] += 1;
      }
    });
    return counts;
  }, [connections]);

  const visibleConnections = useMemo(() => {
    if (groupFilter === 'ALL') return connections;
    return connections.filter((c) => c.app_group === groupFilter);
  }, [connections, groupFilter]);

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
    if (createdConn?.connection_id) {
      navigate(`/integrations/connections/${createdConn.connection_id}`);
    } else {
      await loadAll();
    }
  };

  const showGroupTabs = connections.length > 1;

  return (
    <div className="space-y-5">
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

      {/* Category Filter Tabs */}
      {!loading && showGroupTabs && (
        <div className="flex flex-wrap items-center gap-1.5">
          {GROUP_TABS.map((tab) => {
            const count = groupCounts[tab.key] ?? 0;
            if (tab.key !== 'ALL' && count === 0) return null;
            const active = groupFilter === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setGroupFilter(tab.key)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                  active
                    ? 'bg-accent-primary text-white shadow-xs'
                    : 'bg-bg-surface text-text-secondary hover:text-text-primary border border-border-subtle'
                }`}
              >
                <span>{tab.label}</span>
                <span
                  className={`text-[11px] font-semibold px-1.5 rounded-full ${
                    active
                      ? 'bg-bg-surface text-accent-primary'
                      : 'bg-bg-elevated text-text-secondary'
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {/* Individual Connections Grid — Each connection has its own dedicated URL `/integrations/connections/:connectionId` */}
      {loading ? (
        <div className="py-16 text-center text-xs text-text-secondary bg-bg-surface border border-border-subtle rounded-lg">
          Đang tải danh sách ứng dụng...
        </div>
      ) : connections.length === 0 ? (
        <div className="bg-bg-surface border border-border-subtle rounded-xl p-12 text-center space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-accent-primary/10 text-accent-primary flex items-center justify-center mx-auto">
            <Link2 className="w-6 h-6" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-text-primary">
              Bạn chưa kết nối ứng dụng nào
            </h2>
            <p className="text-xs text-text-secondary mt-1 max-w-md mx-auto leading-relaxed">
              Liên kết tài khoản ngân hàng, ví MoMo/ZaloPay hoặc mã hóa đơn điện, nước, internet, học phí để tự cập nhật số dư và nhắc bạn trước hạn đóng tiền.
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
          {visibleConnections.map((conn) => {
            const appDef = appsById.get(conn.app_id);
            const appName = appDef?.name || conn.app_name || conn.app_id;
            const appLogoUrl = appDef?.logo_url || conn.app_logo_url;
            const appBrandColor = appDef?.brand_color || conn.app_brand_color || '#10B981';
            const provider = conn.provider_code
              ? providersByCode.get(String(conn.provider_code).toUpperCase())
              : null;
            const wallet = conn.linked_wallet_id ? walletsById.get(conn.linked_wallet_id) : null;
            const isUtility = conn.app_group === 'UTILITY_BILL';
            const holder = getHolderName(conn);

            const displayTitle =
              conn.label ||
              (provider ? `${provider.shortName} ${conn.masked_identifier || ''}`.trim() : null) ||
              holder ||
              appName;

            const subtitleParts = [appName];
            if (conn.masked_identifier) subtitleParts.push(conn.masked_identifier);
            const subtitle = subtitleParts.join(' · ');

            const unpaidCount = Number(conn.unpaid_bill_count || 0);
            const unpaidTotal = Number(conn.unpaid_bill_total || 0);

            const statusMeta =
              conn.status === 'NEEDS_RELINK'
                ? {
                    textClass: 'text-amber-800 dark:text-amber-300',
                    dotClass: 'bg-amber-600 dark:bg-amber-400',
                    label: 'Cần kết nối lại',
                    borderClass: 'border-amber-400/60',
                  }
                : conn.status === 'ERROR'
                ? {
                    textClass: 'text-[#B93833] dark:text-status-negative',
                    dotClass: 'bg-[#B93833] dark:bg-status-negative',
                    label: 'Mất kết nối',
                    borderClass: 'border-status-negative/40',
                  }
                : {
                    textClass: 'text-accent-hover dark:text-status-positive',
                    dotClass: 'bg-status-positive',
                    label: 'Đang kết nối',
                    borderClass: 'border-border-subtle',
                  };

            const detailUrl = `/integrations/connections/${conn.connection_id}`;

            return (
              <div
                key={conn.connection_id}
                onClick={() => navigate(detailUrl)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    navigate(detailUrl);
                  }
                }}
                className={`bg-bg-surface border ${statusMeta.borderClass} rounded-xl p-5 flex flex-col justify-between gap-4 hover:border-accent-primary hover:shadow-sm transition-all cursor-pointer group`}
              >
                <div className="flex items-start gap-3.5 min-w-0">
                  {provider ? (
                    <div className="w-11 h-11 rounded-xl bg-bg-elevated border border-border-subtle flex items-center justify-center shrink-0">
                      <ProviderLogo provider={provider} size="md" />
                    </div>
                  ) : (
                    <AppLogo
                      appId={conn.app_id}
                      name={appName}
                      logoUrl={appLogoUrl}
                      brandColor={appBrandColor}
                      size="lg"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <h2 className="text-sm font-bold text-text-primary truncate group-hover:text-accent-primary transition-colors">
                      {displayTitle}
                    </h2>
                    <p className="text-xs text-text-secondary truncate mt-0.5">
                      {subtitle}
                    </p>
                    <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${statusMeta.textClass} mt-1.5`}>
                      <span className={`w-1.5 h-1.5 rounded-full ${statusMeta.dotClass}`} />
                      {statusMeta.label}
                    </span>
                  </div>
                </div>

                <div className="pt-3 border-t border-border-subtle/70 flex items-center justify-between gap-2 text-xs">
                  {isUtility ? (
                    unpaidCount > 0 ? (
                      <span className="font-semibold text-amber-800 dark:text-amber-300 truncate">
                        {unpaidCount} hóa đơn chưa thu · {formatCurrency(unpaidTotal, 'VND')}
                      </span>
                    ) : (
                      <span className="text-text-secondary font-medium">
                        Đã thanh toán hết
                      </span>
                    )
                  ) : wallet ? (
                    <span className="text-text-secondary truncate">
                      Số dư:{' '}
                      <strong className="text-text-primary tabular-nums">
                        {formatCurrency(wallet.balance, 'VND')}
                      </strong>
                    </span>
                  ) : (
                    <span className="text-text-secondary">
                      {GROUP_LABELS[conn.app_group] || 'Liên kết'}
                    </span>
                  )}

                  <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-accent-primary shrink-0">
                    Chi tiết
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
