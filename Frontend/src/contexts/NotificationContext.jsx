import React, { createContext, useContext, useEffect, useState, useRef, useCallback } from 'react';
import { useAuth } from './AuthContext';
import api from '../services/api';

const NotificationContext = createContext();

export const NotificationProvider = ({ children }) => {
  const { user, isAuthenticated } = useAuth();
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(false);
  const [toastAlert, setToastAlert] = useState(null);
  const [browserPermission, setBrowserPermission] = useState('default');
  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);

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

  // Fetch initial notifications
  const loadNotifications = async () => {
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
  };

  useEffect(() => {
    loadNotifications();
  }, [isAuthenticated]);

  // Connect WebSocket with automatic reconnect
  useEffect(() => {
    if (!isAuthenticated) {
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) wsRef.current.close();
      return;
    }

    let cancelled = false;
    let attempt = 0;

    const connectWs = () => {
      if (cancelled) return;
      const token = localStorage.getItem('finpulse_access_token');
      if (!token) return;

      const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const wsBase = import.meta.env.VITE_WS_URL || `${wsProtocol}//${window.location.host}`;
      const ws = new WebSocket(`${wsBase}/ws?token=${token}`);
      wsRef.current = ws;

      ws.onopen = () => {
        attempt = 0;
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
        if (cancelled) return;
        // Policy violation (1008) means token expired/revoked or account locked — stop hammering if logged out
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
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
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
