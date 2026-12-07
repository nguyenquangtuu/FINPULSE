import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Wallet,
  AlertTriangle,
  ArrowUpRight,
  ArrowDownLeft,
  ArrowLeftRight,
  PieChart as PieChartIcon,
  Plus,
  ArrowRight,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import api from '../../services/api';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { useNotifications } from '../../contexts/NotificationContext';
import { Button } from '../../components/common/Button';
import { Select } from '../../components/common/Select';
import { DateRangePicker } from '../../components/common/DateRangePicker';
import { Badge } from '../../components/common/Badge';
import { Skeleton, ListSkeleton } from '../../components/common/Skeleton';
import { TransactionModal } from '../transactions/TransactionModal';

export const Dashboard = () => {
  const { user } = useAuth();
  const { showToast } = useNotifications();
  const [loading, setLoading] = useState(true);
  const [txModalOpen, setTxModalOpen] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);
  const [summary, setSummary] = useState({
    total_income: 0,
    total_expense: 0,
    net_cashflow: 0,
    savings_rate: 0,
  });
  const [recentTransactions, setRecentTransactions] = useState([]);
  const [budgets, setBudgets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [breakdown, setBreakdown] = useState([]);
  const [trends, setTrends] = useState([]);
  const [wallets, setWallets] = useState([]);
  const [netWorth, setNetWorth] = useState(0);
  const [alertThreshold, setAlertThreshold] = useState(80);
  const [period, setPeriod] = useState('THIS_MONTH'); // 'THIS_MONTH' | 'LAST_MONTH' | 'LAST_3_MONTHS' | 'THIS_YEAR' | 'ALL' | 'CUSTOM'
  const [customFrom, setCustomFrom] = useState('');
  const [customTo, setCustomTo] = useState('');

  const getDateRange = (p) => {
    const toLocalYMD = (d) =>
      `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    const now = new Date();
    if (p === 'THIS_MONTH') {
      return {
        from_date: `${toLocalYMD(new Date(now.getFullYear(), now.getMonth(), 1))}T00:00:00`,
        to_date: `${toLocalYMD(new Date(now.getFullYear(), now.getMonth() + 1, 0))}T23:59:59`,
      };
    }
    if (p === 'LAST_MONTH') {
      return {
        from_date: `${toLocalYMD(new Date(now.getFullYear(), now.getMonth() - 1, 1))}T00:00:00`,
        to_date: `${toLocalYMD(new Date(now.getFullYear(), now.getMonth(), 0))}T23:59:59`,
      };
    }
    if (p === 'LAST_3_MONTHS') {
      return {
        from_date: `${toLocalYMD(new Date(now.getFullYear(), now.getMonth() - 2, 1))}T00:00:00`,
        to_date: `${toLocalYMD(new Date(now.getFullYear(), now.getMonth() + 1, 0))}T23:59:59`,
      };
    }
    if (p === 'THIS_YEAR') {
      return {
        from_date: `${now.getFullYear()}-01-01T00:00:00`,
        to_date: `${now.getFullYear()}-12-31T23:59:59`,
      };
    }
    if (p === 'CUSTOM') {
      const range = {};
      if (customFrom) range.from_date = `${customFrom}T00:00:00`;
      if (customTo) range.to_date = `${customTo}T23:59:59`;
      return range;
    }
    return {};
  };

  useEffect(() => {
    if (period === 'CUSTOM' && customFrom && !customTo) return;
    const controller = new AbortController();

    const fetchDashboardData = async () => {
      setLoading(true);
      try {
        const params = getDateRange(period);
        const results = await Promise.allSettled([
          api.get('/api/analytics/overview', { params, signal: controller.signal }),
          api.get('/api/finance/transactions', { params: { limit: 6, ...params }, signal: controller.signal }),
          api.get('/api/finance/budgets', { signal: controller.signal }),
          api.get('/api/finance/wallets', { signal: controller.signal }),
          api.get('/api/categories?format=flat', { signal: controller.signal }),
          api.get('/api/notifications/preferences', { signal: controller.signal }),
        ]);
        if (controller.signal.aborted) return;

        const [analyticsRes, transRes, budgetRes, walletRes, catRes, prefRes] = results;

        if (analyticsRes.status === 'fulfilled') {
          const aData = analyticsRes.value.data || {};
          if (aData.cashflow) setSummary(aData.cashflow);
          setBreakdown(aData.breakdown || []);
          setTrends(aData.trends || []);
        }
        if (transRes.status === 'fulfilled') setRecentTransactions(transRes.value.data.items || []);
        if (budgetRes.status === 'fulfilled') setBudgets(budgetRes.value.data || []);
        if (catRes.status === 'fulfilled') setCategories(catRes.value.data || []);
        if (prefRes.status === 'fulfilled' && typeof prefRes.value?.data?.alert_threshold === 'number') {
          setAlertThreshold(prefRes.value.data.alert_threshold);
        }
        if (walletRes.status === 'fulfilled') {
          const wData = walletRes.value.data || {};
          setWallets(wData.wallets || []);
          setNetWorth(wData.total_balance || 0);
        }

        const realFailures = results.filter(
          (r) => r.status === 'rejected' && r.reason?.code !== 'ERR_CANCELED' && r.reason?.name !== 'CanceledError'
        );
        if (realFailures.length === results.length) {
          showToast({
            type: 'error',
            title: 'Lỗi tải tổng quan',
            message: 'Không thể kết nối máy chủ để tải dữ liệu tổng quan.',
          });
        }
      } catch (err) {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        console.error('Error loading dashboard data:', err);
        showToast({
          type: 'error',
          title: 'Lỗi tải tổng quan',
          message: 'Không thể tải dữ liệu tổng quan.',
        });
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };

    fetchDashboardData();
    return () => controller.abort();
  }, [period, customFrom, customTo, refreshTick]);

  // Compute remaining budget for active (non-expired) budgets (avoid double-counting global + category budgets)
  const todayYmd = `${new Date().getFullYear()}-${String(new Date().getMonth() + 1).padStart(2, '0')}-${String(new Date().getDate()).padStart(2, '0')}`;
  const activeBudgets = budgets.filter((b) => String(b.end_date || '').slice(0, 10) >= todayYmd);
  const catMap = categories.reduce((acc, c) => {
    acc[c.category_id] = c;
    return acc;
  }, {});
  const overallBudgets = activeBudgets.filter((b) => !b.category_id);
  const summaryBudgets = overallBudgets.length > 0 ? overallBudgets : activeBudgets;
  const totalBudgetLimit = summaryBudgets.reduce((acc, b) => acc + Number(b.amount_limit || 0), 0);
  const totalBudgetSpent = summaryBudgets.reduce((acc, b) => acc + Number(b.spent_amount || 0), 0);
  const totalBudgetRemaining = Math.max(0, totalBudgetLimit - totalBudgetSpent);

  const DONUT_COLORS = ['#247A61', '#3B82F6', '#F59E0B', '#8B5CF6', '#EC4899', '#6366F1', '#64748B'];

  return (
    <div className="space-y-6">
      {/* Page Title & Action Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Tổng quan
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Thu chi, số dư và tiến độ ngân sách trong kỳ.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <DateRangePicker
            mode="dashboard"
            fromDate={customFrom}
            toDate={customTo}
            onChange={(from, to, presetKey) => {
              if (presetKey === 'all') {
                setPeriod('ALL');
                setCustomFrom('');
                setCustomTo('');
              } else {
                setPeriod('CUSTOM');
                setCustomFrom(from);
                setCustomTo(to);
              }
            }}
          />
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            onClick={() => setTxModalOpen(true)}
          >
            Ghi giao dịch
          </Button>
        </div>
      </div>

      {/* 4 Financial Key Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {/* Metric 1: Total Net Worth */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="flex items-center justify-between gap-2 text-xs text-text-secondary font-medium">
            <span className="truncate">Tổng tài sản</span>
            <Wallet className="w-4 h-4 text-accent-primary shrink-0" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-36" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </>
          ) : (
            <>
              <div
                className="mt-2 text-lg sm:text-xl font-bold text-text-primary tabular-nums truncate"
                title={formatCurrency(netWorth, user?.currency)}
              >
                {formatCurrency(netWorth, user?.currency)}
              </div>
              <div className="mt-1 flex items-center justify-between gap-2 text-xs text-text-secondary">
                <span className="truncate">{wallets.length} ví hoạt động</span>
                <Link to="/wallets" className="text-accent-primary hover:underline font-medium text-[11px] shrink-0">
                  Quản lý ví &rarr;
                </Link>
              </div>
            </>
          )}
        </div>

        {/* Metric 2: Total Income */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="flex items-center justify-between gap-2 text-xs text-text-secondary font-medium">
            <span className="truncate">Tổng thu nhập kỳ này</span>
            <ArrowDownLeft className="w-4 h-4 text-status-positive shrink-0" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-36" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </>
          ) : (
            <>
              <div
                className="mt-2 text-lg sm:text-xl font-bold text-status-positive tabular-nums truncate"
                title={`+${formatCurrency(summary.total_income, user?.currency)}`}
              >
                +{formatCurrency(summary.total_income, user?.currency)}
              </div>
              <div className="mt-1 text-xs text-text-secondary truncate">
                Đã ghi nhận trong kỳ
              </div>
            </>
          )}
        </div>

        {/* Metric 3: Total Expenses */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="flex items-center justify-between gap-2 text-xs text-text-secondary font-medium">
            <span className="truncate">Tổng chi tiêu kỳ này</span>
            <ArrowUpRight className="w-4 h-4 text-status-negative shrink-0" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-36" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </>
          ) : (
            <>
              <div
                className="mt-2 text-lg sm:text-xl font-bold text-status-negative tabular-nums truncate"
                title={`-${formatCurrency(summary.total_expense, user?.currency)}`}
              >
                -{formatCurrency(summary.total_expense, user?.currency)}
              </div>
              <div className="mt-1 text-xs text-text-secondary truncate">
                Đã chi trong kỳ
              </div>
            </>
          )}
        </div>

        {/* Metric 4: Remaining Budget */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="flex items-center justify-between gap-2 text-xs text-text-secondary font-medium">
            <span className="truncate">Hạn mức ngân sách còn lại</span>
            <PieChartIcon className="w-4 h-4 text-status-warning shrink-0" />
          </div>
          {loading ? (
            <>
              <Skeleton className="mt-2.5 h-6 w-36" />
              <Skeleton className="mt-2 h-3.5 w-32" />
            </>
          ) : (
            <>
              <div
                className="mt-2 text-lg sm:text-xl font-bold text-text-primary tabular-nums truncate"
                title={formatCurrency(totalBudgetRemaining, user?.currency)}
              >
                {formatCurrency(totalBudgetRemaining, user?.currency)}
              </div>
              <div className="mt-1 text-xs text-text-secondary truncate">
                Đã tiêu {totalBudgetLimit > 0 ? ((totalBudgetSpent / totalBudgetLimit) * 100).toFixed(0) : 0}% ngân sách
              </div>
            </>
          )}
        </div>
      </div>

      {/* Main Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Income vs Expense Trends Chart (2 Columns) */}
        <div className="lg:col-span-2 bg-bg-surface border border-border-subtle rounded-lg p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Biến động thu chi theo ngày
            </h2>
            <div className="flex items-center gap-3 text-xs">
              <span className="flex items-center gap-1.5 text-text-secondary">
                <span className="w-2.5 h-2.5 rounded-xs bg-status-positive" /> Thu
              </span>
              <span className="flex items-center gap-1.5 text-text-secondary">
                <span className="w-2.5 h-2.5 rounded-xs bg-status-negative" /> Chi
              </span>
            </div>
          </div>

          <div className="h-64 w-full">
            {loading ? (
              <Skeleton className="h-full w-full rounded-lg" />
            ) : trends.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-text-secondary">
                Chưa có dữ liệu giao dịch trong chu kỳ
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trends} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} opacity={0.3} />
                  <XAxis
                    dataKey="date"
                    tickFormatter={(val) => val.slice(5)}
                    stroke="var(--text-secondary)"
                    fontSize={11}
                    tickLine={false}
                  />
                  <YAxis
                    width={48}
                    stroke="var(--text-secondary)"
                    fontSize={11}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(val) =>
                      val >= 1000000
                        ? `${+(val / 1000000).toFixed(1)}tr`
                        : val >= 1000
                        ? `${(val / 1000).toFixed(0)}k`
                        : `${val}`
                    }
                  />
                  <Tooltip
                    formatter={(val) => formatCurrency(val, user?.currency)}
                    contentStyle={{
                      backgroundColor: 'var(--bg-surface)',
                      borderColor: 'var(--border-color)',
                      borderRadius: '6px',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="income" name="Thu nhập" fill="var(--status-positive)" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="expense" name="Chi tiêu" fill="var(--status-negative)" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Category Breakdown Donut Chart (1 Column) */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 flex flex-col">
          <div className="mb-2">
            <h2 className="text-sm font-semibold text-text-primary">
              Cơ cấu chi tiêu theo danh mục
            </h2>
          </div>

          <div className="h-48 w-full relative flex items-center justify-center">
            {loading ? (
              <Skeleton className="h-36 w-36 rounded-full" />
            ) : breakdown.length === 0 ? (
              <div className="text-xs text-text-secondary">Chưa có giao dịch chi tiêu</div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={breakdown}
                    dataKey="total_amount"
                    nameKey="category_name"
                    cx="50%"
                    cy="50%"
                    innerRadius={50}
                    outerRadius={75}
                    paddingAngle={3}
                  >
                    {breakdown.map((entry, index) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={entry.color || DONUT_COLORS[index % DONUT_COLORS.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(val) => formatCurrency(val, user?.currency)}
                    contentStyle={{
                      backgroundColor: 'var(--bg-surface)',
                      borderColor: 'var(--border-color)',
                      borderRadius: '6px',
                      fontSize: '12px',
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* Breakdown legend list */}
          {breakdown.length > 0 && (
            <div className="flex-1 overflow-y-auto max-h-36 space-y-2 mt-2 pt-2 border-t border-border-subtle text-xs">
              {breakdown.slice(0, 5).map((item, idx) => (
                <div key={idx} className="flex items-center justify-between">
                  <div className="flex items-center gap-2 truncate">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: item.color || DONUT_COLORS[idx % DONUT_COLORS.length] }}
                    />
                    <span className="truncate text-text-secondary">{item.category_name}</span>
                  </div>
                  <span className="font-semibold text-text-primary tabular-nums shrink-0">
                    {item.percentage}%
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Two Columns: Recent Transactions & Budget Health Progress */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Recent Transactions List */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Giao dịch gần đây
            </h2>
            <Link
              to="/transactions"
              className="text-xs text-accent-primary hover:underline flex items-center gap-1 font-medium"
            >
              Xem tất cả <ArrowRight className="w-3 h-3" />
            </Link>
          </div>

          {loading ? (
            <ListSkeleton rows={5} />
          ) : (
            <div className="divide-y divide-border-subtle">
              {recentTransactions.length === 0 ? (
              <div className="py-8 text-center text-xs text-text-secondary">
                Chưa có giao dịch nào. Nhấn "Ghi giao dịch" để bắt đầu!
              </div>
            ) : (
              recentTransactions.map((tx) => {
                const isTransfer = tx.type === 'TRANSFER';
                const isIncome = tx.type === 'INCOME';
                return (
                  <div key={tx.transaction_id} className="py-2.5 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <div
                        className={`w-7 h-7 rounded flex items-center justify-center shrink-0 ${
                          isTransfer
                            ? 'bg-accent-primary/10 text-accent-primary'
                            : isIncome
                            ? 'bg-status-positive/10 text-status-positive'
                            : 'bg-status-negative/10 text-status-negative'
                        }`}
                      >
                        {isTransfer ? (
                          <ArrowLeftRight className="w-4 h-4" />
                        ) : isIncome ? (
                          <ArrowDownLeft className="w-4 h-4" />
                        ) : (
                          <ArrowUpRight className="w-4 h-4" />
                        )}
                      </div>
                      <div className="min-w-0">
                        <div className="text-xs font-medium text-text-primary truncate">
                          {tx.note || (isTransfer ? 'Chuyển tiền nội bộ' : isIncome ? 'Khoản thu nhập' : 'Khoản chi tiêu')}
                        </div>
                        <div className="text-[11px] text-text-secondary">
                          {formatDate(tx.transaction_date)}
                        </div>
                      </div>
                    </div>

                    <div
                      className={`text-xs font-semibold tabular-nums shrink-0 ${
                        isTransfer
                          ? 'text-text-primary'
                          : isIncome
                          ? 'text-status-positive'
                          : 'text-status-negative'
                      }`}
                    >
                      {isTransfer ? '⇄ ' : isIncome ? '+' : '-'}{formatCurrency(tx.amount, user?.currency)}
                    </div>
                  </div>
                );
              })
            )}
            </div>
          )}
        </div>

        {/* Budget Health Progress */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-text-primary">
              Tiến độ ngân sách
            </h2>
            <Link
              to="/budgets"
              className="text-xs text-accent-primary hover:underline flex items-center gap-1 font-medium"
            >
              Quản lý <ArrowRight className="w-3 h-3" />
            </Link>
          </div>

          <div className="space-y-4">
            {loading ? (
              Array.from({ length: 3 }).map((_, idx) => (
                <div key={idx} className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Skeleton className="h-3.5 w-32" />
                    <Skeleton className="h-3.5 w-28" />
                  </div>
                  <Skeleton className="h-2 w-full rounded-full" />
                  <div className="flex items-center justify-between">
                    <Skeleton className="h-3 w-20" />
                    <Skeleton className="h-3 w-16" />
                  </div>
                </div>
              ))
            ) : activeBudgets.length === 0 ? (
              <div className="py-8 text-center text-xs text-text-secondary">
                Chưa thiết lập ngân sách đang hiệu lực. Nhấn "Quản lý" để thêm hạn mức!
              </div>
            ) : (
              activeBudgets.slice(0, 4).map((b) => {
                const pct = Math.min(100, b.percentage || 0);
                const isOver = b.percentage >= 100;
                const isWarning = alertThreshold < 100 && b.percentage >= alertThreshold && b.percentage < 100;
                const bCat = b.category_id ? catMap[b.category_id] : null;

                return (
                  <div key={b.budget_id} className="space-y-1.5">
                    <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 text-xs">
                      <span className="font-medium text-text-primary truncate">
                        {bCat?.name || b.category_name || (b.category_id ? 'Ngân sách danh mục' : 'Tổng chi tiêu')}
                      </span>
                      <span className="tabular-nums font-semibold text-text-secondary shrink-0">
                        {formatCurrency(b.spent_amount, user?.currency)} / {formatCurrency(b.amount_limit, user?.currency)}
                      </span>
                    </div>

                    {/* Semantic Progress Bar */}
                    <div className="h-2 w-full bg-bg-main rounded-full overflow-hidden border border-border-subtle">
                      <div
                        className={`h-full transition-all duration-300 rounded-full ${
                          isOver
                            ? 'bg-status-negative'
                            : isWarning
                            ? 'bg-status-warning'
                            : 'bg-status-positive'
                        }`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>

                    <div className="flex items-center justify-between text-[11px] text-text-secondary">
                      <span>Tiêu thụ: {b.percentage}%</span>
                      {isOver ? (
                        <span className="text-status-negative font-medium flex items-center gap-1">
                          <AlertTriangle className="w-3 h-3" /> Đã vượt ngưỡng!
                        </span>
                      ) : isWarning ? (
                        <span className="text-status-warning font-medium">
                          Chạm ngưỡng cảnh báo
                        </span>
                      ) : (
                        <span className="text-status-positive font-medium">An toàn</span>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      <TransactionModal
        isOpen={txModalOpen}
        onClose={() => setTxModalOpen(false)}
        onSuccess={() => setRefreshTick((t) => t + 1)}
      />
    </div>
  );
};
