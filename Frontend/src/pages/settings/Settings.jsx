import React, { useState, useEffect } from 'react';
import { useSearchParams, useLocation } from 'react-router-dom';
import {
  Sun,
  Moon,
  Laptop,
  CheckCircle2,
  Smartphone,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useTheme } from '../../contexts/ThemeContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { ConfirmModal } from '../../components/common/ConfirmModal';
import { formatDate } from '../../utils/formatters';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';

const parseDeviceInfo = (ua = '') => {
  if (!ua) return { label: 'Trình duyệt web', isMobile: false };
  const s = String(ua);
  const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(s);

  let browser = 'Trình duyệt web';
  if (/Edg\//i.test(s)) browser = 'Microsoft Edge';
  else if (/OPR\/|Opera/i.test(s)) browser = 'Opera';
  else if (/Chrome\//i.test(s)) browser = 'Chrome';
  else if (/Firefox\//i.test(s)) browser = 'Firefox';
  else if (/Safari\//i.test(s)) browser = 'Safari';

  let os = '';
  if (/Windows NT/i.test(s)) os = 'Windows';
  else if (/iPhone/i.test(s)) os = 'iPhone';
  else if (/iPad/i.test(s)) os = 'iPad';
  else if (/Android/i.test(s)) os = 'Android';
  else if (/Mac OS X|Macintosh/i.test(s)) os = 'macOS';
  else if (/Linux/i.test(s)) os = 'Linux';

  return {
    label: os ? `${browser} trên ${os}` : browser,
    isMobile,
  };
};

export const Settings = () => {
  const { user, updateProfile, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { showToast, browserPermission, requestBrowserPermission } = useNotifications();
  const location = useLocation();
  const isAdmin = user?.role === 'ADMIN' && location.pathname.startsWith('/admin');

  const [searchParams] = useSearchParams();
  const requestedTab = searchParams.get('tab');
  const validTabs = isAdmin
    ? ['profile', 'appearance', 'security', 'system']
    : ['profile', 'appearance', 'notifications', 'security'];
  const [tab, setTab] = useState(
    requestedTab && validTabs.includes(requestedTab) ? requestedTab : (isAdmin ? 'system' : 'profile')
  ); // 'profile' | 'appearance' | 'notifications' | 'security' | 'system'

  useEffect(() => {
    if (requestedTab && validTabs.includes(requestedTab)) {
      setTab(requestedTab);
    } else if (isAdmin) {
      setTab('system');
    }
  }, [requestedTab, isAdmin]);
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileSuccess, setProfileSuccess] = useState('');

  // Notification Preferences
  const THRESHOLD_OPTIONS = [50, 70, 80, 90, 100];
  const TIME_PRESETS = ['08:00', '12:30', '20:00', '21:30'];
  const [emailAlerts, setEmailAlerts] = useState(true);
  const [alertThreshold, setAlertThreshold] = useState(80);
  const [dailyReminder, setDailyReminder] = useState(true);
  const [reminderTime, setReminderTime] = useState('20:00');
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [prefsSuccess, setPrefsSuccess] = useState('');

  const clampThreshold = (rawVal, fallback = 80) => {
    const digits = String(rawVal ?? '').replace(/\D/g, '');
    if (!digits) return '';
    const num = Number(digits);
    if (Number.isNaN(num)) return fallback;
    return Math.min(100, Math.max(1, num));
  };

  const normalizeTimeHHMM = (val, fallback = '20:00') => {
    const clean = String(val || '').trim().slice(0, 5);
    return /^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(clean) ? clean : fallback;
  };

  const getNextMinuteHHMM = () => {
    const next = new Date(Date.now() + 60 * 1000);
    const hh = String(next.getHours()).padStart(2, '0');
    const mm = String(next.getMinutes()).padStart(2, '0');
    return `${hh}:${mm}`;
  };

  // Active Sessions
  const [sessions, setSessions] = useState([]);
  const [revokeTargetId, setRevokeTargetId] = useState(null);
  const [revoking, setRevoking] = useState(false);

  // Admin System Policies & Background Job
  const [allowRegistration, setAllowRegistration] = useState(true);
  const [defaultAlertThreshold, setDefaultAlertThreshold] = useState(80);
  const [defaultReminderTime, setDefaultReminderTime] = useState('20:00');
  const [maxAttachmentSizeMb, setMaxAttachmentSizeMb] = useState(10);
  const [savingSystemSettings, setSavingSystemSettings] = useState(false);
  const [runningRecurringSweep, setRunningRecurringSweep] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
    }

    const loadPrefsAndSessions = async () => {
      try {
        const [pRes, sRes, sysRes] = await Promise.all([
          isAdmin ? Promise.resolve({ data: null }) : api.get('/api/notifications/preferences'),
          api.get('/api/auth/sessions'),
          isAdmin ? api.get('/api/auth/admin/settings') : Promise.resolve({ data: null }),
        ]);
        if (pRes.data) {
          setEmailAlerts(pRes.data.email_alerts_enabled);
          if (typeof pRes.data.alert_threshold === 'number') {
            setAlertThreshold(pRes.data.alert_threshold);
          }
          setDailyReminder(pRes.data.daily_reminder_enabled);
          setReminderTime(pRes.data.daily_reminder_time || '20:00');
        }
        if (sRes.data) {
          setSessions(sRes.data);
        }
        if (sysRes?.data) {
          if (typeof sysRes.data.allow_registration === 'boolean') {
            setAllowRegistration(sysRes.data.allow_registration);
          }
          if (typeof sysRes.data.default_alert_threshold === 'number') {
            setDefaultAlertThreshold(sysRes.data.default_alert_threshold);
          }
          if (sysRes.data.default_reminder_time) {
            setDefaultReminderTime(sysRes.data.default_reminder_time);
          }
          if (typeof sysRes.data.max_attachment_size_mb === 'number') {
            setMaxAttachmentSizeMb(sysRes.data.max_attachment_size_mb);
          }
        }
      } catch (err) {
        console.error(err);
      }
    };

    loadPrefsAndSessions();
  }, [user, isAdmin]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    setProfileSuccess('');

    try {
      await updateProfile({ full_name: fullName, currency: 'VND' });
      showToast('Đã cập nhật hồ sơ');
    } catch (err) {
      showToast('Không thể cập nhật hồ sơ', err.message || 'Thất bại', 'ERROR');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSavePrefs = async (e) => {
    e.preventDefault();
    const safeThreshold = Number(alertThreshold);
    if (!safeThreshold || safeThreshold < 1 || safeThreshold > 100) {
      showToast('Mốc cảnh báo không hợp lệ', 'Vui lòng nhập giá trị từ 1% đến 100%.', 'ERROR');
      return;
    }
    const safeTime = normalizeTimeHHMM(reminderTime, '');
    if (!safeTime) {
      showToast('Giờ nhắc không hợp lệ', 'Vui lòng nhập đúng định dạng giờ:phút (00:00 – 23:59).', 'ERROR');
      return;
    }

    setSavingPrefs(true);
    setPrefsSuccess('');

    try {
      await api.put('/api/notifications/preferences', {
        email_alerts_enabled: emailAlerts,
        alert_threshold: safeThreshold,
        daily_reminder_enabled: dailyReminder,
        daily_reminder_time: safeTime,
      });
      setAlertThreshold(safeThreshold);
      setReminderTime(safeTime);
      showToast('Đã lưu cài đặt thông báo');
      setPrefsSuccess('Đã cập nhật tùy chọn nhận thông báo!');
      setTimeout(() => setPrefsSuccess(''), 3000);
    } catch (err) {
      showToast('Không thể lưu cài đặt thông báo', err.message || 'Thất bại', 'ERROR');
    } finally {
      setSavingPrefs(false);
    }
  };

  const handleRevokeSession = (sessionId) => {
    setRevokeTargetId(sessionId);
  };

  const confirmRevokeSession = async () => {
    if (!revokeTargetId || revoking) return;
    setRevoking(true);
    try {
      const targetSession = sessions.find((s) => s.session_id === revokeTargetId);
      await api.post(`/api/auth/sessions/${revokeTargetId}/revoke`);
      setSessions((prev) => prev.filter((s) => s.session_id !== revokeTargetId));
      setRevokeTargetId(null);
      if (targetSession?.is_current) {
        await logout();
        return;
      }
      showToast('Đã thu hồi phiên đăng nhập');
    } catch (err) {
      showToast('Không thể thu hồi phiên', err.message || 'Thất bại', 'ERROR');
    } finally {
      setRevoking(false);
    }
  };

  const handleToggleRegistration = async (nextVal) => {
    setAllowRegistration(nextVal);
    setSavingSystemSettings(true);
    try {
      await api.put('/api/auth/admin/settings', { allow_registration: nextVal });
      showToast(nextVal ? 'Đã mở đăng ký tài khoản mới' : 'Đã đóng đăng ký tài khoản mới');
    } catch (err) {
      setAllowRegistration(!nextVal);
      showToast('Không thể cập nhật cài đặt', err.message || 'Thất bại', 'ERROR');
    } finally {
      setSavingSystemSettings(false);
    }
  };

  const handleSaveSystemPolicies = async (e) => {
    e.preventDefault();
    const safeThreshold = Number(defaultAlertThreshold);
    if (!safeThreshold || safeThreshold < 1 || safeThreshold > 100) {
      showToast('Mốc cảnh báo mặc định không hợp lệ', 'Vui lòng nhập giá trị từ 1% đến 100%.', 'ERROR');
      return;
    }
    const safeTime = normalizeTimeHHMM(defaultReminderTime, '');
    if (!safeTime) {
      showToast('Giờ nhắc mặc định không hợp lệ', 'Vui lòng nhập đúng định dạng 00:00 – 23:59.', 'ERROR');
      return;
    }

    setSavingSystemSettings(true);
    try {
      await api.put('/api/auth/admin/settings', {
        allow_registration: allowRegistration,
        default_alert_threshold: safeThreshold,
        default_reminder_time: safeTime,
        max_attachment_size_mb: Number(maxAttachmentSizeMb) || 10,
      });
      setDefaultAlertThreshold(safeThreshold);
      setDefaultReminderTime(safeTime);
      showToast('Đã lưu chính sách mặc định của hệ thống');
    } catch (err) {
      showToast('Không thể lưu chính sách', err.message || 'Thất bại', 'ERROR');
    } finally {
      setSavingSystemSettings(false);
    }
  };

  const handleRunRecurringSweep = async () => {
    setRunningRecurringSweep(true);
    try {
      const res = await api.post('/api/admin/jobs/execute-recurring');
      const count = res.data?.executed_count ?? 0;
      showToast('Đã quét giao dịch định kỳ', `Đã xử lý ${count} giao dịch đến hạn.`);
    } catch (err) {
      showToast('Không thể chạy quét định kỳ', err.message || 'Thất bại', 'ERROR');
    } finally {
      setRunningRecurringSweep(false);
    }
  };

  const handleLogoutAll = async () => {
    try {
      await Promise.all(
        sessions.map((s) => api.post(`/api/auth/sessions/${s.session_id}/revoke`))
      );
    } catch (err) {
      console.error('Error revoking all sessions:', err);
    } finally {
      logout();
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">
          Cài đặt
        </h1>
        <p className="text-xs text-text-secondary mt-0.5">
          {isAdmin
            ? 'Quản lý hồ sơ, giao diện và phiên đăng nhập.'
            : 'Quản lý hồ sơ, tiền tệ, giao diện và phiên đăng nhập.'}
        </p>
      </div>

      {/* Tabs */}
      {!isAdmin && (
      <div className="flex border-b border-border-subtle text-xs gap-5 overflow-x-auto no-scrollbar">
        <button
          onClick={() => setTab('profile')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            tab === 'profile'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Hồ sơ
        </button>
        <button
          onClick={() => setTab('appearance')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            tab === 'appearance'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Giao diện
        </button>
        {!isAdmin && (
          <button
            onClick={() => setTab('notifications')}
            className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
              tab === 'notifications'
                ? 'border-accent-primary text-accent-primary font-semibold'
                : 'border-transparent text-text-secondary hover:text-text-primary'
            }`}
          >
            Thông báo
          </button>
        )}
        {isAdmin && (
          <button
            onClick={() => setTab('system')}
            className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
              tab === 'system'
                ? 'border-accent-primary text-accent-primary font-semibold'
                : 'border-transparent text-text-secondary hover:text-text-primary'
            }`}
          >
            Hệ thống
          </button>
        )}
        <button
          onClick={() => setTab('security')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            tab === 'security'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Bảo mật
        </button>
      </div>
      )}

      {/* Tab 1: Profile & Currency */}
      {tab === 'profile' && (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 max-w-2xl">
          <form onSubmit={handleSaveProfile} className="space-y-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Thông tin cá nhân
            </h2>
            {profileSuccess && (
              <div className="p-3 rounded bg-status-positive/10 border border-status-positive/30 text-xs text-status-positive flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{profileSuccess}</span>
              </div>
            )}

            <Input
              label="Email"
              value={user?.email || ''}
              disabled
            />

            <Input
              label="Họ và tên"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />

            {!isAdmin && (
              <Input
                label="Đơn vị tiền tệ"
                value="VND (₫)"
                disabled
              />
            )}

            <div className="pt-2">
              <Button type="submit" variant="primary" loading={savingProfile}>
                Lưu thay đổi
              </Button>
            </div>
          </form>
        </div>
      )}

      {/* Tab 2: Appearance */}
      {tab === 'appearance' && (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 max-w-2xl">
          <div>
            <h2 className="text-sm font-semibold text-text-primary mb-3">
              Chế độ hiển thị
            </h2>
            <div className="flex flex-col sm:flex-row gap-3">
              <button
                type="button"
                onClick={() => setTheme('light')}
                className={`flex-1 py-3 px-4 rounded border text-xs font-semibold flex items-center justify-center gap-2 cursor-pointer transition-colors ${
                  theme === 'light'
                    ? 'border-accent-primary bg-accent-primary/10 text-accent-primary'
                    : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                }`}
              >
                <Sun className="w-4 h-4" /> Sáng
              </button>
              <button
                type="button"
                onClick={() => setTheme('dark')}
                className={`flex-1 py-3 px-4 rounded border text-xs font-semibold flex items-center justify-center gap-2 cursor-pointer transition-colors ${
                  theme === 'dark'
                    ? 'border-accent-primary bg-accent-primary/10 text-accent-primary'
                    : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                }`}
              >
                <Moon className="w-4 h-4" /> Tối
              </button>
              <button
                type="button"
                onClick={() => setTheme('system')}
                className={`flex-1 py-3 px-4 rounded border text-xs font-semibold flex items-center justify-center gap-2 cursor-pointer transition-colors ${
                  theme === 'system'
                    ? 'border-accent-primary bg-accent-primary/10 text-accent-primary'
                    : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                }`}
              >
                <Laptop className="w-4 h-4" /> Hệ thống
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Tab 3: Notifications */}
      {tab === 'notifications' && (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4 max-w-2xl">
          <form onSubmit={handleSavePrefs} className="space-y-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Tùy chọn thông báo
            </h2>

            <div className="divide-y divide-border-subtle">
              {/* Email budget alerts */}
              <div className="py-4 first:pt-1 space-y-3">
                <div className="flex items-center justify-between gap-4">
                  <div className="text-xs font-semibold text-text-primary">
                    Cảnh báo ngân sách qua email
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={emailAlerts}
                    onClick={() => setEmailAlerts((v) => !v)}
                    className={`relative inline-flex h-6 w-11 sm:h-5 sm:w-9 shrink-0 rounded-full transition-colors cursor-pointer ${
                      emailAlerts ? 'bg-accent-primary' : 'bg-border-subtle'
                    }`}
                  >
                    <span
                      className={`inline-block h-5 w-5 sm:h-4 sm:w-4 transform rounded-full bg-white shadow-xs transition-transform mt-0.5 ${
                        emailAlerts ? 'translate-x-5 sm:translate-x-4' : 'translate-x-0.5'
                      }`}
                    />
                  </button>
                </div>

                {emailAlerts && (
                  <div className="pt-1 space-y-2">
                    <div className="text-[11px] font-medium text-text-secondary">
                      Mốc cảnh báo hạn mức (chọn nhanh hoặc tự nhập 1% – 100%)
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {THRESHOLD_OPTIONS.map((t) => {
                        const active = Number(alertThreshold) === t;
                        return (
                          <button
                            key={t}
                            type="button"
                            onClick={() => setAlertThreshold(t)}
                            className={`h-9 px-3 rounded text-xs font-medium border transition-colors cursor-pointer tabular-nums ${
                              active
                                ? 'border-accent-primary bg-accent-primary/10 text-accent-primary font-semibold'
                                : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                            }`}
                          >
                            {t}%
                          </button>
                        );
                      })}

                      <div className="relative flex items-center">
                        <input
                          type="text"
                          inputMode="numeric"
                          aria-label="Nhập mốc phần trăm cảnh báo tùy chỉnh"
                          placeholder="VD: 75"
                          value={alertThreshold}
                          onChange={(e) => setAlertThreshold(clampThreshold(e.target.value))}
                          onBlur={() => {
                            if (!alertThreshold) setAlertThreshold(80);
                          }}
                          className={`h-10 sm:h-9 w-24 pl-3 pr-7 rounded text-base sm:text-xs font-semibold tabular-nums bg-bg-surface text-text-primary border transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20 ${
                            alertThreshold && !THRESHOLD_OPTIONS.includes(Number(alertThreshold))
                              ? 'border-accent-primary ring-1 ring-accent-primary/20'
                              : 'border-border-subtle'
                          }`}
                        />
                        <span className="absolute right-2.5 text-xs font-semibold text-text-secondary pointer-events-none">
                          %
                        </span>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Daily reminder */}
              <div className="py-4 last:pb-1 space-y-3">
                <div className="flex items-center justify-between gap-4">
                  <div className="text-xs font-semibold text-text-primary">
                    Nhắc nhở ghi chép hàng ngày
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={dailyReminder}
                    onClick={() => setDailyReminder((v) => !v)}
                    className={`relative inline-flex h-6 w-11 sm:h-5 sm:w-9 shrink-0 rounded-full transition-colors cursor-pointer ${
                      dailyReminder ? 'bg-accent-primary' : 'bg-border-subtle'
                    }`}
                  >
                    <span
                      className={`inline-block h-5 w-5 sm:h-4 sm:w-4 transform rounded-full bg-white shadow-xs transition-transform mt-0.5 ${
                        dailyReminder ? 'translate-x-5 sm:translate-x-4' : 'translate-x-0.5'
                      }`}
                    />
                  </button>
                </div>

                {dailyReminder && (
                  <div className="pt-1 space-y-2">
                    <div className="text-[11px] font-medium text-text-secondary">
                      Giờ nhắc (nhập trực tiếp từng phút 00:00 – 23:59 hoặc chọn mốc nhanh)
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="time"
                        step="60"
                        value={reminderTime || '20:00'}
                        onChange={(e) => setReminderTime(e.target.value)}
                        aria-label="Nhập giờ nhắc nhở hàng ngày"
                        className="h-10 sm:h-9 px-3 rounded text-base sm:text-xs font-semibold tabular-nums bg-bg-surface text-text-primary border border-border-subtle transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20"
                      />

                      {TIME_PRESETS.map((preset) => {
                        const active = reminderTime === preset;
                        return (
                          <button
                            key={preset}
                            type="button"
                            onClick={() => setReminderTime(preset)}
                            className={`h-9 px-2.5 rounded text-xs font-medium border transition-colors cursor-pointer tabular-nums ${
                              active
                                ? 'border-accent-primary bg-accent-primary/10 text-accent-primary font-semibold'
                                : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                            }`}
                          >
                            {preset}
                          </button>
                        );
                      })}

                      <button
                        type="button"
                        onClick={() => setReminderTime(getNextMinuteHHMM())}
                        title="Đặt giờ nhắc thành phút kế tiếp tính từ hiện tại"
                        className="h-9 px-2.5 rounded text-xs font-medium border border-dashed border-accent-primary/60 bg-accent-primary/5 text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer"
                      >
                        +1 phút
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {/* Browser notification permission */}
              <div className="py-4 last:pb-1 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-semibold text-text-primary">
                    Thông báo trình duyệt
                  </div>
                  <p className="text-[11px] text-text-secondary mt-0.5">
                    Hiển thị thông báo ngay cả khi bạn chuyển sang tab khác.
                  </p>
                </div>
                {browserPermission === 'granted' ? (
                  <span className="inline-flex items-center gap-1.5 text-xs font-medium text-status-positive">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Đã bật
                  </span>
                ) : browserPermission === 'denied' ? (
                  <span className="text-xs text-text-secondary">
                    Đang bị chặn trên trình duyệt
                  </span>
                ) : (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={async () => {
                      const perm = await requestBrowserPermission();
                      if (perm === 'granted') {
                        showToast('Đã bật thông báo trình duyệt');
                      } else if (perm === 'denied') {
                        showToast('Trình duyệt đang chặn thông báo', 'Vui lòng cấp quyền trong cài đặt trình duyệt hoặc mở qua HTTPS.', 'ERROR');
                      }
                    }}
                    className="shrink-0"
                  >
                    Cho phép
                  </Button>
                )}
              </div>
            </div>

            <div className="pt-1">
              <Button type="submit" variant="primary" loading={savingPrefs}>
                Lưu thay đổi
              </Button>
            </div>
          </form>
        </div>
      )}

      {/* Admin Tab: System Policies & Jobs */}
      {isAdmin && tab === 'system' && (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 max-w-2xl">
          <form onSubmit={handleSaveSystemPolicies} className="space-y-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Vận hành &amp; Chính sách mặc định
            </h2>
            <div className="divide-y divide-border-subtle">
              <div className="py-4 first:pt-1 flex items-center justify-between gap-4">
                <div>
                  <div className="text-xs font-semibold text-text-primary">
                    Cho phép đăng ký tài khoản mới
                  </div>
                  <p className="text-[11px] text-text-secondary mt-0.5">
                    Khi tắt, người dùng mới không thể tự đăng ký từ trang đăng nhập.
                  </p>
                </div>
                <button
                  type="button"
                  role="switch"
                  disabled={savingSystemSettings}
                  aria-checked={allowRegistration}
                  onClick={() => handleToggleRegistration(!allowRegistration)}
                  className={`relative inline-flex h-6 w-11 sm:h-5 sm:w-9 shrink-0 rounded-full transition-colors cursor-pointer disabled:opacity-50 ${
                    allowRegistration ? 'bg-accent-primary' : 'bg-border-subtle'
                  }`}
                >
                  <span
                    className={`inline-block h-5 w-5 sm:h-4 sm:w-4 transform rounded-full bg-white shadow-xs transition-transform mt-0.5 ${
                      allowRegistration ? 'translate-x-5 sm:translate-x-4' : 'translate-x-0.5'
                    }`}
                  />
                </button>
              </div>

              <div className="py-4 space-y-2.5">
                <div>
                  <div className="text-xs font-semibold text-text-primary">
                    Mốc cảnh báo ngân sách mặc định
                  </div>
                  <p className="text-[11px] text-text-secondary mt-0.5">
                    Áp dụng mặc định cho tài khoản người dùng mới tạo (chọn nhanh hoặc tự nhập 1% – 100%).
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {THRESHOLD_OPTIONS.map((t) => {
                    const active = Number(defaultAlertThreshold) === t;
                    return (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setDefaultAlertThreshold(t)}
                        className={`h-9 px-3 rounded text-xs font-medium border transition-colors cursor-pointer tabular-nums ${
                          active
                            ? 'border-accent-primary bg-accent-primary/10 text-accent-primary font-semibold'
                            : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                        }`}
                      >
                        {t}%
                      </button>
                    );
                  })}

                  <div className="relative flex items-center">
                    <input
                      type="text"
                      inputMode="numeric"
                      aria-label="Nhập mốc cảnh báo mặc định tùy chỉnh"
                      placeholder="VD: 75"
                      value={defaultAlertThreshold}
                      onChange={(e) => setDefaultAlertThreshold(clampThreshold(e.target.value))}
                      onBlur={() => {
                        if (!defaultAlertThreshold) setDefaultAlertThreshold(80);
                      }}
                      className={`h-10 sm:h-9 w-24 pl-3 pr-7 rounded text-base sm:text-xs font-semibold tabular-nums bg-bg-surface text-text-primary border transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20 ${
                        defaultAlertThreshold && !THRESHOLD_OPTIONS.includes(Number(defaultAlertThreshold))
                          ? 'border-accent-primary ring-1 ring-accent-primary/20'
                          : 'border-border-subtle'
                      }`}
                    />
                    <span className="absolute right-2.5 text-xs font-semibold text-text-secondary pointer-events-none">
                      %
                    </span>
                  </div>
                </div>
              </div>

              <div className="py-4 grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <div className="text-xs font-semibold text-text-primary mb-1.5">
                    Giờ nhắc ghi chép mặc định
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      type="time"
                      step="60"
                      value={defaultReminderTime || '20:00'}
                      onChange={(e) => setDefaultReminderTime(e.target.value)}
                      aria-label="Nhập giờ nhắc ghi chép mặc định"
                      className="h-10 sm:h-9 px-3 rounded text-base sm:text-xs font-semibold tabular-nums bg-bg-surface text-text-primary border border-border-subtle transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20"
                    />
                    {['08:00', '20:00'].map((preset) => (
                      <button
                        key={preset}
                        type="button"
                        onClick={() => setDefaultReminderTime(preset)}
                        className={`h-9 px-2.5 rounded text-xs font-medium border transition-colors cursor-pointer tabular-nums ${
                          defaultReminderTime === preset
                            ? 'border-accent-primary bg-accent-primary/10 text-accent-primary font-semibold'
                            : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                        }`}
                      >
                        {preset}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <Select
                    label="Giới hạn dung lượng chứng từ"
                    value={String(maxAttachmentSizeMb)}
                    onChange={(e) => setMaxAttachmentSizeMb(Number(e.target.value))}
                  >
                    {[2, 5, 10, 15, 20].map((mb) => (
                      <option key={mb} value={String(mb)}>
                        Tối đa {mb} MB / tệp
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <div className="py-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-semibold text-text-primary">
                    Quét giao dịch định kỳ đến hạn
                  </div>
                  <p className="text-[11px] text-text-secondary mt-0.5">
                    Thực thi ngay tiến trình xử lý các quy tắc lặp đến hạn trên toàn hệ thống.
                  </p>
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  loading={runningRecurringSweep}
                  onClick={handleRunRecurringSweep}
                >
                  Chạy ngay
                </Button>
              </div>
            </div>

            <div className="pt-1">
              <Button type="submit" variant="primary" loading={savingSystemSettings}>
                Lưu chính sách
              </Button>
            </div>
          </form>
        </div>
      )}

      {/* Tab 4: Security & Active Sessions */}
      {tab === 'security' && (
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4 max-w-2xl">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-text-primary">
              Phiên đăng nhập đang hoạt động
            </h2>
            {sessions.length > 0 && (
              <Button variant="secondary" size="sm" icon={LogOut} onClick={handleLogoutAll} className="shrink-0">
                Đăng xuất tất cả
              </Button>
            )}
          </div>

          {sessions.length === 0 ? (
            <div className="py-8 text-center text-xs text-text-secondary border border-border-subtle rounded">
              Không có phiên đăng nhập nào đang hoạt động.
            </div>
          ) : (
            <div className="divide-y divide-border-subtle">
              {sessions.map((s) => {
                const { label, isMobile } = parseDeviceInfo(s.device_info);
                const DeviceIcon = isMobile ? Smartphone : Laptop;
                return (
                  <div
                    key={s.session_id}
                    className="py-3.5 first:pt-1 last:pb-1 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="p-2 rounded bg-bg-elevated text-text-secondary shrink-0">
                        <DeviceIcon className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-semibold text-text-primary truncate">{label}</span>
                          {s.is_current && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-accent-primary/15 text-accent-primary font-semibold shrink-0">
                              Thiết bị này
                            </span>
                          )}
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-status-positive font-medium shrink-0">
                            Đang hoạt động
                          </span>
                        </div>
                        <div className="text-[11px] text-text-secondary mt-0.5">
                          IP: {s.ip_address || '127.0.0.1'} &bull; Đăng nhập lúc {formatDate(s.created_at, true)}
                        </div>
                      </div>
                    </div>

                    <Button
                      variant="destructive"
                      size="sm"
                      onClick={() => handleRevokeSession(s.session_id)}
                      className="shrink-0 self-end sm:self-center"
                    >
                      Thu hồi
                    </Button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      <ConfirmModal
        isOpen={Boolean(revokeTargetId)}
        onClose={() => setRevokeTargetId(null)}
        onConfirm={confirmRevokeSession}
        title="Thu hồi phiên đăng nhập"
        message="Bạn có chắc muốn thu hồi phiên này và đăng xuất thiết bị khỏi tài khoản?"
        confirmLabel="Thu hồi"
        loading={revoking}
      />
    </div>
  );
};
