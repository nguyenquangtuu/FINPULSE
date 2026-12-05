import React, { useState, useEffect } from 'react';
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

  const [tab, setTab] = useState('profile'); // 'profile' | 'appearance' | 'notifications' | 'security'
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [currency, setCurrency] = useState(user?.currency || 'VND');
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileSuccess, setProfileSuccess] = useState('');

  // Notification Preferences
  const THRESHOLD_OPTIONS = [50, 70, 80, 90, 100];
  const [emailAlerts, setEmailAlerts] = useState(true);
  const [alertThreshold, setAlertThreshold] = useState(80);
  const [dailyReminder, setDailyReminder] = useState(true);
  const [reminderTime, setReminderTime] = useState('20:00');
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [prefsSuccess, setPrefsSuccess] = useState('');

  // Active Sessions
  const [sessions, setSessions] = useState([]);
  const [revokeTargetId, setRevokeTargetId] = useState(null);
  const [revoking, setRevoking] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
      setCurrency(user.currency || 'VND');
    }

    const loadPrefsAndSessions = async () => {
      try {
        const [pRes, sRes] = await Promise.all([
          api.get('/api/notifications/preferences'),
          api.get('/api/auth/sessions'),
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
      } catch (err) {
        console.error(err);
      }
    };

    loadPrefsAndSessions();
  }, [user]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    setProfileSuccess('');

    try {
      await updateProfile({ full_name: fullName, currency });
      showToast('Đã cập nhật hồ sơ');
    } catch (err) {
      showToast('Không thể cập nhật hồ sơ', err.message || 'Thất bại', 'ERROR');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSavePrefs = async (e) => {
    e.preventDefault();
    setSavingPrefs(true);
    setPrefsSuccess('');

    try {
      await api.put('/api/notifications/preferences', {
        email_alerts_enabled: emailAlerts,
        alert_threshold: alertThreshold,
        daily_reminder_enabled: dailyReminder,
        daily_reminder_time: reminderTime,
      });
      showToast('Đã lưu cài đặt thông báo');
      setPrefsSuccess('Đã cập nhật tùy chọn nhận thông báo!');
      setTimeout(() => setPrefsSuccess(''), 3000);
    } catch (err) {
      alert('Lỗi: ' + (err.message || 'Thất bại'));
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
      await api.post(`/api/auth/sessions/${revokeTargetId}/revoke`);
      setSessions((prev) => prev.filter((s) => s.session_id !== revokeTargetId));
      setRevokeTargetId(null);
      showToast('Đã thu hồi phiên đăng nhập');
    } catch (err) {
      showToast('Không thể thu hồi phiên', err.message || 'Thất bại', 'ERROR');
    } finally {
      setRevoking(false);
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
          Quản lý hồ sơ, tiền tệ, giao diện và phiên đăng nhập.
        </p>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-border-subtle text-xs gap-5 overflow-x-auto">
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

            <Select
              label="Đơn vị tiền tệ"
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            >
              <option value="VND">VND (₫)</option>
              <option value="USD">USD ($)</option>
            </Select>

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
                    className={`relative inline-flex h-5 w-9 shrink-0 rounded-full transition-colors cursor-pointer ${
                      emailAlerts ? 'bg-accent-primary' : 'bg-border-subtle'
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white shadow-xs transition-transform mt-0.5 ${
                        emailAlerts ? 'translate-x-4' : 'translate-x-0.5'
                      }`}
                    />
                  </button>
                </div>

                {emailAlerts && (
                  <div className="pt-1">
                    <div className="text-[11px] font-medium text-text-secondary mb-2">
                      Mốc cảnh báo hạn mức
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {THRESHOLD_OPTIONS.map((t) => {
                        const active = alertThreshold === t;
                        return (
                          <button
                            key={t}
                            type="button"
                            onClick={() => setAlertThreshold(t)}
                            className={`px-3 py-1.5 rounded text-xs font-medium border transition-colors cursor-pointer tabular-nums ${
                              active
                                ? 'border-accent-primary bg-accent-primary/10 text-accent-primary font-semibold'
                                : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                            }`}
                          >
                            {t}%
                          </button>
                        );
                      })}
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
                    className={`relative inline-flex h-5 w-9 shrink-0 rounded-full transition-colors cursor-pointer ${
                      dailyReminder ? 'bg-accent-primary' : 'bg-border-subtle'
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white shadow-xs transition-transform mt-0.5 ${
                        dailyReminder ? 'translate-x-4' : 'translate-x-0.5'
                      }`}
                    />
                  </button>
                </div>

                {dailyReminder && (
                  <div className="pt-1">
                    <div className="text-[11px] font-medium text-text-secondary mb-2">
                      Giờ nhắc
                    </div>
                    <div className="flex items-center gap-2 max-w-[240px]">
                      <Select
                        value={(reminderTime || '20:00').split(':')[0]}
                        onChange={(e) => {
                          const mins = (reminderTime || '20:00').split(':')[1] || '00';
                          setReminderTime(`${e.target.value}:${mins}`);
                        }}
                        containerClassName="flex-1"
                      >
                        {Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0')).map((h) => (
                          <option key={h} value={h}>{h} giờ</option>
                        ))}
                      </Select>
                      <span className="text-text-secondary font-semibold">:</span>
                      <Select
                        value={(reminderTime || '20:00').split(':')[1] || '00'}
                        onChange={(e) => {
                          const hrs = (reminderTime || '20:00').split(':')[0] || '20';
                          setReminderTime(`${hrs}:${e.target.value}`);
                        }}
                        containerClassName="flex-1"
                      >
                        {Array.from({ length: 12 }, (_, i) => String(i * 5).padStart(2, '0')).map((m) => (
                          <option key={m} value={m}>{m} phút</option>
                        ))}
                      </Select>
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
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-text-primary truncate">{label}</span>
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
