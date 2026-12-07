import React, { useEffect } from 'react';
import { Bell, AlertTriangle, CheckCircle2, AlertCircle, X } from 'lucide-react';
import { useNotifications } from '../../contexts/NotificationContext';

export const ToastAlert = () => {
  const { toastAlert, setToastAlert } = useNotifications();

  useEffect(() => {
    if (toastAlert) {
      const duration = toastAlert.type === 'BUDGET_WARNING' ? 6000 : 3500;
      const timer = setTimeout(() => {
        setToastAlert(null);
      }, duration);
      return () => clearTimeout(timer);
    }
  }, [toastAlert, setToastAlert]);

  if (!toastAlert) return null;

  const type = toastAlert.type || 'INFO';
  const isWarning = type === 'BUDGET_WARNING' || type === 'WARNING';
  const isSuccess = type === 'SUCCESS';
  const isError = type === 'ERROR';

  const iconStyle = isError
    ? 'bg-status-negative/15 text-status-negative'
    : isWarning
    ? 'bg-status-warning/15 text-status-warning'
    : isSuccess
    ? 'bg-status-positive/15 text-status-positive'
    : 'bg-accent-primary/15 text-accent-primary';

  const Icon = isError
    ? AlertCircle
    : isWarning
    ? AlertTriangle
    : isSuccess
    ? CheckCircle2
    : Bell;

  return (
    <div className="fixed bottom-[calc(4.75rem+env(safe-area-inset-bottom))] md:bottom-5 right-4 sm:right-5 z-[90] w-[calc(100%-2rem)] max-w-sm bg-bg-surface border border-border-subtle rounded-lg shadow-lg p-3.5 sm:p-4 animate-in">
      <div className={`flex ${toastAlert.content ? 'items-start' : 'items-center'} gap-3`}>
        <div className={`p-2 rounded-sm shrink-0 ${iconStyle}`}>
          <Icon className="w-5 h-5" />
        </div>

        <div className="flex-1 min-w-0">
          <h4 className="text-sm font-semibold text-text-primary truncate">
            {toastAlert.title}
          </h4>
          {toastAlert.content && (
            <p className="text-xs text-text-secondary mt-0.5 line-clamp-2">
              {toastAlert.content}
            </p>
          )}
        </div>

        <button
          type="button"
          aria-label="Đóng thông báo"
          onClick={() => setToastAlert(null)}
          className="text-text-secondary hover:text-text-primary p-1.5 -mr-1 rounded-sm hover:bg-bg-elevated cursor-pointer shrink-0"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
