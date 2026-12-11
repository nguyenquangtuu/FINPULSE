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
  Sparkles,
  ShieldCheck,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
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
  const { showToast } = useNotifications();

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
          `${initialApp.name} hiện chưa hỗ trợ kết nối. Tính năng này sẽ sớm ra mắt — bạn có thể chọn một ứng dụng khác bên dưới.`
        );
      }
      setSelectedApp(null);
      setSelectedProvider(null);
      setStep('PICK_APP');
    }
  }, [isOpen, initialApp, initialGroup, initialProviderCode]);

  const handleSelectApp = (app, preselectedProviderCode = '') => {
    if (app.integration_status === 'COMING_SOON') {
      const msg = `${app.name} hiện chưa hỗ trợ kết nối. Tính năng này sẽ sớm ra mắt.`;
      setComingSoonBanner(msg);
      showToast('Sắp ra mắt', msg, 'INFO');
      return;
    }

    setComingSoonBanner('');
    setSelectedApp(app);
    setError('');
    setFieldValues({});
    setCustomLabel('');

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

  const filteredApps = useMemo(() => {
    const q = normalizeText(appSearch);
    const list = apps.filter((app) => {
      if (groupFilter !== 'ALL' && app.app_group !== groupFilter) return false;
      if (initialProviderCode) {
        const codeUpper = initialProviderCode.toUpperCase();
        const supportsCode =
          app.supports_all_providers ||
          (app.provider_codes || []).some((c) => String(c).toUpperCase() === codeUpper);
        if (!supportsCode && app.app_group !== 'UTILITY_BILL') return false;
      }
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

    // Prioritize READY apps first so user finds working connectors immediately
    return [...list].sort((a, b) => {
      const aReady = a.integration_status === 'COMING_SOON' ? 1 : 0;
      const bReady = b.integration_status === 'COMING_SOON' ? 1 : 0;
      if (aReady !== bReady) return aReady - bReady;
      return (a.display_order || 100) - (b.display_order || 100);
    });
  }, [apps, groupFilter, appSearch, initialProviderCode, catalog]);

  const supportedProviders = useMemo(
    () => getSupportedProvidersForApp(selectedApp),
    [selectedApp, catalog]
  );

  // Providers that have instant sandbox sample data on selectedApp
  const sandboxHintProviderSet = useMemo(() => {
    const s = new Set();
    (selectedApp?.sample_hints || []).forEach((h) => {
      if (h.provider_code) s.add(String(h.provider_code).toUpperCase());
    });
    return s;
  }, [selectedApp]);

  const filteredProviders = useMemo(() => {
    const q = normalizeText(providerSearch);
    const base = !q
      ? supportedProviders
      : supportedProviders.filter(
          (p) =>
            normalizeText(p.shortName).includes(q) ||
            normalizeText(p.name).includes(q) ||
            normalizeText(p.code).includes(q)
        );
    return [...base].sort((a, b) => {
      const aHas = sandboxHintProviderSet.has(a.code.toUpperCase()) ? 0 : 1;
      const bHas = sandboxHintProviderSet.has(b.code.toUpperCase()) ? 0 : 1;
      return aHas - bHas;
    });
  }, [supportedProviders, providerSearch, sandboxHintProviderSet]);

  const activeSampleHints = useMemo(() => {
    const hints = selectedApp?.sample_hints || [];
    if (!hints.length) return [];
    if (selectedProvider?.code) {
      const pcode = selectedProvider.code.toUpperCase();
      return hints.filter((h) => !h.provider_code || String(h.provider_code).toUpperCase() === pcode);
    }
    return hints;
  }, [selectedApp, selectedProvider]);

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

  const handleApplySampleHint = (hint) => {
    setError('');
    setFieldValues((prev) => ({ ...prev, account_identifier: hint.code }));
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

  const modalTitle =
    step === 'PICK_APP'
      ? 'Kết nối ứng dụng'
      : step === 'PICK_PROVIDER'
      ? `Chọn ngân hàng — ${selectedApp?.name || ''}`
      : `Kết nối ${selectedApp?.name || ''}`;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={modalTitle} maxWidth="max-w-2xl">
      <div className="space-y-4">
        {error && (
          <div className="p-3 rounded-md bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {comingSoonBanner && step === 'PICK_APP' && (
          <div className="p-3 rounded-md bg-status-warning/10 border border-status-warning/30 text-xs text-text-primary flex items-center gap-2">
            <Clock3 className="w-4 h-4 text-status-warning shrink-0" />
            <span>{comingSoonBanner}</span>
          </div>
        )}

        {/* STEP 1: PICK INTEGRATION APP */}
        {step === 'PICK_APP' && (
          <div className="space-y-3.5">
            <div className="flex flex-wrap items-center gap-1.5">
              {GROUP_TABS.map((tab) => {
                const active = groupFilter === tab.key;
                return (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setGroupFilter(tab.key)}
                    className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors cursor-pointer ${
                      active
                        ? 'bg-accent-primary text-white shadow-xs'
                        : 'bg-bg-elevated text-text-secondary hover:text-text-primary border border-border-subtle'
                    }`}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>

            <div className="relative">
              <Search className="w-4 h-4 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={appSearch}
                onChange={(e) => setAppSearch(e.target.value)}
                placeholder="Tìm theo tên ứng dụng hoặc ngân hàng (VD: MoMo, EVN, Vietcombank...)"
                className="w-full pl-9 pr-3 py-2 text-xs rounded-md bg-bg-elevated border border-border-subtle text-text-primary placeholder:text-text-secondary/70 focus:outline-none focus:border-accent-primary"
              />
            </div>

            {filteredApps.length === 0 ? (
              <div className="py-10 text-center text-xs text-text-secondary border border-dashed border-border-subtle rounded-lg">
                Không tìm thấy ứng dụng phù hợp. Hãy thử từ khóa khác.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-[420px] overflow-y-auto pr-1">
                {filteredApps.map((app) => {
                  const isComingSoon = app.integration_status === 'COMING_SOON';
                  const supCount = app.supports_all_providers
                    ? 'Hỗ trợ 40+ ngân hàng'
                    : app.provider_codes?.length > 1
                    ? `Hỗ trợ ${app.provider_codes.length} ngân hàng`
                    : app.app_group === 'UTILITY_BILL'
                    ? 'Tra cứu hóa đơn'
                    : 'Kết nối trực tiếp';
                  return (
                    <button
                      key={app.app_id}
                      type="button"
                      onClick={() => handleSelectApp(app, initialProviderCode)}
                      className={`text-left p-3.5 rounded-lg border transition-all flex flex-col justify-between gap-2.5 cursor-pointer group ${
                        isComingSoon
                          ? 'border-border-subtle/70 bg-bg-surface/75 opacity-85 hover:border-status-warning/50'
                          : 'border-border-subtle bg-bg-surface hover:border-accent-primary hover:bg-bg-elevated/50'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <AppLogo
                          appId={app.app_id}
                          name={app.name}
                          logoUrl={app.logo_url}
                          brandColor={app.brand_color}
                          size="lg"
                        />
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-1.5">
                            <span
                              className={`text-xs font-bold truncate ${
                                isComingSoon
                                  ? 'text-text-primary'
                                  : 'text-text-primary group-hover:text-accent-primary'
                              }`}
                            >
                              {app.name}
                            </span>
                            {isComingSoon ? (
                              <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-status-warning/15 text-status-warning shrink-0">
                                <Clock3 className="w-2.5 h-2.5" />
                                Sắp ra mắt
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-status-positive/15 text-status-positive shrink-0">
                                Sẵn sàng
                              </span>
                            )}
                          </div>
                          <span className="text-[11px] text-text-secondary block mt-0.5 truncate">
                            {app.vendor}
                          </span>
                          <p className="text-[11px] text-text-secondary/90 mt-1.5 line-clamp-2 leading-relaxed">
                            {app.description}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center justify-between pt-2 border-t border-border-subtle/60 text-[10px]">
                        <span className="text-text-secondary font-medium truncate max-w-[55%]">{supCount}</span>
                        {isComingSoon ? (
                          <span className="text-text-secondary font-medium">Chưa hỗ trợ</span>
                        ) : app.user_connection_count > 0 ? (
                          <span className="text-status-positive font-semibold flex items-center gap-1">
                            <CheckCircle2 className="w-3 h-3" />
                            Đã kết nối {app.user_connection_count}
                          </span>
                        ) : (
                          <span className="text-accent-primary font-semibold">Kết nối →</span>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* STEP 2: PICK SUPPORTED BANK / PROVIDER FOR SELECTED APP */}
        {step === 'PICK_PROVIDER' && selectedApp && (
          <div className="space-y-3.5">
            <div className="flex items-center justify-between gap-2 bg-bg-elevated p-3 rounded-lg border border-border-subtle">
              <div className="flex items-center gap-2.5 min-w-0">
                <AppLogo
                  appId={selectedApp.app_id}
                  name={selectedApp.name}
                  logoUrl={selectedApp.logo_url}
                  brandColor={selectedApp.brand_color}
                  size="sm"
                />
                <div className="min-w-0">
                  <div className="text-xs font-bold text-text-primary truncate">{selectedApp.name}</div>
                  <div className="text-[11px] text-text-secondary">
                    Chọn ngân hàng bạn muốn kết nối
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
                placeholder="Tìm ngân hàng: MBBank, Vietcombank, ACB..."
                className="w-full pl-9 pr-3 py-2 text-xs rounded-md bg-bg-elevated border border-border-subtle text-text-primary placeholder:text-text-secondary/70 focus:outline-none focus:border-accent-primary"
              />
            </div>

            {filteredProviders.length === 0 ? (
              <div className="py-8 text-center text-xs text-text-secondary border border-dashed border-border-subtle rounded-lg">
                {selectedApp.name} chưa hỗ trợ ngân hàng bạn tìm.
              </div>
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 max-h-[360px] overflow-y-auto pr-1">
                {filteredProviders.map((prov) => {
                  const hasSample = sandboxHintProviderSet.has(prov.code.toUpperCase());
                  return (
                    <button
                      key={prov.code}
                      type="button"
                      onClick={() => handleSelectProvider(prov)}
                      className="p-2.5 rounded-lg border border-border-subtle bg-bg-surface hover:border-accent-primary hover:bg-bg-elevated/60 transition-all flex items-center gap-2.5 text-left cursor-pointer"
                    >
                      <div className="w-8 h-8 rounded-md bg-bg-elevated border border-border-subtle flex items-center justify-center shrink-0">
                        <ProviderLogo provider={prov} size="sm" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-1">
                          <span className="text-xs font-semibold text-text-primary truncate">{prov.shortName}</span>
                          {hasSample && (
                            <span
                              className="text-[9px] font-semibold px-1 rounded bg-accent-primary/15 text-accent-primary shrink-0"
                              title="Có tài khoản mẫu để dùng thử"
                            >
                              Dùng thử
                            </span>
                          )}
                        </div>
                        <div className="text-[10px] text-text-secondary truncate">{prov.code}</div>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* STEP 3: FILL CONNECTION IDENTIFIER & WALLET MAPPING */}
        {step === 'FILL_FORM' && selectedApp && (
          <form onSubmit={handleSubmitLink} className="space-y-4">
            <div className="flex items-center justify-between gap-2 bg-bg-elevated p-3 rounded-lg border border-border-subtle">
              <div className="flex items-center gap-2.5 min-w-0">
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
                    <div className="w-7 h-7 rounded-md bg-bg-surface border border-border-subtle flex items-center justify-center shrink-0">
                      <ProviderLogo provider={selectedProvider} size="xs" />
                    </div>
                  </>
                )}
                <div className="min-w-0">
                  <div className="text-xs font-bold text-text-primary truncate">
                    {selectedProvider
                      ? `${selectedProvider.shortName} qua ${selectedApp.name}`
                      : selectedApp.name}
                  </div>
                  <div className="text-[11px] text-text-secondary flex items-center gap-1.5 flex-wrap">
                    <ShieldCheck className="w-3 h-3 text-status-positive shrink-0" />
                    <span>
                      {selectedApp.app_group === 'UTILITY_BILL'
                        ? 'Chỉ đọc thông tin hóa đơn, không thực hiện thanh toán'
                        : 'Chỉ đọc số dư và giao dịch, không thể chuyển tiền'}
                    </span>
                  </div>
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

            {/* 1-Click Sandbox Sample Hints from Provider Adapter */}
            {activeSampleHints.length > 0 && (
              <div className="p-2.5 rounded-lg bg-accent-primary/5 border border-accent-primary/25 space-y-1.5">
                <div className="text-[11px] font-semibold text-accent-primary flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Tài khoản mẫu để dùng thử — chạm để điền nhanh:</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {activeSampleHints.map((hint) => (
                    <button
                      key={`${hint.provider_code || 'ALL'}-${hint.code}`}
                      type="button"
                      onClick={() => handleApplySampleHint(hint)}
                      className="text-[11px] px-2 py-1 rounded bg-bg-surface hover:bg-accent-primary/10 border border-border-subtle hover:border-accent-primary text-text-primary transition-colors cursor-pointer"
                    >
                      <strong className="font-mono text-accent-primary">{hint.code}</strong>
                      {hint.label ? ` — ${hint.label}` : ''}
                    </button>
                  ))}
                </div>
              </div>
            )}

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
                Tên gợi nhớ <span className="text-text-secondary/70 font-normal">(không bắt buộc — để trống sẽ dùng tên chủ tài khoản)</span>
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
              <div className="p-3.5 rounded-lg bg-bg-elevated/60 border border-border-subtle space-y-3">
                <div className="text-xs font-semibold text-text-primary">
                  Hiển thị ở trang Ví tiền
                </div>

                {eligibleManualWallets.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setWalletMode('NEW')}
                      className={`p-2.5 rounded-md border text-left text-xs cursor-pointer transition-colors ${
                        walletMode === 'NEW'
                          ? 'border-accent-primary bg-accent-primary/10 text-text-primary font-semibold'
                          : 'border-border-subtle bg-bg-surface text-text-secondary'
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
                      className={`p-2.5 rounded-md border text-left text-xs cursor-pointer transition-colors ${
                        walletMode === 'EXISTING'
                          ? 'border-accent-primary bg-accent-primary/10 text-text-primary font-semibold'
                          : 'border-border-subtle bg-bg-surface text-text-secondary'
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
                  <div className="text-[11px] text-text-secondary bg-bg-surface border border-border-subtle rounded-md px-3 py-2 leading-relaxed">
                    FINPULSE sẽ tạo một ví mới với <strong className="text-text-primary">số dư thực tế</strong> của tài khoản và tự động ghi các giao dịch mới vào Sổ thu chi.
                  </div>
                )}

                <p className="text-[11px] text-text-secondary leading-relaxed">
                  Nếu sau này bạn ngắt kết nối, ví này sẽ được chuyển vào lưu trữ (và ngược lại). Các giao dịch đã ghi vẫn được giữ nguyên.
                </p>
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
              <Button type="button" variant="secondary" onClick={onClose}>
                Hủy
              </Button>
              <Button type="submit" variant="primary" loading={submitting}>
                {submitting ? 'Đang xác thực...' : 'Kết nối'}
              </Button>
            </div>
          </form>
        )}
      </div>
    </Modal>
  );
};

export default LinkAppModal;
