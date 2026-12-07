import React, { useState, useEffect } from 'react';
import { Bell, Send, Trash2 } from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatDate } from '../../utils/formatters';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { ConfirmModal } from '../../components/common/ConfirmModal';
import { ListSkeleton } from '../../components/common/Skeleton';

export const AdminBroadcast = () => {
  const { showToast } = useNotifications();
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [sendEmail, setSendEmail] = useState(false);
  const [sending, setSending] = useState(false);

  const [history, setHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [recallTarget, setRecallTarget] = useState(null);
  const [recalling, setRecalling] = useState(false);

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

  const handleBroadcast = async (e) => {
    e.preventDefault();
    if (!title.trim() || !content.trim()) {
      showToast('Vui lòng nhập tiêu đề và nội dung', '', 'ERROR');
      return;
    }
    setSending(true);
    try {
      const res = await api.post('/api/notifications/admin/broadcast', {
        title: title.trim(),
        content: content.trim(),
        send_email: sendEmail,
      });
      const count = res.data?.recipient_count ?? 0;
      showToast('Đã gửi thông báo', `Đã gửi tới ${count} người dùng.`);
      setTitle('');
      setContent('');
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
          Gửi thông báo tới người dùng và quản lý lịch sử đã gửi.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Compose Form */}
        <div className="lg:col-span-5 bg-bg-surface border border-border-subtle rounded-lg p-5">
          <h2 className="text-sm font-semibold text-text-primary mb-4">
            Gửi thông báo mới
          </h2>

          <form onSubmit={handleBroadcast} className="space-y-4">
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
                Gửi thông báo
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
            history.map((item) => (
              <div
                key={item.broadcast_id}
                className="p-4 rounded-lg border border-border-subtle bg-bg-surface flex items-start gap-3.5"
              >
                <div className="p-2 rounded-lg bg-bg-elevated text-text-secondary shrink-0">
                  <Bell className="w-4 h-4" />
                </div>
                <div className="flex-1 min-w-0">
                  <h3 className="text-xs font-semibold text-text-primary truncate">
                    {item.title}
                  </h3>
                  <p className="text-xs text-text-secondary mt-1 whitespace-pre-line">
                    {item.content}
                  </p>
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
            ))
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
