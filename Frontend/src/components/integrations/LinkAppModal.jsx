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
} from 'lucide-react';
import api from '../../services/api';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Input } from '../common/Input';
import { CurrencyInput } from '../common/CurrencyInput';
import { Select } from '../common/Select';
import { ProviderLogo } from '../wallets/ProviderLogo';
import { AppLogo } from './AppLogo';
import { useAccountCatalog } from '../../hooks/useAccountCatalog';
import { normalizeText } from '../../services/accountCatalog';

const GROUP_TABS = [
  { key: 'ALL', label: 'Tất cả ứng dụng' },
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
  const [initialBalance, setInitialBalance] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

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
    setAppSearch('');
    setProviderSearch('');
    setFieldValues({});
    setCustomLabel('');
    setWalletMode('NEW');
    setTargetWalletId('');
    setInitialBalance('');
    setGroupFilter(initialGroup || 'ALL');

    if (initialApp) {
      handleSelectApp(initialApp, initialProviderCode);
    } else {
      setSelectedApp(null);
      setSelectedProvider(null);
      setStep('PICK_APP');
    }
  }, [isOpen, initialApp, initialGroup, initialProviderCode]);

  const handleSelectApp = (app, preselectedProviderCode = '') => {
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
    setStep('FILL_FORM');
  };

  const filteredApps = useMemo(() => {
    const q = normalizeText(appSearch);
    return apps.filter((app) => {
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
      // Also match if user types bank name like "MBBank" or "Vietcombank"!
      const supported = getSupportedProvidersForApp(app);
      return supported.some(
        (p) =>
          normalizeText(p.shortName).includes(q) ||
          normalizeText(p.name).includes(q) ||
          normalizeText(p.code).includes(q)
      );
    });
  }, [apps, groupFilter, appSearch, initialProviderCode, catalog]);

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
      setError('Vui lòng chọn ví thủ công cần gắn liên kết');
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
        initial_balance: walletMode === 'NEW' ? Number(initialBalance) || 0 : 0,
        metadata: extraMeta,
      });
      await onLinkedSuccess?.(res.data);
      onClose?.();
    } catch (err) {
      setError(err.message || 'Không thể thiết lập liên kết ứng dụng');
    } finally {
      setSubmitting(false);
    }
  };

  const modalTitle =
    step === 'PICK_APP'
      ? 'Chọn ứng dụng cần liên kết (+)'
      : step === 'PICK_PROVIDER'
      ? `Chọn ngân hàng hỗ trợ qua ${selectedApp?.name || ''}`
      : `Thiết lập liên kết — ${selectedApp?.name || ''}`;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={modalTitle} maxWidth="max-w-2xl">
      <div className="space-y-4">
        {error && (
          <div className="p-3 rounded-md bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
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
                placeholder="Tìm ứng dụng (SePay, MoMo, EVN...) hoặc gõ tên Ngân hàng (MBBank, Vietcombank...)"
                className="w-full pl-9 pr-3 py-2 text-xs rounded-md bg-bg-elevated border border-border-subtle text-text-primary placeholder:text-text-secondary/70 focus:outline-none focus:border-accent-primary"
              />
            </div>

            {filteredApps.length === 0 ? (
              <div className="py-10 text-center text-xs text-text-secondary border border-dashed border-border-subtle rounded-lg">
                Không tìm thấy ứng dụng phù hợp với từ khóa của bạn.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-[420px] overflow-y-auto pr-1">
                {filteredApps.map((app) => {
                  const supCount = app.supports_all_providers
                    ? '40+ ngân hàng'
                    : app.provider_codes?.length
                    ? `${app.provider_codes.length} thương hiệu hỗ trợ`
                    : 'Liên kết trực tiếp';
                  return (
                    <button
                      key={app.app_id}
                      type="button"
                      onClick={() => handleSelectApp(app, initialProviderCode)}
                      className="text-left p-3.5 rounded-lg border border-border-subtle bg-bg-surface hover:border-accent-primary hover:bg-bg-elevated/50 transition-all flex flex-col justify-between gap-2.5 cursor-pointer group"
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
                            <span className="text-xs font-bold text-text-primary group-hover:text-accent-primary truncate">
                              {app.name}
                            </span>
                            {app.badge_text && (
                              <span className="text-[10px] px-1.5 py-0.5 rounded bg-bg-elevated border border-border-subtle text-text-secondary shrink-0">
                                {app.badge_text}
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
                        <span className="text-text-secondary font-medium">{supCount}</span>
                        {app.user_connection_count > 0 ? (
                          <span className="text-status-positive font-semibold flex items-center gap-1">
                            <CheckCircle2 className="w-3 h-3" />
                            Đã liên kết {app.user_connection_count} TK
                          </span>
                        ) : (
                          <span className="text-accent-primary font-semibold">Chọn liên kết →</span>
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
                    Hỗ trợ {supportedProviders.length} ngân hàng — Chọn ngân hàng bạn muốn kết nối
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
                  Đổi App
                </Button>
              )}
            </div>

            <div className="relative">
              <Search className="w-4 h-4 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={providerSearch}
                onChange={(e) => setProviderSearch(e.target.value)}
                placeholder="Tìm ngân hàng hỗ trợ: MBBank, Vietcombank, ACB, BIDV..."
                className="w-full pl-9 pr-3 py-2 text-xs rounded-md bg-bg-elevated border border-border-subtle text-text-primary placeholder:text-text-secondary/70 focus:outline-none focus:border-accent-primary"
              />
            </div>

            {filteredProviders.length === 0 ? (
              <div className="py-8 text-center text-xs text-text-secondary border border-dashed border-border-subtle rounded-lg">
                Không tìm thấy ngân hàng khớp từ khóa trong danh sách hỗ trợ của {selectedApp.name}.
              </div>
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 max-h-[360px] overflow-y-auto pr-1">
                {filteredProviders.map((prov) => (
                  <button
                    key={prov.code}
                    type="button"
                    onClick={() => handleSelectProvider(prov)}
                    className="p-2.5 rounded-lg border border-border-subtle bg-bg-surface hover:border-accent-primary hover:bg-bg-elevated/60 transition-all flex items-center gap-2.5 text-left cursor-pointer"
                  >
                    <div className="w-8 h-8 rounded-md bg-bg-elevated border border-border-subtle flex items-center justify-center shrink-0">
                      <ProviderLogo provider={prov} size="sm" />
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-text-primary truncate">{prov.shortName}</div>
                      <div className="text-[10px] text-text-secondary truncate">{prov.code}</div>
                    </div>
                  </button>
                ))}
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
                  <div className="text-[11px] text-text-secondary">
                    Bạn có thể liên kết nhiều tài khoản / mã khách hàng khác nhau trên cùng ứng dụng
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
                Tên gợi nhớ <span className="text-text-secondary/70 font-normal">(tùy chọn)</span>
              </label>
              <Input
                type="text"
                value={customLabel}
                onChange={(e) => setCustomLabel(e.target.value)}
                placeholder={
                  selectedApp.app_group === 'UTILITY_BILL'
                    ? 'VD: Điện Nhà Quận 7, Điện Phòng trọ...'
                    : selectedProvider
                    ? `VD: ${selectedProvider.shortName} Lương chính`
                    : 'VD: Tài khoản chi tiêu gia đình'
                }
              />
            </div>

            {selectedApp.creates_wallet && (
              <div className="p-3.5 rounded-lg bg-bg-elevated/60 border border-border-subtle space-y-3">
                <div className="text-xs font-semibold text-text-primary">
                  Liên thông Ví tiền tại Trang Ví (/wallets)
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
                      + Tự động tạo Ví đồng bộ mới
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
                      Gắn vào Ví thủ công có sẵn
                    </button>
                  </div>
                )}

                {walletMode === 'EXISTING' && eligibleManualWallets.length > 0 ? (
                  <div>
                    <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                      Chọn ví cần gắn liên kết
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
                  <div>
                    <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                      Số dư khởi tạo trên Ví đồng bộ (VNĐ)
                    </label>
                    <CurrencyInput
                      placeholder="0"
                      value={initialBalance}
                      onChange={(e) => setInitialBalance(e.target.value)}
                    />
                  </div>
                )}

                <p className="text-[11px] text-text-secondary leading-relaxed">
                  * Ví và liên kết này được đồng bộ vòng đời 2 chiều: xóa ở trang nào thì bên kia cũng tự động được gỡ bỏ.
                </p>
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
              <Button type="button" variant="secondary" onClick={onClose}>
                Hủy
              </Button>
              <Button type="submit" variant="primary" loading={submitting}>
                Xác nhận liên kết
              </Button>
            </div>
          </form>
        )}
      </div>
    </Modal>
  );
};

export default LinkAppModal;
