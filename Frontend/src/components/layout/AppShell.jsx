import React, { Suspense } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { TopNav } from './TopNav';
import { MobileBottomNav } from './MobileBottomNav';
import { ToastAlert } from '../common/ToastAlert';
import { PageSkeleton } from '../common/Skeleton';
import { getDocumentTitle } from './navConfig';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';

export const AppShell = () => {
  const location = useLocation();
  useDocumentTitle(getDocumentTitle(location.pathname));

  return (
    <div className="flex h-screen supports-[height:100dvh]:h-dvh w-full overflow-hidden bg-bg-main text-text-primary">
      {/* Desktop Sidebar (Fixed 240px) */}
      <div className="hidden md:block">
        <Sidebar />
      </div>

      {/* Main Content Viewport */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <TopNav />
        <main className="flex-1 overflow-y-auto px-3.5 pt-4 pb-[calc(5.25rem+env(safe-area-inset-bottom))] sm:p-6 sm:pb-[calc(5.5rem+env(safe-area-inset-bottom))] md:p-6 lg:p-8 md:pb-8">
          <div className="w-full max-w-7xl mx-auto">
            <Suspense fallback={<PageSkeleton />}>
              <Outlet />
            </Suspense>
          </div>
        </main>
      </div>

      {/* Mobile Bottom Footer Navigation */}
      <MobileBottomNav />

      {/* Real-time Toast Notifications */}
      <ToastAlert />
    </div>
  );
};
