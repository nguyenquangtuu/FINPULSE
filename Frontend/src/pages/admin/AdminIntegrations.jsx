import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Plus,
  Edit2,
  KeyRound,
  Upload,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Search,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { Modal } from '../../components/common/Modal';
import { AppLogo } from '../../components/integrations/AppLogo';
import { ProviderLogo } from '../../components/wallets/ProviderLogo';
import { useAccountCatalog } from '../../hooks/useAccountCatalog';
import { normalizeText } from '../../services/accountCatalog';

const APP_GROUP_OPTIONS = [
  { value: 'BANKING', label: 'Ngân hàng (Banking Hub)' },
  { value: 'E_WALLET', label: 'Ví điện tử (E-Wallet)' },
  { value: 'UTILITY_BILL', label: 'Hóa đơn & Tiện ích (Điện, Nước, Internet)' },
];

const MASK_MODE_OPTIONS = [
  { value: 'LAST4', label: 'Che giữ 4 số cuối (****6868 — chuẩn STK Ngân hàng)' },
  { value: 'MIDDLE', label: 'Che giữa SĐT (090***4567 — chuẩn Ví điện tử)' },
  { value: 'NONE', label: 'Hiển thị đầy đủ (PE01008888 — chuẩn Mã Hóa đơn)' },
];

