import React, { useState, useEffect } from 'react';
import {
  Download,
  TrendingUp,
  FileSpreadsheet,
  FileText,
  Calendar,
  ChevronDown,
} from 'lucide-react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Select } from '../../components/common/Select';
import { DateRangePicker } from '../../components/common/DateRangePicker';
import { Badge } from '../../components/common/Badge';
import { Skeleton } from '../../components/common/Skeleton';

export const AnalyticsReports = () => {
  const { user } = useAuth();
  const { showToast } = useNotifications();
  const [summary, setSummary] = useState({
    total_income: 0,
    total_expense: 0,
    net_cashflow: 0,
    savings_rate: 0,
  });
  const [trends, setTrends] = useState([]);
  const [breakdown, setBreakdown] = useState([]);
  const [insights, setInsights] = useState(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState('');
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [period, setPeriod] = useState('THIS_MONTH'); // 'ALL' | 'THIS_MONTH' | 'LAST_MONTH' | 'LAST_3_MONTHS' | 'THIS_YEAR' | 'CUSTOM'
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
    if (period === 'CUSTOM' && customFrom && !customTo) {
      return undefined;
    }
    let cancelled = false;
    const controller = new AbortController();

    const fetchAnalytics = async () => {
      setLoading(true);
      try {
        const params = { include_insights: true, ...getDateRange(period) };
        const res = await api.get('/api/analytics/overview', {
          params,
          signal: controller.signal,
        });
        if (cancelled) return;
        const data = res.data || {};
        setSummary(data.cashflow || {});
        setTrends(data.trends || []);
        setBreakdown(data.breakdown || []);
        setInsights(data.insights || null);
      } catch (err) {
        if (!cancelled && err?.code !== 'ERR_CANCELED') {
          showToast('Không thể tải báo cáo phân tích', err.message || 'Thất bại', 'ERROR');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    fetchAnalytics();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [period, customFrom, customTo, showToast]);

  const handleExport = async (format) => {
    setExporting(format);
    try {
      const params = { format, ...getDateRange(period) };
      const response = await api.get('/api/analytics/export', {
        params,
        responseType: 'blob',
      });

      const blob = new Blob([response], {
        type:
          format === 'pdf'
            ? 'application/pdf'
            : format === 'xlsx'
            ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            : 'text/csv;charset=utf-8;',
      });

      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `FINPULSE_Bao_Cao_Tai_Chinh.${format}`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      showToast('Không thể xuất báo cáo', err.message || 'Thất bại', 'ERROR');
    } finally {
      setExporting('');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Báo cáo & Phân tích
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Thống kê dòng tiền, cơ cấu chi tiêu và xuất tệp PDF, Excel, CSV.
          </p>
        </div>

        {/* Period & Export Actions */}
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

          <div className="relative">
            <Button
              variant="secondary"
              size="sm"
              icon={Download}
              loading={Boolean(exporting)}
              onClick={() => setExportMenuOpen((v) => !v)}
            >
              <span className="inline-flex items-center gap-1">
                <span>Xuất báo cáo</span>
                <ChevronDown className="w-3.5 h-3.5 text-text-secondary" />
              </span>
            </Button>

            {exportMenuOpen && (
              <>
                <div
                  className="fixed inset-0 z-20"
                  onClick={() => setExportMenuOpen(false)}
                />
                <div className="absolute right-0 mt-1.5 w-44 bg-bg-surface border border-border-subtle rounded-lg shadow-lg py-1 z-30 text-xs">
                  <button
                    type="button"
                    onClick={() => {
                      setExportMenuOpen(false);
                      handleExport('pdf');
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-text-primary hover:bg-bg-elevated transition-colors cursor-pointer"
                  >
                    <FileText className="w-3.5 h-3.5 text-text-secondary shrink-0" />
                    <span>Xuất PDF (.pdf)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setExportMenuOpen(false);
                      handleExport('xlsx');
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-text-primary hover:bg-bg-elevated transition-colors cursor-pointer"
                  >
                    <FileSpreadsheet className="w-3.5 h-3.5 text-text-secondary shrink-0" />
                    <span>Xuất Excel (.xlsx)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setExportMenuOpen(false);
                      handleExport('csv');
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-text-primary hover:bg-bg-elevated transition-colors cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5 text-text-secondary shrink-0" />
                    <span>Xuất CSV (.csv)</span>
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Financial Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="text-xs text-text-secondary font-medium truncate">Tổng thu nhập</div>
          {loading ? (
            <Skeleton className="mt-2.5 h-6 w-36" />
          ) : (
            <div
              className="mt-2 text-lg sm:text-xl font-bold text-status-positive tabular-nums truncate"
              title={`+${formatCurrency(summary.total_income, user?.currency)}`}
            >
              +{formatCurrency(summary.total_income, user?.currency)}
            </div>
          )}
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="text-xs text-text-secondary font-medium truncate">Tổng chi tiêu</div>
          {loading ? (
            <Skeleton className="mt-2.5 h-6 w-36" />
          ) : (
            <div
              className="mt-2 text-lg sm:text-xl font-bold text-status-negative tabular-nums truncate"
              title={`-${formatCurrency(summary.total_expense, user?.currency)}`}
            >
              -{formatCurrency(summary.total_expense, user?.currency)}
            </div>
          )}
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="text-xs text-text-secondary font-medium truncate">Dòng tiền ròng</div>
          {loading ? (
            <Skeleton className="mt-2.5 h-6 w-36" />
          ) : (
            <div
              className="mt-2 text-lg sm:text-xl font-bold text-text-primary tabular-nums truncate"
              title={formatCurrency(summary.net_cashflow, user?.currency)}
            >
              {formatCurrency(summary.net_cashflow, user?.currency)}
            </div>
          )}
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 min-w-0">
          <div className="text-xs text-text-secondary font-medium truncate">Tỷ lệ tiết kiệm</div>
          {loading ? (
            <Skeleton className="mt-2.5 h-6 w-20" />
          ) : (
            <div className="mt-2 text-lg sm:text-xl font-bold text-accent-primary tabular-nums truncate">
              {summary.savings_rate}%
            </div>
          )}
        </div>
      </div>

      {/* Financial Insights */}
      {insights && (insights.top_category || insights.peak_day) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 text-xs">
          {insights.top_category && (
            <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 flex items-center justify-between gap-4">
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-9 h-9 rounded-lg bg-rose-500/15 text-rose-600 flex items-center justify-center shrink-0">
                  <TrendingUp className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <div className="text-text-secondary">Danh mục chi nhiều nhất</div>
                  <div className="font-semibold text-text-primary text-sm mt-0.5 truncate">
                    {insights.top_category.category_name}
                  </div>
                </div>
              </div>
              <div className="text-right shrink-0">
                <div className="text-sm font-bold text-status-negative tabular-nums">
                  {formatCurrency(insights.top_category.amount, user?.currency)}
                </div>
              </div>
            </div>
          )}

          {insights.peak_day && (
            <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 flex items-center justify-between gap-4">
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-9 h-9 rounded-lg bg-amber-500/15 text-amber-600 flex items-center justify-center shrink-0">
                  <Calendar className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <div className="text-text-secondary">Ngày chi tiêu cao nhất</div>
                  <div className="font-semibold text-text-primary text-sm mt-0.5 tabular-nums">
                    {formatDate(insights.peak_day.date)}
                  </div>
                </div>
              </div>
              <div className="text-right shrink-0">
                <div className="text-sm font-bold text-text-primary tabular-nums">
                  {formatCurrency(insights.peak_day.amount, user?.currency)}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Area Trends Chart */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
        <h2 className="text-sm font-semibold text-text-primary mb-4">
          Xu hướng thu chi theo thời gian
        </h2>

        <div className="h-72 w-full">
          {loading ? (
            <Skeleton className="h-full w-full rounded-lg" />
          ) : trends.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs text-text-secondary">
              Chưa có dữ liệu giao dịch
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="incomeGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--status-positive)" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="var(--status-positive)" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="expenseGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--status-negative)" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="var(--status-negative)" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} opacity={0.3} />
                <XAxis
                  dataKey="date"
                  tickFormatter={(val) => val.slice(5)}
                  stroke="var(--text-secondary)"
                  fontSize={11}
                  tickLine={false}
                />
                <YAxis
                  stroke="var(--text-secondary)"
                  fontSize={11}
                  tickLine={false}
                  axisLine={false}
                  width={48}
                  tickFormatter={(val) =>
                    val >= 1000000
                      ? `${+(val / 1000000).toFixed(1)}tr`
                      : val >= 1000
                      ? `${Math.round(val / 1000)}k`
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
                <Area
                  type="monotone"
                  dataKey="income"
                  name="Thu nhập"
                  stroke="var(--status-positive)"
                  fillOpacity={1}
                  fill="url(#incomeGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="expense"
                  name="Chi tiêu"
                  stroke="var(--status-negative)"
                  fillOpacity={1}
                  fill="url(#expenseGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Expense Breakdown by Category */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-text-primary">
            Cơ cấu chi tiêu theo danh mục
          </h2>
          {breakdown.length > 0 && (
            <span className="text-xs text-text-secondary tabular-nums">
              {breakdown.length} danh mục
            </span>
          )}
        </div>

        {breakdown.length === 0 ? (
          <div className="py-10 text-center text-xs text-text-secondary">
            Chưa có khoản chi tiêu nào trong kỳ đã chọn
          </div>
        ) : (
          <div className="space-y-3.5">
            {breakdown.map((item) => {
              const pct = Math.min(100, Math.max(0, Number(item.percentage) || 0));
              return (
                <div key={item.category_id || item.category_name} className="space-y-1.5 text-xs">
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0"
                        style={{ backgroundColor: item.color || '#247A61' }}
                      />
                      <span className="font-medium text-text-primary truncate">
                        {item.category_name}
                      </span>
                    </div>
                    <div className="flex items-center gap-3 shrink-0 tabular-nums">
                      <span className="text-text-secondary">{item.percentage}%</span>
                      <span className="font-semibold text-text-primary">
                        {formatCurrency(item.total_amount, user?.currency)}
                      </span>
                    </div>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-bg-elevated overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all"
                      style={{
                        width: `${pct}%`,
                        backgroundColor: item.color || '#247A61',
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
