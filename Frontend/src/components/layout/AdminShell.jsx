import React from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { getDocumentTitle } from './navConfig';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';

export const AdminShell = () => {
  const location = useLocation();
  useDocumentTitle(getDocumentTitle(location.pathname));

  return (
    <div className="min-h-screen bg-bg-main text-text-primary">
      <main className="w-full p-0">
        <Outlet />
      </main>
    </div>
  );
};
