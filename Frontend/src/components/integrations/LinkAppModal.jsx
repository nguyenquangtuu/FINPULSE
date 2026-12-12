import React, { useEffect, useMemo, useState } from 'react';
import {
  Search,
  ChevronLeft,
  CheckCircle2,
  Building2,
  Smartphone,
  Receipt,
  AlertCircle,
  Link2,
  Clock3,
  ArrowRight,
  X,
  Check,
} from 'lucide-react';
import api from '../../services/api';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Input } from '../common/Input';
import { Select } from '../common/Select';
import { ProviderLogo } from '../wallets/ProviderLogo';
import { AppLogo } from './AppLogo';
import { useAccountCatalog } from '../../hooks/useAccountCatalog';
import { normalizeText } from '../../services/accountCatalog';

const GROUP_TABS = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'BANKING', label: 'Ngân hàng', icon: Building2 },
  { key: 'E_WALLET', label: 'Ví điện tử', icon: Smartphone },
  { key: 'UTILITY_BILL', label: 'Hóa đơn & Tiện ích', icon: Receipt },
];

export const LinkAppModal = ({
  isOpen,
  onClose,
  apps = [],
  wallets = [],
  initialApp = null,
  initialGroup = 'ALL',
  initialProviderCode = '',
  onLinkedSuccess,
}) => {
  const catalog = useAccountCatalog();

  const [step, setStep] = useState('PICK_APP'); // PICK_APP -> PICK_PROVIDER -> FILL_FORM
  const [groupFilter, setGroupFilter] = useState('ALL');
  const [appSearch, setAppSearch] = useState('');
  const [providerSearch, setProviderSearch] = useState('');

  const [selectedApp, setSelectedApp] = useState(null);
  const [selectedProvider, setSelectedProvider] = useState(null);

  const [fieldValues, setFieldValues] = useState({});
  const [customLabel, setCustomLabel] = useState('');
  const [walletMode, setWalletMode] = useState('NEW'); // NEW | EXISTING
  const [targetWalletId, setTargetWalletId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [comingSoonBanner, setComingSoonBanner] = useState('');

  const allProvidersByCode = useMemo(() => {
    const map = new Map();
    (catalog.banks || []).forEach((b) => map.set(b.code.toUpperCase(), b));
    (catalog.eWallets || []).forEach((w) => map.set(w.code.toUpperCase(), w));
    return map;
  }, [catalog]);

  const getSupportedProvidersForApp = (app) => {
    if (!app) return [];
    const pool = app.app_group === 'E_WALLET' ? catalog.eWallets || [] : catalog.banks || [];
    if (app.supports_all_providers) {
      return pool;
    }
    const codes = (app.provider_codes || []).map((c) => String(c).toUpperCase());
    if (!codes.length) return [];
    const matched = [];
    codes.forEach((code) => {
      const found = allProvidersByCode.get(code);
      if (found) matched.push(found);
    });
    return matched;
  };

  useEffect(() => {
    if (!isOpen) return;
    setError('');
    setComingSoonBanner('');
    setAppSearch('');
    setProviderSearch('');
    setFieldValues({});
    setCustomLabel('');
    setWalletMode('NEW');
    setTargetWalletId('');
    setGroupFilter(initialGroup || 'ALL');

    if (initialApp && initialApp.integration_status !== 'COMING_SOON') {
      handleSelectApp(initialApp, initialProviderCode);
    } else {
      if (initialApp && initialApp.integration_status === 'COMING_SOON') {
        setComingSoonBanner(
          `${initialApp.name} hiện chưa hỗ trợ kết nối. Tính năng này sẽ sớm ra mắt, bạn có thể chọn một ứng dụng khác bên dưới.`
        );
      }
      setSelectedApp(null);
      setSelectedProvider(null);
      setStep('PICK_APP');
    }
  }, [isOpen, initialApp, initialGroup, initialProviderCode]);

  const handleSelectApp = (app, preselectedProviderCode = '') => {
    if (app.integration_status === 'COMING_SOON') {
      return;
    }

    setComingSoonBanner('');
    setSelectedApp(app);
    setError('');
    setFieldValues({});
    setCustomLabel('');
    setProviderSearch('');

    const supported = getSupportedProvidersForApp(app);
    if (preselectedProviderCode) {
      const pre = supported.find((p) => p.code.toUpperCase() === preselectedProviderCode.toUpperCase());
      if (pre) {
        setSelectedProvider(pre);
        setStep('FILL_FORM');
        return;
      }
    }

    if (app.app_group === 'BANKING' && supported.length > 0) {
      setSelectedProvider(null);
      setStep('PICK_PROVIDER');
    } else if (supported.length === 1) {
      setSelectedProvider(supported[0]);
      setStep('FILL_FORM');
    } else if (supported.length > 1) {
      setSelectedProvider(null);
      setStep('PICK_PROVIDER');
    } else {
      setSelectedProvider(null);
      setStep('FILL_FORM');
    }
  };

  const handleSelectProvider = (provider) => {
    setSelectedProvider(provider);
    setError('');
    setFieldValues({});
    setStep('FILL_FORM');
  };

  // Base apps filtered only by initialProviderCode (used for tab counts)
  const baseEligibleApps = useMemo(() => {
    if (!initialProviderCode) return apps;
    const codeUpper = initialProviderCode.toUpperCase();
    return apps.filter((app) => {
      const supportsCode =
        app.supports_all_providers ||
        (app.provider_codes || []).some((c) => String(c).toUpperCase() === codeUpper);
      return supportsCode || app.app_group === 'UTILITY_BILL';
    });
  }, [apps, initialProviderCode]);

  const groupCounts = useMemo(() => {
    const counts = { ALL: baseEligibleApps.length, BANKING: 0, E_WALLET: 0, UTILITY_BILL: 0 };
    baseEligibleApps.forEach((app) => {
      if (counts[app.app_group] !== undefined) {
        counts[app.app_group] += 1;
      }
    });
    return counts;
  }, [baseEligibleApps]);

  const filteredApps = useMemo(() => {
    const q = normalizeText(appSearch);
    const list = baseEligibleApps.filter((app) => {
      if (groupFilter !== 'ALL' && app.app_group !== groupFilter) return false;
      if (!q) return true;
      const inMeta =
        normalizeText(app.name).includes(q) ||
        normalizeText(app.vendor).includes(q) ||
        normalizeText(app.description).includes(q);
      if (inMeta) return true;
      const supported = getSupportedProvidersForApp(app);
      return supported.some(
        (p) =>
          normalizeText(p.shortName).includes(q) ||
          normalizeText(p.name).includes(q) ||
          normalizeText(p.code).includes(q)
      );
    });

    return [...list].sort((a, b) => (a.display_order || 100) - (b.display_order || 100));
  }, [baseEligibleApps, groupFilter, appSearch, catalog]);

  const readyApps = useMemo(
    () => filteredApps.filter((a) => a.integration_status !== 'COMING_SOON'),
    [filteredApps]
  );

  const comingSoonApps = useMemo(
    () => filteredApps.filter((a) => a.integration_status === 'COMING_SOON'),
    [filteredApps]
  );

  const supportedProviders = useMemo(
    () => getSupportedProvidersForApp(selectedApp),
    [selectedApp, catalog]
  );

  const filteredProviders = useMemo(() => {
    const q = normalizeText(providerSearch);
    if (!q) return supportedProviders;
    return supportedProviders.filter(
      (p) =>
        normalizeText(p.shortName).includes(q) ||
        normalizeText(p.name).includes(q) ||
        normalizeText(p.code).includes(q)
    );
  }, [supportedProviders, providerSearch]);

  const eligibleManualWallets = useMemo(() => {
    if (!selectedApp?.creates_wallet) return [];
    const expectedType = selectedApp.app_group === 'E_WALLET' ? 'E_WALLET' : 'BANK';
    return (wallets || []).filter(
      (w) => w.status === 'ACTIVE' && !w.linked_connection_id && w.wallet_type === expectedType
    );
  }, [wallets, selectedApp]);

  const handleFieldChange = (key, type, rawValue) => {
    const val = type === 'digits' ? String(rawValue || '').replace(/\D+/g, '').slice(0, 30) : rawValue;
    setFieldValues((prev) => ({ ...prev, [key]: val }));
  };

  const handleSubmitLink = async (e) => {
    e.preventDefault();
    if (!selectedApp) return;

    const linkFields = selectedApp.link_fields?.length
      ? selectedApp.link_fields
      : [{ key: 'account_identifier', label: 'Số tài khoản / Mã định danh', type: 'text', required: true }];

    for (const f of linkFields) {
      const val = String(fieldValues[f.key] || '').trim();
      if (f.required && !val) {
        setError(`Vui lòng nhập ${f.label}`);
        return;
      }
    }

    const accountIdentifier = String(
      fieldValues.account_identifier || Object.values(fieldValues)[0] || ''
    ).trim();

    if (walletMode === 'EXISTING' && !targetWalletId) {
      setError('Vui lòng chọn ví có sẵn muốn liên kết');
      return;
    }

    const extraMeta = {};
    Object.entries(fieldValues).forEach(([k, v]) => {
      if (k !== 'account_identifier' && String(v || '').trim()) {
        extraMeta[k] = String(v).trim();
      }
    });

    setSubmitting(true);
    setError('');
    try {
      const res = await api.post('/api/integrations/connections', {
        app_id: selectedApp.app_id,
        provider_code: selectedProvider?.code || null,
        account_identifier: accountIdentifier,
        label: customLabel.trim() || null,
        target_wallet_id: walletMode === 'EXISTING' ? targetWalletId : null,
        initial_balance: 0,
        metadata: extraMeta,
      });
      await onLinkedSuccess?.(res.data);
      onClose?.();
    } catch (err) {
      setError(err.message || 'Không thể kết nối lúc này. Vui lòng kiểm tra lại thông tin và thử lại.');
    } finally {
      setSubmitting(false);
    }
  };

  const needsProviderStep =
    selectedApp &&
    ((selectedApp.app_group === 'BANKING' && supportedProviders.length > 0) ||
      supportedProviders.length > 1);

  const hasLockedApp = Boolean(initialApp && initialApp.integration_status !== 'COMING_SOON');

  const stepperItems = useMemo(() => {
    const items = [];
    if (!hasLockedApp) {
      items.push({ key: 'PICK_APP', label: 'Chọn ứng dụng' });
    }
    if ((!hasLockedApp && step === 'PICK_APP') || needsProviderStep) {
      items.push({ key: 'PICK_PROVIDER', label: 'Chọn ngân hàng' });
    }
    items.push({ key: 'FILL_FORM', label: 'Nhập thông tin' });
    return items;
  }, [hasLockedApp, step, needsProviderStep]);

  const currentStepIdx = stepperItems.findIndex((s) => s.key === step);

  const modalTitle =
    step === 'PICK_APP'
      ? 'Kết nối ứng dụng'
      : step === 'PICK_PROVIDER'
      ? `Chọn ngân hàng (${selectedApp?.name || ''})`
      : `Kết nối ${selectedApp?.name || ''}`;

  const modalMaxWidth = step === 'FILL_FORM' ? 'max-w-xl' : 'max-w-4xl';
  const modalDialogClass = step === 'FILL_FORM' ? '' : 'sm:h-[82vh]';

  const getSupportSummary = (app) => {
    if (app.supports_all_providers) return 'Hỗ trợ 40+ ngân hàng';
    if (app.provider_codes?.length > 1) return `Hỗ trợ ${app.provider_codes.length} ngân hàng`;
    if (app.app_group === 'UTILITY_BILL') return 'Tra cứu hóa đơn định kỳ';
    return 'Kết nối trực tiếp';
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={modalTitle}
      maxWidth={modalMaxWidth}
      dialogClassName={modalDialogClass}
      scrollableBody={false}
    >
      {/* Stepper Bar (only shown for multi-step flows) */}
      {stepperItems.length > 1 && (
        <div className="px-4 sm:px-6 py-2.5 bg-bg-elevated/50 border-b border-border-subtle/60 shrink-0">
          <ol className="flex items-center gap-2 sm:gap-3 text-xs overflow-x-auto">
            {stepperItems.map((item, idx) => {
              const isCompleted = idx < currentStepIdx;
              const isActive = idx === currentStepIdx;
              const canClickBack =
                isCompleted && !(item.key === 'PICK_APP' && hasLockedApp);
              return (
                <React.Fragment key={item.key}>
                  <li className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      disabled={!canClickBack}
                      onClick={() => canClickBack && setStep(item.key)}
                      className={`inline-flex items-center gap-1.5 transition-colors ${
                        canClickBack ? 'cursor-pointer hover:text-accent-primary' : 'cursor-default'
                      }`}
                    >
                      <span
                        className={`w-5 h-5 rounded-full text-[11px] font-semibold flex items-center justify-center shrink-0 ${
                          isCompleted
                            ? 'bg-status-positive/15 text-status-positive'
                            : isActive
                            ? 'bg-accent-primary text-white'
                            : 'bg-bg-surface border border-border-subtle text-text-secondary'
                        }`}
                      >
                        {isCompleted ? <Check className="w-3 h-3" /> : idx + 1}
                      </span>
                      <span
                        className={
                          isActive
                            ? 'font-semibold text-text-primary'
                            : isCompleted
                            ? 'font-medium text-text-secondary'
                            : 'text-text-secondary'
                        }
                      >
                        {item.label}
                      </span>
                    </button>
                  </li>
                  {idx < stepperItems.length - 1 && (
                    <span className="w-6 sm:w-10 h-px bg-border-subtle shrink-0" />
                  )}
                </React.Fragment>
              );
            })}
          </ol>
        </div>
      )}

      {/* Global Alerts (pinned above scroll area) */}
      {(error || (comingSoonBanner && step === 'PICK_APP')) && (
        <div className="px-4 sm:px-6 pt-3 shrink-0 space-y-2">
          {error && (
            <div className="p-3 rounded-lg bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}
          {comingSoonBanner && step === 'PICK_APP' && (
            <div className="p-3 rounded-lg bg-status-warning/10 border border-status-warning/30 text-xs text-text-primary flex items-center gap-2">
              <Clock3 className="w-4 h-4 text-status-warning shrink-0" />
              <span>{comingSoonBanner}</span>
            </div>
          )}
        </div>
      )}

      {/* STEP 1: PICK INTEGRATION APP */}
      {step === 'PICK_APP' && (
        <div className="flex flex-col flex-1 min-h-0">
          {/* Pinned Filter & Search Toolbar */}
          <div className="px-4 sm:px-6 py-3.5 border-b border-border-subtle/60 shrink-0 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              {GROUP_TABS.map((tab) => {
                const active = groupFilter === tab.key;
                const count = groupCounts[tab.key] ?? 0;
                return (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setGroupFilter(tab.key)}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                      active
                        ? 'bg-accent-primary text-white shadow-xs'
                        : 'bg-bg-elevated text-text-secondary hover:text-text-primary border border-border-subtle'
                    }`}
                  >
                    <span>{tab.label}</span>
                    <span
                      className={`text-[11px] font-semibold px-1.5 py-0.2 rounded-full ${
                        active
                          ? 'bg-bg-surface text-accent-primary'
                          : 'bg-bg-surface text-text-secondary'
                      }`}
                    >
                      {count}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="relative w-full lg:w-80 shrink-0">
              <Search className="w-4 h-4 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={appSearch}
                onChange={(e) => setAppSearch(e.target.value)}
                placeholder="Tìm ứng dụng hoặc ngân hàng..."
                className="w-full pl-9 pr-8 py-2 text-xs rounded-lg bg-bg-elevated border border-border-subtle text-text-primary placeholder:text-text-secondary focus:outline-none focus:border-accent-primary"
              />
              {appSearch && (
                <button
                  type="button"
                  onClick={() => setAppSearch('')}
                  aria-label="Xóa tìm kiếm"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-text-secondary hover:text-text-primary p-0.5 cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Scrollable Catalog Area */}
          <div className="flex-1 overflow-y-auto overscroll-contain px-4 sm:px-6 py-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] sm:pb-6 space-y-6">
            {filteredApps.length === 0 ? (
              <div className="py-14 text-center space-y-2 border border-dashed border-border-subtle rounded-xl">
                <p className="text-sm font-medium text-text-primary">
                  Không tìm thấy ứng dụng phù hợp
                </p>
                <p className="text-xs text-text-secondary">
                  Hãy thử tìm bằng từ khóa khác như MoMo, EVN, Vietcombank hoặc chọn tab &ldquo;Tất cả&rdquo;.
                </p>
              </div>
            ) : (
              <>
                {/* Ready-to-connect Apps */}
                {readyApps.length > 0 && (
                  <section className="space-y-3">
                    <div className="flex items-center justify-between">
                      <h4 className="text-xs font-semibold uppercase tracking-wide text-text-secondary">
                        Sẵn sàng kết nối ({readyApps.length})
                      </h4>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      {readyApps.map((app) => {
                        const supCount = getSupportSummary(app);
                        const isConnected = app.user_connection_count > 0;
                        return (
                          <button
                            key={app.app_id}
                            type="button"
                            onClick={() => handleSelectApp(app, initialProviderCode)}
                            className="text-left p-4 rounded-xl border border-border-subtle bg-bg-surface hover:border-accent-primary hover:bg-bg-elevated/40 hover:shadow-sm transition-all flex flex-col justify-between gap-3 cursor-pointer group"
                          >
                            <div className="flex items-start gap-3.5">
                              <AppLogo
                                appId={app.app_id}
                                name={app.name}
                                logoUrl={app.logo_url}
                                brandColor={app.brand_color}
                                size="lg"
                              />
                              <div className="min-w-0 flex-1">
                                <div className="flex items-start justify-between gap-2">
                                  <h5 className="text-sm font-semibold text-text-primary group-hover:text-accent-primary transition-colors leading-snug">
                                    {app.name}
                                  </h5>
                                  {isConnected && (
                                    <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-status-positive/12 text-status-positive shrink-0">
                                      <CheckCircle2 className="w-3 h-3" />
                                      Đã kết nối {app.user_connection_count}
                                    </span>
                                  )}
                                </div>
                                <p className="text-xs text-text-secondary mt-0.5 truncate">
                                  {app.vendor}
                                </p>
                                <p className="text-xs text-text-secondary/90 mt-2 line-clamp-2 leading-relaxed">
                                  {app.description}
                                </p>
                              </div>
                            </div>

                            <div className="flex items-center justify-between pt-2.5 border-t border-border-subtle/60 text-xs">
                              <span className="text-text-secondary font-medium">
                                {supCount}
                              </span>
                              <span className="inline-flex items-center gap-1 text-accent-primary font-semibold group-hover:translate-x-0.5 transition-transform">
                                {isConnected ? 'Thêm kết nối' : 'Kết nối'}
                                <ArrowRight className="w-3.5 h-3.5" />
                              </span>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </section>
                )}

                {/* Coming Soon Apps (clearly separated & muted) */}
                {comingSoonApps.length > 0 && (
                  <section className="space-y-3 pt-2 border-t border-border-subtle/60">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-xs font-semibold uppercase tracking-wide text-text-secondary flex items-center gap-1.5">
                        <Clock3 className="w-3.5 h-3.5 text-amber-700 dark:text-amber-400" />
                        Sắp ra mắt ({comingSoonApps.length})
                      </h4>
                      <span className="text-xs text-text-secondary">
                        Đang hoàn thiện tích hợp
                      </span>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                      {comingSoonApps.map((app) => (
                        <div
                          key={app.app_id}
                          className="p-3 rounded-xl border border-border-subtle bg-bg-elevated/60 flex items-center gap-3 select-none"
                        >
                          <AppLogo
                            appId={app.app_id}
                            name={app.name}
                            logoUrl={app.logo_url}
                            brandColor={app.brand_color}
                            size="sm"
                          />
                          <div className="min-w-0 flex-1">
                            <div className="text-xs font-semibold text-text-primary truncate">
                              {app.name}
                            </div>
                            <div className="text-xs text-text-secondary truncate mt-0.5">
                              {app.vendor}
                            </div>
                          </div>
                          <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200 shrink-0">
                            Sắp ra mắt
                          </span>
                        </div>
                      ))}
                    </div>
                  </section>
                )}
              </>
            )}
          </div>
        </div>
      )}

      {/* STEP 2: PICK SUPPORTED BANK / PROVIDER FOR SELECTED APP */}
      {step === 'PICK_PROVIDER' && selectedApp && (
        <div className="flex flex-col flex-1 min-h-0">
          {/* Pinned Selected App + Search */}
          <div className="px-4 sm:px-6 py-3.5 border-b border-border-subtle/60 shrink-0 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <AppLogo
                  appId={selectedApp.app_id}
                  name={selectedApp.name}
                  logoUrl={selectedApp.logo_url}
                  brandColor={selectedApp.brand_color}
                  size="sm"
                />
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-text-primary truncate">
                    {selectedApp.name}
                  </div>
                  <div className="text-xs text-text-secondary">
                    Chọn ngân hàng bạn muốn liên kết ({supportedProviders.length} ngân hàng được hỗ trợ)
                  </div>
                </div>
              </div>
              {!initialApp && (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  icon={ChevronLeft}
                  onClick={() => setStep('PICK_APP')}
                >
                  Đổi ứng dụng
                </Button>
              )}
            </div>

            <div className="relative">
              <Search className="w-4 h-4 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={providerSearch}
                onChange={(e) => setProviderSearch(e.target.value)}
                placeholder="Tìm ngân hàng theo tên hoặc mã (VD: MBBank, Vietcombank, ACB, Techcombank...)"
                className="w-full pl-9 pr-8 py-2 text-xs rounded-lg bg-bg-elevated border border-border-subtle text-text-primary placeholder:text-text-secondary focus:outline-none focus:border-accent-primary"
              />
              {providerSearch && (
                <button
                  type="button"
                  onClick={() => setProviderSearch('')}
                  aria-label="Xóa tìm kiếm ngân hàng"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-text-secondary hover:text-text-primary p-0.5 cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Scrollable Providers Grid */}
          <div className="flex-1 overflow-y-auto overscroll-contain px-4 sm:px-6 py-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] sm:pb-6">
            {filteredProviders.length === 0 ? (
              <div className="py-12 text-center text-sm text-text-secondary border border-dashed border-border-subtle rounded-xl">
                {selectedApp.name} chưa hỗ trợ ngân hàng bạn tìm.
              </div>
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
                {filteredProviders.map((prov) => (
                  <button
                    key={prov.code}
                    type="button"
                    onClick={() => handleSelectProvider(prov)}
                    className="p-3 rounded-xl border border-border-subtle bg-bg-surface hover:border-accent-primary hover:bg-bg-elevated/50 hover:shadow-xs transition-all flex items-center gap-3 text-left cursor-pointer group"
                  >
                    <div className="w-10 h-10 rounded-lg bg-bg-elevated border border-border-subtle flex items-center justify-center shrink-0">
                      <ProviderLogo provider={prov} size="sm" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-semibold text-text-primary group-hover:text-accent-primary truncate transition-colors">
                        {prov.shortName}
                      </div>
                      <div className="text-xs text-text-secondary truncate mt-0.5">
                        {prov.code}
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* STEP 3: FILL CONNECTION IDENTIFIER & WALLET MAPPING */}
      {step === 'FILL_FORM' && selectedApp && (
        <form onSubmit={handleSubmitLink} className="flex flex-col flex-1 min-h-0">
          <div className="flex-1 overflow-y-auto overscroll-contain px-4 sm:px-6 py-4 space-y-4">
            <div className="flex items-center justify-between gap-3 pb-3.5 border-b border-border-subtle/70">
              <div className="flex items-center gap-3 min-w-0">
                <AppLogo
                  appId={selectedApp.app_id}
                  name={selectedApp.name}
                  logoUrl={selectedApp.logo_url}
                  brandColor={selectedApp.brand_color}
                  size="sm"
                />
                {selectedProvider && (
                  <>
                    <Link2 className="w-3.5 h-3.5 text-text-secondary shrink-0" />
                    <div className="w-8 h-8 rounded-lg bg-bg-surface border border-border-subtle flex items-center justify-center shrink-0">
                      <ProviderLogo provider={selectedProvider} size="xs" />
                    </div>
                  </>
                )}
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-text-primary truncate">
                    {selectedProvider
                      ? `${selectedProvider.shortName} qua ${selectedApp.name}`
                      : selectedApp.name}
                  </div>
                  {selectedApp.vendor && (
                    <div className="text-xs text-text-secondary truncate mt-0.5">
                      {selectedApp.vendor}
                    </div>
                  )}
                </div>
              </div>

              {(supportedProviders.length > 1 || !initialApp) && (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  icon={ChevronLeft}
                  onClick={() => {
                    if (supportedProviders.length > 1) {
                      setStep('PICK_PROVIDER');
                    } else {
                      setStep('PICK_APP');
                    }
                  }}
                >
                  Quay lại
                </Button>
              )}
            </div>

            {(selectedApp.link_fields?.length
              ? selectedApp.link_fields
              : [
                  {
                    key: 'account_identifier',
                    label: 'Số tài khoản / Mã định danh',
                    type: 'text',
                    placeholder: '',
                    required: true,
                  },
                ]
            ).map((field) => (
              <div key={field.key}>
                <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                  {field.label}{' '}
                  {field.required && <span className="text-status-negative">*</span>}
                </label>
                <Input
                  type={field.type === 'password' ? 'password' : 'text'}
                  inputMode={field.type === 'digits' ? 'numeric' : 'text'}
                  value={fieldValues[field.key] || ''}
                  onChange={(e) => handleFieldChange(field.key, field.type, e.target.value)}
                  placeholder={field.placeholder || ''}
                  required={Boolean(field.required)}
                />
              </div>
            ))}

            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                Tên gợi nhớ{' '}
                <span className="text-text-secondary font-normal">
                  (không bắt buộc, để trống sẽ dùng tên chủ tài khoản)
                </span>
              </label>
              <Input
                type="text"
                value={customLabel}
                onChange={(e) => setCustomLabel(e.target.value)}
                placeholder={
                  selectedApp.app_group === 'UTILITY_BILL'
                    ? 'VD: Điện Nhà Quận 7, Học phí HK1...'
                    : selectedProvider
                    ? `VD: ${selectedProvider.shortName} Lương chính`
                    : 'VD: Tài khoản chi tiêu hàng ngày'
                }
              />
            </div>

            {selectedApp.creates_wallet && (
              <div className="pt-4 border-t border-border-subtle/70 space-y-3">
                <div className="text-xs font-semibold text-text-primary">
                  Hiển thị ở trang Ví tiền
                </div>

                {eligibleManualWallets.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setWalletMode('NEW')}
                      className={`p-2.5 rounded-lg border text-left text-xs cursor-pointer transition-colors ${
                        walletMode === 'NEW'
                          ? 'border-accent-primary bg-accent-primary/10 text-text-primary font-semibold'
                          : 'border-border-subtle bg-bg-elevated/60 text-text-secondary hover:text-text-primary'
                      }`}
                    >
                      Tạo ví mới
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setWalletMode('EXISTING');
                        if (!targetWalletId && eligibleManualWallets[0]) {
                          setTargetWalletId(eligibleManualWallets[0].wallet_id);
                        }
                      }}
                      className={`p-2.5 rounded-lg border text-left text-xs cursor-pointer transition-colors ${
                        walletMode === 'EXISTING'
                          ? 'border-accent-primary bg-accent-primary/10 text-text-primary font-semibold'
                          : 'border-border-subtle bg-bg-elevated/60 text-text-secondary hover:text-text-primary'
                      }`}
                    >
                      Dùng ví có sẵn
                    </button>
                  </div>
                )}

                {walletMode === 'EXISTING' && eligibleManualWallets.length > 0 ? (
                  <div>
                    <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                      Chọn ví
                    </label>
                    <Select
                      value={targetWalletId}
                      onChange={(e) => setTargetWalletId(e.target.value)}
                      options={eligibleManualWallets.map((w) => ({
                        value: w.wallet_id,
                        label: w.name,
                      }))}
                    />
                  </div>
                ) : (
                  <p className="text-xs text-text-secondary leading-relaxed">
                    FINPULSE sẽ tạo một ví mới với{' '}
                    <strong className="text-text-primary">số dư thực tế</strong> của tài khoản và tự
                    động ghi các giao dịch mới vào Sổ thu chi.
                  </p>
                )}

                <p className="text-xs text-text-secondary leading-relaxed">
                  Nếu sau này bạn ngắt kết nối, ví này sẽ được chuyển vào lưu trữ (và ngược lại).
                  Các giao dịch đã ghi vẫn được giữ nguyên.
                </p>
              </div>
            )}
          </div>

          {/* Pinned Footer */}
          <div className="px-4 sm:px-6 py-3.5 pb-[calc(0.875rem+env(safe-area-inset-bottom))] sm:pb-3.5 border-t border-border-subtle bg-bg-surface flex items-center justify-end gap-2 shrink-0">
            <Button type="button" variant="secondary" onClick={onClose}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              {submitting ? 'Đang xác thực...' : 'Kết nối'}
            </Button>
          </div>
        </form>
      )}
    </Modal>
  );
};

export default LinkAppModal;
