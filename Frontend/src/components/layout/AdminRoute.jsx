import React, { useEffect, useState } from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import api from '../../services/api';

export const AdminRoute = () => {
  const { isAuthenticated, loading } = useAuth();
  const [accessState, setAccessState] = useState('checking');

  useEffect(() => {
    if (loading || !isAuthenticated) return undefined;

    let active = true;
    setAccessState('checking');

    api.get('/api/admin/access')
      .then(() => {
        if (active) setAccessState('allowed');
      })
      .catch(() => {
        if (active) setAccessState('denied');
      });

    return () => {
      active = false;
    };
  }, [isAuthenticated, loading]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-bg-main text-text-secondary">
        <Loader2 className="w-8 h-8 animate-spin text-accent-primary" aria-label="Đang tải" />
      </div>
    );
  }

  if (!isAuthenticated) return <Navigate to="/login" replace />;

  if (accessState === 'checking') {
    return (
      <div className="min-h-screen flex items-center justify-center bg-bg-main text-text-secondary">
        <Loader2 className="w-8 h-8 animate-spin text-accent-primary" aria-label="Đang tải" />
      </div>
    );
  }

  if (accessState === 'denied') return <Navigate to="/not-found" replace />;

  return <Outlet />;
};
