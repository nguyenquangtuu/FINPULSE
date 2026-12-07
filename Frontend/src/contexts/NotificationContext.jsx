import React, { createContext, useContext, useEffect, useState, useRef, useCallback } from 'react';
import { useAuth } from './AuthContext';
import api from '../services/api';

const NotificationContext = createContext();

export const NotificationProvider = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(false);
  const [toastAlert, setToastAlert] = useState(null);
  const [browserPermission, setBrowserPermission] = useState('default');
  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const heartbeatTimerRef = useRef(null);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  useEffect(() => {
    if ('Notification' in window) {
      setBrowserPermission(Notification.permission);
    }
  }, []);

  const requestBrowserPermission = async () => {
    if ('Notification' in window) {
      const perm = await Notification.requestPermission();
      setBrowserPermission(perm);
      return perm;
    }
    return 'denied';
  };

  const showBrowserNotification = (title, body) => {
    if ('Notification' in window && Notification.permission === 'granted') {
      try {
        new Notification(title, {
          body,
          icon: '/favicon.svg',
        });
      } catch (e) {
        console.error('Failed to display native notification:', e);
      }
    }
  };

  const loadNotifications = useCallback(async () => {
    if (!isAuthenticated) return;
    setLoading(true);
    try {
      const res = await api.get('/api/notifications');
      const list = res.data || [];
      setNotifications(list);
    } catch (err) {
      console.error('Failed to load notifications:', err);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  // Connect WebSocket using short-lived 30s WS ticket + 30s ping/pong heartbeat
  useEffect(() => {
    const clearTimers = () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (heartbeatTimerRef.current) {
        clearInterval(heartbeatTimerRef.current);
        heartbeatTimerRef.current = null;
      }
    };

    if (!isAuthenticated) {
      clearTimers();
      if (wsRef.current) wsRef.current.close();
      return undefined;
    }

    let cancelled = false;
    let attempt = 0;

    const connectWs = async () => {
      if (cancelled) return;
      const accessToken = localStorage.getItem('finpulse_access_token');
      if (!accessToken) return;

      let queryParam = '';
      try {
        const ticketRes = await api.post('/api/auth/ws-ticket');
        const ticket = ticketRes?.data?.ticket;
        if (ticket) {
          queryParam = `ticket=${encodeURIComponent(ticket)}`;
        }
      } catch {
        // Fallback if ws-ticket endpoint is momentarily unreachable
      }
      if (cancelled) return;
      if (!queryParam) {
        const freshTok = localStorage.getItem('finpulse_access_token');
        if (!freshTok) return;
        queryParam = `token=${encodeURIComponent(freshTok)}`;
      }

      const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const wsBase = import.meta.env.VITE_WS_URL || `${wsProtocol}//${window.location.host}`;
      const ws = new WebSocket(`${wsBase}/ws?${queryParam}`);
      wsRef.current = ws;

      ws.onopen = () => {
        attempt = 0;
        if (heartbeatTimerRef.current) clearInterval(heartbeatTimerRef.current);
        heartbeatTimerRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 30000);
      };

      ws.onmessage = (event) => {
        try {
          if (event.data === 'pong') return;
          const data = JSON.parse(event.data);
          if (
            data.event === 'BUDGET_ALERT' ||
            data.event === 'DAILY_REMINDER' ||
            data.event === 'SYSTEM_BROADCAST' ||
            data.event === 'NEW_NOTIFICATION'
          ) {
            const notif = data.notification;
            if (!notif) return;
            setNotifications((prev) => {
              if (prev.some((n) => n.notification_id === notif.notification_id)) return prev;
              return [notif, ...prev];
            });

            setToastAlert({
              title: notif.title,
              content: notif.content,
              type: notif.type,
            });

            showBrowserNotification(notif.title, notif.content);
          }
        } catch (err) {
          console.error('WS parse error:', err);
        }
      };

      ws.onclose = (closeEvt) => {
        if (heartbeatTimerRef.current) {
          clearInterval(heartbeatTimerRef.current);
          heartbeatTimerRef.current = null;
        }
        if (cancelled) return;
        if (!localStorage.getItem('finpulse_access_token')) return;
        if (closeEvt?.code === 1008) {
          api.get('/api/auth/me').catch(() => {});
        }
        const delay = Math.min(30000, 3000 * Math.pow(2, attempt));
        attempt += 1;
        reconnectTimerRef.current = setTimeout(connectWs, delay);
      };
    };

    connectWs();

    return () => {
      cancelled = true;
      clearTimers();
      if (wsRef.current) wsRef.current.close();
    };
  }, [isAuthenticated]);

  const markAsRead = async (id) => {
    try {
      await api.put(`/api/notifications/${id}/read`);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === id ? { ...n, is_read: true } : n))
      );
    } catch (err) {
      console.error(err);
    }
  };

  const markAllAsRead = async () => {
    try {
      await api.put('/api/notifications/read-all');
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch (err) {
      console.error(err);
    }
  };

  const deleteNotification = async (id) => {
    try {
      await api.delete(`/api/notifications/${id}`);
      setNotifications((prev) => prev.filter((n) => n.notification_id !== id));
    } catch (err) {
      console.error(err);
    }
  };

  const showToast = useCallback((title, content = '', type = 'SUCCESS') => {
    setToastAlert({ title, content, type });
  }, []);

  return (
    <NotificationContext.Provider
      value={{
        notifications,
        loading,
        unreadCount,
        toastAlert,
        setToastAlert,
        showToast,
        browserPermission,
        requestBrowserPermission,
        markAsRead,
        markAllAsRead,
        deleteNotification,
        refreshNotifications: loadNotifications,
      }}
    >
      {children}
    </NotificationContext.Provider>
  );
};

export const useNotifications = () => useContext(NotificationContext);
