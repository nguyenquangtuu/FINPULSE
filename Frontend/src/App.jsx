import React, { lazy } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { ProtectedRoute, UserRoute, AdminRoute } from './components/layout/ProtectedRoute';

import { Login } from './pages/auth/Login';

const Dashboard = lazy(() => import('./pages/dashboard/Dashboard').then((m) => ({ default: m.Dashboard })));
const Transactions = lazy(() => import('./pages/transactions/Transactions').then((m) => ({ default: m.Transactions })));

const Budgets = lazy(() => import('./pages/budgets/Budgets').then((m) => ({ default: m.Budgets })));
const Categories = lazy(() => import('./pages/categories/Categories').then((m) => ({ default: m.Categories })));
const RecurringTransactions = lazy(() => import('./pages/recurring/RecurringTransactions').then((m) => ({ default: m.RecurringTransactions })));
const AnalyticsReports = lazy(() => import('./pages/analytics/AnalyticsReports').then((m) => ({ default: m.AnalyticsReports })));
const Wallets = lazy(() => import('./pages/wallets/Wallets').then((m) => ({ default: m.Wallets })));
const Integrations = lazy(() => import('./pages/integrations/Integrations').then((m) => ({ default: m.Integrations })));
const ConnectedAppDetail = lazy(() => import('./pages/integrations/ConnectedAppDetail').then((m) => ({ default: m.ConnectedAppDetail })));
const NotificationCenter = lazy(() => import('./pages/notifications/NotificationCenter').then((m) => ({ default: m.NotificationCenter })));
const Settings = lazy(() => import('./pages/settings/Settings').then((m) => ({ default: m.Settings })));

const AdminOverview = lazy(() => import('./pages/admin/AdminOverview').then((m) => ({ default: m.AdminOverview })));
const AdminUsers = lazy(() => import('./pages/admin/AdminUsers').then((m) => ({ default: m.AdminUsers })));
const AdminUserDetail = lazy(() => import('./pages/admin/AdminUserDetail').then((m) => ({ default: m.AdminUserDetail })));
const AdminCategories = lazy(() => import('./pages/admin/AdminCategories').then((m) => ({ default: m.AdminCategories })));
const AdminIntegrations = lazy(() => import('./pages/admin/AdminIntegrations').then((m) => ({ default: m.AdminIntegrations })));
const AdminBroadcast = lazy(() => import('./pages/admin/AdminBroadcast').then((m) => ({ default: m.AdminBroadcast })));
const AdminAuditLogs = lazy(() => import('./pages/admin/AdminAuditLogs').then((m) => ({ default: m.AdminAuditLogs })));

// Mọi vai trò (kể cả ADMIN) mặc định về trang cá nhân "/"; Admin vào cổng quản trị qua nút "Chuyển sang Admin".
const RoleFallbackRedirect = () => <Navigate to="/" replace />;

export const App = () => {
  return (
    <Routes>
      {/* Public Route */}
      <Route path="/login" element={<Login />} />

      {/* Protected Application Routes */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          {/* Regular USER Personal Finance Workspace */}
          <Route element={<UserRoute />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/transactions" element={<Transactions />} />
            <Route path="/budgets" element={<Budgets />} />
            <Route path="/categories" element={<Categories />} />
            <Route path="/recurring" element={<RecurringTransactions />} />
            <Route path="/wallets" element={<Wallets />} />
            <Route path="/integrations" element={<Integrations />} />
            <Route path="/integrations/connections/:connectionId" element={<ConnectedAppDetail />} />
            <Route path="/integrations/:appId" element={<ConnectedAppDetail />} />
            <Route path="/analytics" element={<AnalyticsReports />} />
            <Route path="/notifications" element={<NotificationCenter />} />
            <Route path="/settings" element={<Settings />} />
          </Route>

          {/* Dedicated ADMIN Platform Portal */}
          <Route element={<AdminRoute />}>
            <Route path="/admin" element={<AdminOverview />} />
            <Route path="/admin/users" element={<AdminUsers />} />
            <Route path="/admin/users/:userId" element={<AdminUserDetail />} />
            <Route path="/admin/categories" element={<AdminCategories />} />
            <Route path="/admin/integrations" element={<AdminIntegrations />} />
            <Route path="/admin/broadcast" element={<AdminBroadcast />} />
            <Route path="/admin/audit" element={<AdminAuditLogs />} />
            <Route path="/admin/settings" element={<Settings />} />
          </Route>
        </Route>
      </Route>

      {/* Fallback */}
      <Route path="*" element={<RoleFallbackRedirect />} />
    </Routes>
  );
};

export default App;