export const AdminIntegrations = () => {
  const { showToast } = useNotifications();
  const catalog = useAccountCatalog();
  const fileInputRef = useRef(null);

  const [apps, setApps] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [logoVersion, setLogoVersion] = useState(1);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingApp, setEditingApp] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [uploadingLogoId, setUploadingLogoId] = useState('');
  const [error, setError] = useState('');

  // Form states
  const [appId, setAppId] = useState('');
  const [name, setName] = useState('');
  const [vendor, setVendor] = useState('FINPULSE Hub');
  const [appGroup, setAppGroup] = useState('BANKING');
  const [driverKey, setDriverKey] = useState('GENERIC_DRIVER');
  const [description, setDescription] = useState('');
  const [badgeText, setBadgeText] = useState('Tích hợp');
  const [brandColor, setBrandColor] = useState('#2563EB');
  const [maskMode, setMaskMode] = useState('LAST4');
  const [createsWallet, setCreatesWallet] = useState(true);
  const [supportsAllProviders, setSupportsAllProviders] = useState(false);
  const [selectedProviders, setSelectedProviders] = useState([]);
  const [providerFilter, setProviderFilter] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [envMode, setEnvMode] = useState('sandbox');
  const [secretInputs, setSecretInputs] = useState({});
  const [logoFile, setLogoFile] = useState(null);
  const [isEnabled, setIsEnabled] = useState(true);

  const loadAdminApps = async () => {
    setLoading(true);
    try {
      const res = await api.get('/api/integrations/admin/apps');
      setApps(res.data?.apps || []);
      setDrivers(res.data?.drivers || []);
    } catch (err) {
      showToast('Không thể tải danh sách ứng dụng tích hợp', err.message || 'Lỗi', 'ERROR');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAdminApps();
  }, []);

  const availableCatalogProviders = useMemo(() => {
    const pool =
      appGroup === 'E_WALLET'
        ? catalog.eWallets || []
        : appGroup === 'BANKING'
        ? catalog.banks || []
        : [];
    const q = normalizeText(providerFilter);
    if (!q) return pool;
    return pool.filter(
      (p) =>
        normalizeText(p.shortName).includes(q) ||
        normalizeText(p.name).includes(q) ||
        normalizeText(p.code).includes(q)
    );
  }, [appGroup, catalog, providerFilter]);

  const openCreateModal = () => {
    setEditingApp(null);
    setAppId('');
    setName('');
    setVendor('FINPULSE Hub');
    setAppGroup('BANKING');
    setDriverKey('COMING_SOON_ADAPTER');
    setDescription('');
    setBadgeText('OAuth / Webhook');
    setBrandColor('#2563EB');
    setMaskMode('LAST4');
    setCreatesWallet(true);
    setSupportsAllProviders(false);
    setSelectedProviders(['MB', 'VCB', 'ACB']);
    setProviderFilter('');
    setBaseUrl('');
    setEnvMode('sandbox');
    setSecretInputs({});
    setLogoFile(null);
    setIsEnabled(true);
    setError('');
    setModalOpen(true);
  };

  const openEditModal = (app) => {
    setEditingApp(app);
    setAppId(app.app_id);
    setName(app.name || '');
    setVendor(app.vendor || 'FINPULSE Hub');
    setAppGroup(app.app_group || 'BANKING');
    setDriverKey(app.driver_key || 'GENERIC_DRIVER');
    setDescription(app.description || '');
    setBadgeText(app.badge_text || '');
    setBrandColor(app.brand_color || '#2563EB');
    setMaskMode(app.identifier_mask_mode || 'LAST4');
    setCreatesWallet(Boolean(app.creates_wallet));
    setSupportsAllProviders(Boolean(app.supports_all_providers));
    setSelectedProviders(app.provider_codes || []);
    setProviderFilter('');
    setBaseUrl(app.public_config?.base_url || '');
    setEnvMode(app.public_config?.env || 'sandbox');
    setSecretInputs({});
    setLogoFile(null);
    setIsEnabled(Boolean(app.is_enabled));
    setError('');
    setModalOpen(true);
  };

  const toggleProviderCode = (code) => {
    setSelectedProviders((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]
    );
  };

  const handleGroupChange = (nextGrp) => {
    setAppGroup(nextGrp);
    setSelectedProviders([]);
    if (nextGrp === 'UTILITY_BILL') {
      setCreatesWallet(false);
      setMaskMode('NONE');
      setSupportsAllProviders(false);
      setDriverKey('EVN_HMAC_ADAPTER');
    } else if (nextGrp === 'E_WALLET') {
      setCreatesWallet(true);
      setMaskMode('MIDDLE');
      setDriverKey('EWALLET_TOKEN_ADAPTER');
    } else {
      setCreatesWallet(true);
      setMaskMode('LAST4');
      setDriverKey('OPENBANK_TOKEN_ADAPTER');
    }
  };

  const handleToggleEnabled = async (app) => {
    try {
      await api.put(`/api/integrations/admin/apps/${app.app_id}`, {
        is_enabled: !app.is_enabled,
      });
      showToast(
        app.is_enabled ? `Đã tạm ẩn ${app.name}` : `Đã kích hoạt ${app.name}`
      );
      await loadAdminApps();
    } catch (err) {
      showToast('Không thể đổi trạng thái ứng dụng', err.message || 'Lỗi', 'ERROR');
    }
  };

  const handleQuickLogoUpload = async (targetAppId, file) => {
    if (!file) return;
    setUploadingLogoId(targetAppId);
    try {
      const fd = new FormData();
      fd.append('file', file);
      await api.post(`/api/integrations/admin/apps/${targetAppId}/logo`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setLogoVersion((v) => v + 1);
      showToast('Đã lưu ảnh biểu tượng ứng dụng lên MinIO');
      await loadAdminApps();
    } catch (err) {
      showToast('Tải ảnh biểu tượng thất bại', err.message || 'Lỗi định dạng', 'ERROR');
    } finally {
      setUploadingLogoId('');
    }
  };

  const handleSaveApp = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Vui lòng nhập tên ứng dụng');
      return;
    }
    if (!editingApp && !/^[a-z0-9_-]{2,60}$/.test(appId.trim())) {
      setError('Mã ứng dụng (app_id) chỉ gồm chữ thường a-z, số 0-9, gạch dưới hoặc gạch ngang');
      return;
    }

    const nonEmptySecrets = {};
    Object.entries(secretInputs).forEach(([k, v]) => {
      if (v && String(v).trim()) {
        nonEmptySecrets[k] = String(v).trim();
      }
    });

    const publicConfig = {
      ...(editingApp?.public_config || {}),
      env: envMode,
    };
    if (baseUrl.trim()) {
      publicConfig.base_url = baseUrl.trim();
    }

    setSubmitting(true);
    setError('');
    try {
      let targetId = editingApp ? editingApp.app_id : appId.trim();
      if (editingApp) {
        await api.put(`/api/integrations/admin/apps/${targetId}`, {
          name: name.trim(),
          vendor: vendor.trim() || 'FINPULSE Hub',
          app_group: appGroup,
          driver_key: driverKey,
          description: description.trim(),
          badge_text: badgeText.trim(),
          brand_color: brandColor,
          identifier_mask_mode: maskMode,
          creates_wallet: createsWallet,
          supports_all_providers: supportsAllProviders,
          provider_codes: supportsAllProviders ? [] : selectedProviders,
          public_config: publicConfig,
          secrets: Object.keys(nonEmptySecrets).length > 0 ? nonEmptySecrets : undefined,
          is_enabled: isEnabled,
        });
      } else {
        const res = await api.post('/api/integrations/admin/apps', {
          app_id: targetId,
          name: name.trim(),
          vendor: vendor.trim() || 'FINPULSE Hub',
          app_group: appGroup,
          driver_key: driverKey,
          description: description.trim(),
          badge_text: badgeText.trim(),
          brand_color: brandColor,
          identifier_mask_mode: maskMode,
          creates_wallet: createsWallet,
          supports_all_providers: supportsAllProviders,
          provider_codes: supportsAllProviders ? [] : selectedProviders,
          public_config: publicConfig,
          secrets: nonEmptySecrets,
          is_enabled: isEnabled,
        });
        targetId = res.data.app_id;
      }

      if (logoFile) {
        const fd = new FormData();
        fd.append('file', logoFile);
        await api.post(`/api/integrations/admin/apps/${targetId}/logo`, fd, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
        setLogoVersion((v) => v + 1);
      }

      setModalOpen(false);
      showToast(
        editingApp ? 'Đã cập nhật cấu hình ứng dụng & khóa bí mật' : 'Đã tạo ứng dụng tích hợp mới'
      );
      await loadAdminApps();
    } catch (err) {
      setError(err.message || 'Không thể lưu cấu hình ứng dụng');
    } finally {
      setSubmitting(false);
    }
  };

  const activeSecretFields = editingApp?.secret_fields?.length
    ? editingApp.secret_fields
    : [
        { key: 'client_id', label: 'Client ID / Partner Code', is_secret: false, placeholder: 'VD: BH-SB-...' },
        { key: 'client_secret', label: 'Client Secret / API Key', is_secret: true, placeholder: 'Nhập khóa bí mật' },
        { key: 'webhook_secret', label: 'Webhook Secret', is_secret: true, placeholder: 'Khóa xác thực Webhook' },
      ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Quản trị Kho Ứng dụng Tích hợp & Secret Vault
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Quản lý danh mục App, lưu trữ ảnh biểu tượng trên MinIO S3, cấu hình ngân hàng hỗ trợ và mã hóa AES/Fernet các khóa bí mật trong CSDL.
          </p>
        </div>
        <Button variant="primary" size="sm" icon={Plus} onClick={openCreateModal}>
          Thêm ứng dụng mới
        </Button>
      </div>

      {/* Apps Table / Cards */}
      {loading ? (
        <div className="py-16 text-center text-xs text-text-secondary bg-bg-surface border border-border-subtle rounded-lg">
          Đang tải danh sách cấu hình ứng dụng...
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {apps.map((app) => {
            const secretCount = Object.values(app.secret_status || {}).filter((s) => s.configured).length;
            return (
              <div
                key={app.app_id}
                className={`bg-bg-surface border rounded-lg p-4 flex flex-col justify-between gap-4 shadow-xs transition-colors ${
                  app.is_enabled ? 'border-border-subtle' : 'border-border-subtle/50 opacity-70'
                }`}
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <AppLogo
                        appId={app.app_id}
                        name={app.name}
                        logoUrl={`${app.logo_url}${app.logo_url?.includes('?') ? '&' : '?'}r=${logoVersion}`}
                        brandColor={app.brand_color}
                        size="lg"
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <h3 className="text-sm font-bold text-text-primary truncate">{app.name}</h3>
                          <code className="text-[10px] px-1.5 py-0.5 rounded bg-bg-elevated border border-border-subtle text-text-secondary">
                            {app.app_id}
                          </code>
                          <span
                            className={`text-[10px] font-semibold px-1.5 py-0.5 rounded ${
                              app.integration_status === 'COMING_SOON'
                                ? 'bg-status-warning/15 text-status-warning'
                                : 'bg-status-positive/15 text-status-positive'
                            }`}
                          >
                            {app.integration_status === 'COMING_SOON' ? 'Đang cập nhật' : 'Sẵn sàng'}
                          </span>
                        </div>
                        <div className="text-[11px] text-text-secondary mt-0.5">
                          {app.vendor} • Adapter: <span className="font-mono">{app.driver_key}</span>
                        </div>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => handleToggleEnabled(app)}
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium cursor-pointer ${
                        app.is_enabled
                          ? 'bg-status-positive/10 text-status-positive'
                          : 'bg-bg-elevated text-text-secondary'
                      }`}
                    >
                      {app.is_enabled ? (
                        <>
                          <CheckCircle2 className="w-3 h-3" /> Đang bật
                        </>
                      ) : (
                        <>
                          <XCircle className="w-3 h-3" /> Đang ẩn
                        </>
                      )}
                    </button>
                  </div>

                  <p className="text-xs text-text-secondary leading-relaxed line-clamp-2">
                    {app.description}
                  </p>

                  {/* Metadata & Encrypted Secret Status */}
                  <div className="p-2.5 rounded-md bg-bg-elevated/70 border border-border-subtle space-y-1.5 text-[11px]">
                    <div className="flex items-center justify-between">
                      <span className="text-text-secondary">Phạm vi thương hiệu hỗ trợ:</span>
                      <span className="font-semibold text-text-primary">
                        {app.supports_all_providers
                          ? 'Tất cả 40+ ngân hàng (VietQR)'
                          : app.provider_codes?.length
                          ? `${app.provider_codes.slice(0, 6).join(', ')}${
                              app.provider_codes.length > 6 ? ` (+${app.provider_codes.length - 6})` : ''
                            }`
                          : 'Nhà cung cấp độc lập'}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-text-secondary flex items-center gap-1">
                        <ShieldCheck className="w-3.5 h-3.5 text-accent-primary" />
                        Secret Vault (AES/Fernet):
                      </span>
                      <span className={secretCount > 0 ? 'text-status-positive font-semibold' : 'text-text-secondary'}>
                        {secretCount > 0 ? `Đã mã hóa ${secretCount} khóa` : 'Chưa lưu khóa bí mật'}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-text-secondary">Số liên kết người dùng:</span>
                      <span className="font-semibold text-text-primary tabular-nums">
                        {app.total_connections} liên kết
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-2 border-t border-border-subtle">
                  <label className="inline-flex items-center gap-1.5 text-xs font-medium text-text-secondary hover:text-accent-primary cursor-pointer">
                    <Upload className="w-3.5 h-3.5" />
                    <span>{uploadingLogoId === app.app_id ? 'Đang tải lên...' : 'Đổi ảnh Logo (MinIO)'}</span>
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp,image/svg+xml"
                      className="hidden"
                      disabled={uploadingLogoId === app.app_id}
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleQuickLogoUpload(app.app_id, f);
                        e.target.value = '';
                      }}
                    />
                  </label>

                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    icon={Edit2}
                    onClick={() => openEditModal(app)}
                  >
                    Cấu hình & Secret
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create / Edit App & Encrypted Secrets Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => !submitting && setModalOpen(false)}
        title={editingApp ? `Cấu hình & Secret — ${editingApp.name}` : 'Thêm ứng dụng tích hợp mới'}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSaveApp} className="space-y-4 max-h-[75vh] overflow-y-auto pr-1">
          {error && (
            <div className="p-3 rounded-md bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-text-secondary mb-1 block">
                Mã định danh App (`app_id`) *
              </label>
              <Input
                type="text"
                value={appId}
                disabled={Boolean(editingApp)}
                onChange={(e) => setAppId(e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, ''))}
                placeholder="VD: vnpay_hub, tdtwater..."
                required
              />
            </div>

            <div>
              <label className="text-xs font-medium text-text-secondary mb-1 block">
                Tên ứng dụng hiển thị *
              </label>
              <Input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="VD: SePay Bank Hub, Điện lực EVN"
                required
              />
            </div>

            <div>
              <label className="text-xs font-medium text-text-secondary mb-1 block">
                Phân nhóm ứng dụng
              </label>
              <Select
                value={appGroup}
                onChange={(e) => handleGroupChange(e.target.value)}
                options={APP_GROUP_OPTIONS}
              />
            </div>

            <div>
              <label className="text-xs font-medium text-text-secondary mb-1 block">
                Connector Driver xử lý
              </label>
              <Select
                value={driverKey}
                onChange={(e) => setDriverKey(e.target.value)}
                options={
                  drivers.length
                    ? drivers.map((d) => ({ value: d.driver_key, label: `${d.driver_key} — ${d.display_name}` }))
                    : [{ value: 'GENERIC_DRIVER', label: 'GENERIC_DRIVER' }]
                }
              />
            </div>

            <div>
              <label className="text-xs font-medium text-text-secondary mb-1 block">
                Nhà phát hành / Đối tác
              </label>
              <Input
                type="text"
                value={vendor}
                onChange={(e) => setVendor(e.target.value)}
                placeholder="VD: SePay Vietnam"
              />
            </div>

            <div>
              <label className="text-xs font-medium text-text-secondary mb-1 block">
                Quy tắc tự động che định danh (3NF DTO)
              </label>
              <Select
                value={maskMode}
                onChange={(e) => setMaskMode(e.target.value)}
                options={MASK_MODE_OPTIONS}
              />
            </div>
          </div>

          <div>
            <label className="text-xs font-medium text-text-secondary mb-1 block">
              Mô tả ngắn hiển thị khi người dùng bấm dấu (+)
            </label>
            <Input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Mô tả chức năng kết nối của ứng dụng..."
            />
          </div>

          {/* Logo Upload to MinIO */}
          <div className="p-3 rounded-lg bg-bg-elevated/60 border border-border-subtle flex items-center justify-between gap-3">
            <div>
              <span className="text-xs font-semibold text-text-primary block">
                Ảnh biểu tượng ứng dụng (Lưu trên MinIO S3)
              </span>
              <span className="text-[11px] text-text-secondary">
                {logoFile ? `Đã chọn: ${logoFile.name}` : 'Chấp nhận PNG, JPG, WEBP hoặc SVG sạch (tối đa 5MB)'}
              </span>
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp,image/svg+xml"
              className="hidden"
              onChange={(e) => setLogoFile(e.target.files?.[0] || null)}
            />
            <Button
              type="button"
              variant="secondary"
              size="sm"
              icon={Upload}
              onClick={() => fileInputRef.current?.click()}
            >
              Chọn tệp ảnh
            </Button>
          </div>

          {/* Supported Banks / E-Wallets Picker (3NF integration_app_providers) */}
          {appGroup !== 'UTILITY_BILL' && (
            <div className="p-3.5 rounded-lg bg-bg-elevated/60 border border-border-subtle space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-text-primary">
                  Danh sách {appGroup === 'BANKING' ? 'Ngân hàng' : 'Ví điện tử'} được App hỗ trợ
                </span>
                <label className="inline-flex items-center gap-1.5 text-xs text-text-primary cursor-pointer">
                  <input
                    type="checkbox"
                    checked={supportsAllProviders}
                    onChange={(e) => setSupportsAllProviders(e.target.checked)}
                    className="rounded border-border-subtle text-accent-primary"
                  />
                  <span>Hỗ trợ tất cả trong danh mục</span>
                </label>
              </div>

              {!supportsAllProviders && (
                <>
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 text-text-secondary absolute left-2.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={providerFilter}
                      onChange={(e) => setProviderFilter(e.target.value)}
                      placeholder="Lọc nhanh mã ngân hàng: MB, VCB, ACB..."
                      className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded bg-bg-surface border border-border-subtle text-text-primary"
                    />
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5 max-h-40 overflow-y-auto pr-1">
                    {availableCatalogProviders.map((p) => {
                      const checked = selectedProviders.includes(p.code);
                      return (
                        <button
                          key={p.code}
                          type="button"
                          onClick={() => toggleProviderCode(p.code)}
                          className={`p-1.5 rounded border text-left flex items-center gap-1.5 text-[11px] cursor-pointer ${
                            checked
                              ? 'border-accent-primary bg-accent-primary/10 text-text-primary font-semibold'
                              : 'border-border-subtle bg-bg-surface text-text-secondary'
                          }`}
                        >
                          <ProviderLogo provider={p} size="xs" />
                          <span className="truncate">{p.shortName}</span>
                        </button>
                      );
                    })}
                  </div>
                </>
              )}
            </div>
          )}

          {/* Endpoint & Encrypted Secret Vault Section */}
          <div className="p-3.5 rounded-lg bg-bg-elevated/60 border border-border-subtle space-y-3">
            <div className="flex items-center gap-2">
              <KeyRound className="w-4 h-4 text-accent-primary" />
              <span className="text-xs font-bold text-text-primary">
                Cấu hình Endpoint & Khóa bí mật (Mã hóa AES/Fernet trong Database)
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <div>
                <label className="text-[11px] font-medium text-text-secondary mb-1 block">
                  Môi trường
                </label>
                <Select
                  value={envMode}
                  onChange={(e) => setEnvMode(e.target.value)}
                  options={[
                    { value: 'sandbox', label: 'Sandbox / Test' },
                    { value: 'production', label: 'Production / Live' },
                  ]}
                />
              </div>
              <div className="sm:col-span-2">
                <label className="text-[11px] font-medium text-text-secondary mb-1 block">
                  API Base URL
                </label>
                <Input
                  type="text"
                  value={baseUrl}
                  onChange={(e) => setBaseUrl(e.target.value)}
                  placeholder="https://bankhub-api-sandbox.sepay.vn/v1"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {activeSecretFields.map((sf) => {
                const statusInfo = editingApp?.secret_status?.[sf.key];
                return (
                  <div key={sf.key}>
                    <label className="text-[11px] font-medium text-text-secondary mb-1 flex items-center justify-between">
                      <span>{sf.label}</span>
                      {statusInfo?.configured && (
                        <span className="text-[10px] text-status-positive font-mono">
                          Đã lưu: {statusInfo.masked_preview}
                        </span>
                      )}
                    </label>
                    <Input
                      type={sf.is_secret ? 'password' : 'text'}
                      autoComplete="new-password"
                      value={secretInputs[sf.key] || ''}
                      onChange={(e) =>
                        setSecretInputs((prev) => ({ ...prev, [sf.key]: e.target.value }))
                      }
                      placeholder={
                        statusInfo?.configured
                          ? 'Để trống nếu giữ nguyên khóa hiện tại'
                          : sf.placeholder || `Nhập ${sf.label}`
                      }
                    />
                  </div>
                );
              })}
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button
              type="button"
              variant="secondary"
              disabled={submitting}
              onClick={() => setModalOpen(false)}
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              {editingApp ? 'Lưu cập nhật' : 'Tạo ứng dụng'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

export default AdminIntegrations;
