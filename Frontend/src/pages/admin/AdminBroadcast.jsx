import React, { useState, useEffect, useMemo, useRef } from 'react';
import { Bell, Send, Trash2, Users, UserCheck, X, Plus, Search } from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatDate } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { ConfirmModal } from '../../components/common/ConfirmModal';
import { ListSkeleton } from '../../components/common/Skeleton';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const AdminBroadcast = () => {
  const { showToast } = useNotifications();
  const [targetMode, setTargetMode] = useState('ALL'); // 'ALL' | 'TARGETED'
  const [recipientEmails, setRecipientEmails] = useState([]);
  const [emailInput, setEmailInput] = useState('');
  const [availableUsers, setAvailableUsers] = useState([]);
  const [suggestOpen, setSuggestOpen] = useState(false);

  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [sendEmail, setSendEmail] = useState(false);
  const [sending, setSending] = useState(false);

  const [history, setHistory] = useState([]);
  const [historyPage, setHistoryPage] = useState(1);
  const HISTORY_PAGE_SIZE = 5;
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [recallTarget, setRecallTarget] = useState(null);
  const [recalling, setRecalling] = useState(false);

  const pickerRef = useRef(null);

  const loadHistory = async () => {
    setLoadingHistory(true);
    try {
      const res = await api.get('/api/notifications/admin/broadcasts');
      setHistory(res.data || []);
    } catch (err) {
      console.error('Error loading broadcast history:', err);
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  // Load active users for quick autocomplete suggestions when targeted mode is selected
  useEffect(() => {
    if (targetMode !== 'TARGETED' || availableUsers.length > 0) return;
    const loadActiveUsers = async () => {
      try {
        const res = await api.get('/api/auth/admin/users', {
          params: { page: 1, limit: 100, status: 'ACTIVE' },
        });
        setAvailableUsers(res.data?.items || []);
      } catch (err) {
        console.error('Could not load user suggestions:', err);
      }
    };
    loadActiveUsers();
  }, [targetMode, availableUsers.length]);

  // Close autocomplete dropdown on outside click/tap
  useEffect(() => {
    if (!suggestOpen) return undefined;
    const handleOutside = (e) => {
      if (pickerRef.current && !pickerRef.current.contains(e.target)) {
        setSuggestOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('touchstart', handleOutside, { passive: true });
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('touchstart', handleOutside);
    };
  }, [suggestOpen]);

  const commitEmailsFromText = (rawText) => {
    const tokens = String(rawText || '')
      .split(/[\s,;]+/)
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    if (tokens.length === 0) return { validAdded: [], invalid: [] };

    const invalid = tokens.filter((t) => !EMAIL_PATTERN.test(t));
    const valid = tokens.filter((t) => EMAIL_PATTERN.test(t));

    if (valid.length > 0) {
      setRecipientEmails((prev) => {
        const merged = new Set(prev);
        valid.forEach((v) => merged.add(v));
        return Array.from(merged);
      });
    }
    return { validAdded: valid, invalid };
  };

  const handleAddTypedEmail = () => {
    if (!emailInput.trim()) return;
    const { invalid } = commitEmailsFromText(emailInput);
    if (invalid.length > 0) {
      showToast('Email chưa đúng định dạng', invalid.join(', '), 'ERROR');
      setEmailInput(invalid.join(', '));
      return;
    }
    setEmailInput('');
  };

  const handleRemoveEmail = (targetEmail) => {
    setRecipientEmails((prev) => prev.filter((e) => e !== targetEmail));
  };

  const filteredSuggestions = useMemo(() => {
    const needle = emailInput.trim().toLowerCase();
    return availableUsers
      .filter((u) => u.email && !recipientEmails.includes(u.email.toLowerCase()))
      .filter((u) => {
        if (!needle) return u.role !== 'ADMIN';
        return (
          u.email.toLowerCase().includes(needle) ||
          (u.full_name || '').toLowerCase().includes(needle)
        );
      })
      .slice(0, 8);
  }, [availableUsers, recipientEmails, emailInput]);

  const handleBroadcast = async (e) => {
    e.preventDefault();
    if (!title.trim() || !content.trim()) {
      showToast('Vui lòng nhập tiêu đề và nội dung', '', 'ERROR');
      return;
    }

    let finalEmails = [...recipientEmails];
    if (targetMode === 'TARGETED') {
      if (emailInput.trim()) {
        const tokens = emailInput
          .split(/[\s,;]+/)
          .map((s) => s.trim().toLowerCase())
          .filter(Boolean);
        const invalid = tokens.filter((t) => !EMAIL_PATTERN.test(t));
        if (invalid.length > 0) {
          showToast('Email người nhận không hợp lệ', invalid.join(', '), 'ERROR');
          return;
        }
        finalEmails = Array.from(new Set([...finalEmails, ...tokens]));
        setRecipientEmails(finalEmails);
        setEmailInput('');
      }
      if (finalEmails.length === 0) {
        showToast('Chưa có người nhận', 'Vui lòng nhập email hoặc chọn ít nhất 1 người nhận.', 'ERROR');
        return;
      }
    }

    setSending(true);
    try {
      const payload = {
        title: title.trim(),
        content: content.trim(),
        send_email: sendEmail,
      };
      if (targetMode === 'TARGETED') {
        payload.recipient_emails = finalEmails;
      }

      const res = await api.post('/api/notifications/admin/broadcast', payload);
      const count = res.data?.recipient_count ?? finalEmails.length;
      showToast('Đã gửi thông báo', `Đã gửi tới ${count} người dùng.`);
      setTitle('');
      setContent('');
      if (targetMode === 'TARGETED') {
        setRecipientEmails([]);
        setEmailInput('');
      }
      loadHistory();
    } catch (err) {
      showToast('Không thể gửi thông báo', err.message || 'Thất bại', 'ERROR');
    } finally {
      setSending(false);
    }
  };

  const confirmRecall = async () => {
    if (!recallTarget || recalling) return;
    setRecalling(true);
    try {
      await api.delete(`/api/notifications/admin/broadcasts/${recallTarget.broadcast_id}`);
      setRecallTarget(null);
      showToast('Đã thu hồi thông báo');
      loadHistory();
    } catch (err) {
      showToast('Không thể thu hồi thông báo', err.message || 'Thất bại', 'ERROR');
    } finally {
      setRecalling(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">
          Thông báo
        </h1>
        <p className="text-xs text-text-secondary mt-0.5">
          Gửi thông báo toàn hệ thống hoặc nhập email gửi đích danh tới từng người dùng.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Compose Form */}
        <div className="lg:col-span-5 bg-bg-surface border border-border-subtle rounded-lg p-5">
          <h2 className="text-sm font-semibold text-text-primary mb-4">
            Gửi thông báo mới
          </h2>

          <form onSubmit={handleBroadcast} className="space-y-4">
            {/* Recipient Scope Toggle */}
            <div>
              <label className="text-xs font-medium text-text-secondary block mb-1.5">
                Đối tượng nhận
              </label>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  onClick={() => setTargetMode('ALL')}
                  className={`h-10 sm:h-9 px-2.5 rounded border text-xs font-medium inline-flex items-center justify-center gap-1.5 transition-colors cursor-pointer ${
                    targetMode === 'ALL'
                      ? 'border-accent-primary bg-accent-primary/10 text-accent-primary font-semibold'
                      : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                  }`}
                >
                  <Users className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">Toàn bộ người dùng</span>
                </button>
                <button
                  type="button"
                  onClick={() => setTargetMode('TARGETED')}
                  className={`h-10 sm:h-9 px-2.5 rounded border text-xs font-medium inline-flex items-center justify-center gap-1.5 transition-colors cursor-pointer ${
                    targetMode === 'TARGETED'
                      ? 'border-accent-primary bg-accent-primary/10 text-accent-primary font-semibold'
                      : 'border-border-subtle bg-bg-elevated text-text-secondary hover:text-text-primary'
                  }`}
                >
                  <UserCheck className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">Nhập / Chọn email</span>
                </button>
              </div>
            </div>

            {/* Direct Email Input + Autocomplete Picker */}
            {targetMode === 'TARGETED' && (
              <div ref={pickerRef} className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <label className="text-xs font-medium text-text-secondary">
                    Email người nhận <span className="text-status-negative">*</span>
                  </label>
                  {recipientEmails.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setRecipientEmails([])}
                      className="text-[11px] text-text-secondary hover:text-status-negative cursor-pointer"
                    >
                      Xóa tất cả ({recipientEmails.length})
                    </button>
                  )}
                </div>

                <div className="relative">
                  <div className="flex items-center gap-1.5">
                    <div className="relative flex-1 min-w-0">
                      <Search className="w-3.5 h-3.5 text-text-secondary absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                      <input
                        type="text"
                        value={emailInput}
                        onFocus={() => setSuggestOpen(true)}
                        onChange={(e) => {
                          setEmailInput(e.target.value);
                          setSuggestOpen(true);
                        }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ',') {
                            e.preventDefault();
                            handleAddTypedEmail();
                          } else if (e.key === 'Escape') {
                            setSuggestOpen(false);
                          }
                        }}
                        onPaste={(e) => {
                          const pasted = e.clipboardData?.getData('text') || '';
                          if (/[\s,;]/.test(pasted) && pasted.includes('@')) {
                            e.preventDefault();
                            const { invalid } = commitEmailsFromText(pasted);
                            setEmailInput(invalid.join(', '));
                          }
                        }}
                        placeholder="Gõ hoặc dán email (VD: demo@finpulse.local)..."
                        className="w-full h-10 sm:h-9 pl-8 pr-3 text-base sm:text-xs bg-bg-surface text-text-primary border border-border-subtle rounded transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={handleAddTypedEmail}
                      disabled={!emailInput.trim()}
                      className="h-10 sm:h-9 px-3 rounded border border-border-subtle bg-bg-elevated hover:bg-bg-surface text-xs font-medium text-text-primary inline-flex items-center gap-1 shrink-0 disabled:opacity-40 cursor-pointer"
                    >
                      <Plus className="w-3.5 h-3.5 text-accent-primary" />
                      <span>Thêm</span>
                    </button>
                  </div>

                  {/* Quick Suggestions Dropdown */}
                  {suggestOpen && filteredSuggestions.length > 0 && (
                    <div className="absolute left-0 right-0 z-30 mt-1 bg-bg-surface border border-border-subtle rounded-lg shadow-xl py-1 max-h-48 overflow-y-auto">
                      <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-text-secondary">
                        Gợi ý tài khoản đang hoạt động
                      </div>
                      {filteredSuggestions.map((u) => (
                        <button
                          key={u.user_id}
                          type="button"
                          onClick={() => {
                            const norm = u.email.toLowerCase();
                            setRecipientEmails((prev) =>
                              prev.includes(norm) ? prev : [...prev, norm]
                            );
                            setEmailInput('');
                            setSuggestOpen(false);
                          }}
                          className="w-full px-3 py-2 text-left hover:bg-bg-elevated flex items-center justify-between gap-2 text-xs transition-colors cursor-pointer"
                        >
                          <div className="min-w-0">
                            <div className="font-medium text-text-primary truncate">
                              {u.full_name}
                            </div>
                            <div className="text-[11px] text-text-secondary truncate">
                              {u.email}
                            </div>
                          </div>
                          <Plus className="w-3.5 h-3.5 text-accent-primary shrink-0" />
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {/* Selected Email Chips */}
                {recipientEmails.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-0.5">
                    {recipientEmails.map((mail) => (
                      <span
                        key={mail}
                        className="inline-flex items-center gap-1 pl-2.5 pr-1.5 py-1 rounded-full text-xs bg-accent-primary/10 text-accent-primary border border-accent-primary/25 max-w-full"
                      >
                        <span className="truncate">{mail}</span>
                        <button
                          type="button"
                          onClick={() => handleRemoveEmail(mail)}
                          aria-label={`Xóa ${mail}`}
                          className="p-0.5 rounded-full hover:bg-accent-primary/20 cursor-pointer shrink-0"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}

            <Input
              label="Tiêu đề"
              placeholder="Nhập tiêu đề"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />

            <div>
              <label className="text-xs font-medium text-text-secondary block mb-1.5">
                Nội dung <span className="text-status-negative">*</span>
              </label>
              <textarea
                rows={4}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Nhập nội dung thông báo"
                required
                className="w-full px-3 py-2 text-base sm:text-xs bg-bg-surface text-text-primary border border-border-subtle rounded transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20 resize-y"
              />
            </div>

            <div className="flex items-center justify-between gap-4 pt-1">
              <span className="text-xs font-medium text-text-primary">
                Gửi kèm qua email
              </span>
              <button
                type="button"
                role="switch"
                aria-checked={sendEmail}
                onClick={() => setSendEmail((v) => !v)}
                className={`relative inline-flex h-6 w-11 sm:h-5 sm:w-9 shrink-0 rounded-full transition-colors cursor-pointer ${
                  sendEmail ? 'bg-accent-primary' : 'bg-border-subtle'
                }`}
              >
                <span
                  className={`inline-block h-5 w-5 sm:h-4 sm:w-4 transform rounded-full bg-white shadow-xs transition-transform mt-0.5 ${
                    sendEmail ? 'translate-x-5 sm:translate-x-4' : 'translate-x-0.5'
                  }`}
                />
              </button>
            </div>

            <div className="pt-1">
              <Button
                type="submit"
                variant="primary"
                icon={Send}
                loading={sending}
              >
                {targetMode === 'TARGETED' ? 'Gửi thông báo đích danh' : 'Gửi thông báo'}
              </Button>
            </div>
          </form>
        </div>

        {/* History List */}
        <div className="lg:col-span-7 space-y-2.5">
          {loadingHistory ? (
            <ListSkeleton rows={4} card />
          ) : history.length === 0 ? (
            <div className="bg-bg-surface border border-border-subtle rounded-lg p-12 text-center text-xs text-text-secondary">
              <Bell className="w-8 h-8 text-text-secondary/40 mx-auto mb-2" />
              Chưa có thông báo nào được gửi.
            </div>
          ) : (
            history.slice((historyPage - 1) * HISTORY_PAGE_SIZE, historyPage * HISTORY_PAGE_SIZE).map((item) => {
              const targetedEmails = Array.isArray(item.recipient_emails)
                ? item.recipient_emails
                : [];
              const isTargeted = item.target_scope === 'TARGETED' || targetedEmails.length > 0;

              return (
                <div
                  key={item.broadcast_id}
                  className="p-4 rounded-lg border border-border-subtle bg-bg-surface flex items-start gap-3.5"
                >
                  <div className="p-2 rounded-lg bg-bg-elevated text-text-secondary shrink-0">
                    <Bell className="w-4 h-4" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <h3 className="text-xs font-semibold text-text-primary truncate">
                        {item.title}
                      </h3>
                      {isTargeted && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-accent-primary/10 text-accent-primary font-medium shrink-0">
                          Đích danh
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-text-secondary mt-1 whitespace-pre-line">
                      {item.content}
                    </p>
                    {targetedEmails.length > 0 && (
                      <div className="text-[11px] text-text-secondary mt-1 truncate">
                        Người nhận: <span className="font-medium text-text-primary">{targetedEmails.join(', ')}</span>
                      </div>
                    )}
                    <div className="text-[11px] text-text-secondary/70 mt-1.5">
                      {formatDate(item.created_at, true)} &bull; {item.recipient_count} người nhận
                      {item.send_email ? ' · Kèm email' : ''}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setRecallTarget(item)}
                    className="p-2 sm:p-1.5 rounded text-text-secondary hover:text-status-negative hover:bg-status-negative/10 transition-colors cursor-pointer shrink-0"
                    title="Thu hồi thông báo"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>

      <ConfirmModal
        isOpen={Boolean(recallTarget)}
        onClose={() => setRecallTarget(null)}
        onConfirm={confirmRecall}
        title="Thu hồi thông báo"
        message={`Thu hồi thông báo "${recallTarget?.title || ''}" khỏi hộp thư của toàn bộ người nhận?`}
        confirmLabel="Thu hồi"
        loading={recalling}
      />
    </div>
  );
};

export default AdminBroadcast;
