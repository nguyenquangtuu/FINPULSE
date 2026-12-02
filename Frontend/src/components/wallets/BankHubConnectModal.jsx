import React, { useState, useEffect } from 'react';
import {
  Building2,
  ExternalLink,
  RefreshCw,
  AlertCircle,
  ShieldCheck,
  CheckCircle2,
} from 'lucide-react';
import api from '../../services/api';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Select } from '../common/Select';

export const BankHubConnectModal = ({
  isOpen,
  onClose,
  onSuccess,
  manualBankWallets = [],
  initialMode = null, // { purpose, connectionId, title }
}) => {
  const [targetWalletId, setTargetWalletId] = useState('');
  const [loadingLink, setLoadingLink] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [session, setSession] = useState(null);
  const [initialConnSnapshot, setInitialConnSnapshot] = useState('');
  const [error, setError] = useState('');
  const [completedMsg, setCompletedMsg] = useState('');

  const purpose = initialMode?.purpose || 'LINK_BANK_ACCOUNT';
  const connectionId = initialMode?.connectionId || null;
  const archiveWalletIdAfter = initialMode?.archiveWalletIdAfter || null;

  useEffect(() => {
    if (!isOpen) {
      setSession(null);
      setInitialConnSnapshot('');
      setError('');
      setCompletedMsg('');
      setTargetWalletId('');
      return;
    }
    if (purpose !== 'LINK_BANK_ACCOUNT') {
      startSession();
    }
  }, [isOpen, purpose, connectionId]);

  // Auto-poll SePay Bank Hub connections while Hosted Link is open
  useEffect(() => {
    if (!isOpen || !session) return;
    const timer = setInterval(async () => {
      try {
        const res = await api.post('/api/bankhub/connections/refresh');
        const list = res.data || [];
        const snapshot = JSON.stringify(
          list.map((c) => `${c.bank_account_xid}:${c.status}`).sort()
        );
        if (initialConnSnapshot && snapshot !== initialConnSnapshot) {
          setCompletedMsg('Đã đồng bộ trạng thái tài khoản với SePay Bank Hub!');
          if (archiveWalletIdAfter) {
            await api.delete(`/api/finance/wallets/${archiveWalletIdAfter}`);
          }
          await onSuccess?.();
          onClose?.();
        }
      } catch {
        // Silent background check while user interacts with Hosted Link
      }
    }, 3500);
    return () => clearInterval(timer);
  }, [isOpen, session, initialConnSnapshot]);

  useEffect(() => {
    if (!isOpen) return;
    const handleMessage = async (event) => {
      if (event?.data?.type === 'SEPAY_BANKHUB_LINKED') {
        setCompletedMsg('Đã nhận xác nhận liên kết từ SePay Bank Hub!');
        setSession(null);
        await handleRefreshConnections(true);
      } else if (event?.data?.type === 'SEPAY_BANKHUB_CANCELLED') {
        setSession(null);
      }
    };
    window.addEventListener('message', handleMessage);
    return () => window.removeEventListener('message', handleMessage);
  }, [isOpen]);

  const startSession = async () => {
    setLoadingLink(true);
    setError('');
    setCompletedMsg('');
    try {
      try {
        const cur = await api.get('/api/bankhub/connections');
        const curList = cur.data || [];
        setInitialConnSnapshot(
          JSON.stringify(curList.map((c) => `${c.bank_account_xid}:${c.status}`).sort())
        );
      } catch {
        setInitialConnSnapshot('[]');
      }
      const res = await api.post('/api/bankhub/link-token', {
        purpose,
        target_wallet_id: targetWalletId || null,
        connection_id: connectionId,
        redirect_uri: `${window.location.origin}/wallets?sepay=callback`,
      });
      setSession(res.data);
    } catch (err) {
      setError(err.message || 'Không thể khởi tạo phiên kết nối SePay Bank Hub');
    } finally {
      setLoadingLink(false);
    }
  };

  const handleRefreshConnections = async (autoClose = false) => {
    setRefreshing(true);
    setError('');
    try {
      const res = await api.post('/api/bankhub/connections/refresh');
      if (archiveWalletIdAfter) {
        const list = res.data || [];
        const targetConn = list.find((c) => c.connection_id === connectionId);
        if (!targetConn || targetConn.status !== 'CONNECTED') {
          await api.delete(`/api/finance/wallets/${archiveWalletIdAfter}`);
        }
      }
      await onSuccess?.();
      if (autoClose) {
        onClose?.();
      }
    } catch (err) {
      setError(err.message || 'Không thể kiểm tra trạng thái liên kết');
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={initialMode?.title || 'Kết nối Ngân hàng qua SePay Bank Hub'}
      maxWidth={session ? 'max-w-4xl' : 'max-w-lg'}
      bodyClassName={session ? 'sm:p-4' : ''}
    >
      <div className="space-y-4">
        {error && (
          <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {completedMsg && (
          <div className="p-3 rounded bg-status-positive/10 border border-status-positive/30 text-xs text-status-positive flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{completedMsg}</span>
          </div>
        )}

        {!session ? (
          <div className="space-y-4">
            <div className="p-3.5 rounded-md bg-bg-elevated border border-border-subtle flex items-start gap-3">
              <div className="w-9 h-9 rounded bg-accent-primary/10 text-accent-primary flex items-center justify-center shrink-0">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div className="text-xs space-y-1">
                <p className="font-semibold text-text-primary">
                  Kết nối chính thức qua SePay Bank Hub
                </p>
                <p className="text-text-secondary leading-relaxed">
                  Hệ thống sẽ khởi tạo phiên Hosted Link từ SePay để bạn đăng nhập và ủy quyền tài khoản ngân hàng. Mọi biến động số dư sẽ tự động đồng bộ về ví FINPULSE.
                </p>
              </div>
            </div>

            {purpose === 'LINK_BANK_ACCOUNT' && manualBankWallets.length > 0 && (
              <div>
                <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                  Tùy chọn gắn vào ví trong FINPULSE
                </label>
                <Select
                  value={targetWalletId}
                  onChange={(e) => setTargetWalletId(e.target.value)}
                  options={[
                    { value: '', label: 'Tự động tạo ví ngân hàng mới sau khi liên kết' },
                    ...manualBankWallets.map((w) => ({
                      value: w.wallet_id,
                      label: `Gắn vào ví có sẵn: ${w.name}`,
                    })),
                  ]}
                />
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
              <Button type="button" variant="secondary" onClick={onClose}>
                Đóng
              </Button>
              <Button
                type="button"
                variant="primary"
                icon={Building2}
                loading={loadingLink}
                onClick={startSession}
              >
                Mở SePay Bank Hub Hosted Link
              </Button>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs text-text-secondary bg-bg-elevated px-3 py-2 rounded border border-border-subtle">
              <span>
                Môi trường: <strong className="text-text-primary">{session.mode}</strong>
              </span>
              <a
                href={session.hosted_link_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-accent-primary hover:underline font-medium"
              >
                Mở trong tab mới <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>

            <div className="border border-border-subtle rounded-md overflow-hidden bg-white">
              <iframe
                title="SePay Bank Hub Hosted Link"
                src={session.hosted_link_url}
                className="w-full h-[64vh] min-h-[540px] max-h-[700px] border-0 block"
              />
            </div>

            <div className="flex items-center justify-between gap-2 pt-2 border-t border-border-subtle">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                icon={RefreshCw}
                loading={refreshing}
                onClick={() => handleRefreshConnections(true)}
              >
                Đã xong? Kiểm tra & Đồng bộ
              </Button>
              <Button type="button" variant="secondary" size="sm" onClick={onClose}>
                Đóng
              </Button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
};
