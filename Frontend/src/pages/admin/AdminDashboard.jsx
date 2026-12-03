import React, { useEffect, useState } from 'react';
import { Activity, RefreshCw } from 'lucide-react';
import api from '../../services/api';

export const AdminDashboard = () => {
  const [monitoringStatus, setMonitoringStatus] = useState('checking');
  const [monitoringError, setMonitoringError] = useState('');
  const [retryCount, setRetryCount] = useState(0);
  const apiBaseUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000';

  useEffect(() => {
    let active = true;
    const checkMonitoring = async () => {
      if (active) {
        setMonitoringStatus('checking');
        setMonitoringError('');
      }

      try {
        await api.post('/api/admin/monitoring/session', {}, { withCredentials: true });
        await api.get('/monitoring/api/health', {
          withCredentials: true,
          timeout: 5000,
        });
        if (active) {
          setMonitoringStatus('ready');
        }
      } catch {
        if (active) {
          setMonitoringStatus('unavailable');
          setMonitoringError('Dịch vụ Grafana chưa khởi chạy hoặc hiện không phản hồi.');
        }
      }
    };

    checkMonitoring();
    const refreshTimer = window.setInterval(checkMonitoring, 4 * 60 * 1000);
    return () => {
      active = false;
      window.clearInterval(refreshTimer);
    };
  }, [retryCount]);

  return (
    <div className="w-full">
      <section className="overflow-hidden bg-bg-surface">
        {monitoringStatus === 'ready' ? (
          <iframe
            title="FINPULSE Service Overview"
            src={`${apiBaseUrl}/monitoring/d/finpulse-overview/finpulse-service-overview?orgId=1&from=now-1h&to=now&refresh=15s`}
            className="block h-screen supports-[height:100dvh]:h-dvh w-full bg-white"
          />
        ) : monitoringStatus === 'checking' ? (
          <div className="flex min-h-[280px] flex-col items-center justify-center gap-3 px-6 text-center">
            <RefreshCw className="h-6 w-6 animate-spin text-accent-primary" />
            <p className="text-sm text-text-secondary">Đang kết nối dashboard giám sát…</p>
          </div>
        ) : (
          <div className="flex min-h-[280px] flex-col items-center justify-center px-6 py-10 text-center">
            <div className="mb-4 rounded-full bg-bg-elevated p-3 text-text-secondary">
              <Activity className="h-6 w-6" />
            </div>
            <h3 className="text-base font-semibold">Dashboard chưa khả dụng</h3>
            <p role="status" className="mt-2 max-w-md text-sm leading-6 text-text-secondary">
              {monitoringError} Các chức năng quản trị khác vẫn hoạt động bình thường.
            </p>
            <button
              type="button"
              onClick={() => setRetryCount((count) => count + 1)}
              className="mt-5 inline-flex items-center gap-2 rounded-lg border border-border-subtle bg-bg-surface px-4 py-2 text-sm font-medium text-text-primary transition-colors hover:bg-bg-elevated"
            >
              <RefreshCw className="h-4 w-4" />
              Thử kết nối lại
            </button>
          </div>
        )}
      </section>
    </div>
  );
};
