import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { AdminRoute } from './components/layout/AdminRoute';
import { AdminShell } from './components/layout/AdminShell';
import { ProtectedRoute } from './components/layout/ProtectedRoute';

import { Login } from './pages/auth/Login';
import { AdminDashboard } from './pages/admin/AdminDashboard';
import { Dashboard } from './pages/dashboard/Dashboard';
import { Transactions } from './pages/transactions/Transactions';
import { Budgets } from './pages/budgets/Budgets';
import { Categories } from './pages/categories/Categories';
import { RecurringTransactions } from './pages/recurring/RecurringTransactions';
import { AnalyticsReports } from './pages/analytics/AnalyticsReports';
import { Wallets } from './pages/wallets/Wallets';
import { NotificationCenter } from './pages/notifications/NotificationCenter';
import { Settings } from './pages/settings/Settings';
import { NotFound } from './pages/NotFound';

export const App = () => {
  return (
    <Routes>
      {/* Public Route */}
      <Route path="/login" element={<Login />} />
      <Route path="/not-found" element={<NotFound />} />

      {/* Protected Application Routes */}
      <Route element={<ProtectedRoute />}>
        <Route path="/admin" element={<AdminRoute />}>
          <Route element={<AdminShell />}>
            <Route index element={<AdminDashboard />} />
          </Route>
        </Route>

        <Route element={<AppShell />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/transactions" element={<Transactions />} />
          <Route path="/budgets" element={<Budgets />} />
          <Route path="/categories" element={<Categories />} />
          <Route path="/recurring" element={<RecurringTransactions />} />
          <Route path="/wallets" element={<Wallets />} />
          <Route path="/analytics" element={<AnalyticsReports />} />
          <Route path="/notifications" element={<NotificationCenter />} />
          <Route path="/settings" element={<Settings />} />
        </Route>
      </Route>

      {/* Fallback */}
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
};

export default App;
