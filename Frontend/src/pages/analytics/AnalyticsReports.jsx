import React, { useState, useEffect } from 'react';
import {
  Download,
  TrendingUp,
  FileSpreadsheet,
  FileText,
  Calendar,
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
  const [period, setPeriod] = useState('ALL'); // 'ALL' | 'THIS_MONTH' | 'LAST_MONTH' | 'LAST_3_MONTHS' | 'THIS_YEAR' | 'CUSTOM'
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

  const loadAnalytics = async () => {
    setLoading(true);
    try {
      const params = getDateRange(period);
      const [sumRes, trendRes, breakRes, insightRes] = await Promise.all([
        api.get('/api/analytics/cashflow', { params }),
        api.get('/api/analytics/trends', { params }),
        api.get('/api/analytics/breakdown', { params }),
        api.get('/api/analytics/insights', { params }),
      ]);

      setSummary(sumRes.data || {});
      setTrends(trendRes.data || []);
      setBreakdown(breakRes.data || []);
      setInsights(insightRes.data || null);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, [period, customFrom, customTo]);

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
            onChange={(from, to) => {
              setPeriod('CUSTOM');
              setCustomFrom(from);
              setCustomTo(to);
            }}
          />
          <Button
            variant="secondary"
            size="sm"
            icon={FileSpreadsheet}
            loading={exporting === 'xlsx'}
            onClick={() => handleExport('xlsx')}
          >
            Xuất Excel
          </Button>
          <Button
            variant="secondary"
            size="sm"
            icon={Download}
            loading={exporting === 'csv'}
            onClick={() => handleExport('csv')}
          >
            Xuất CSV
          </Button>
          <Button
            variant="primary"
            size="sm"
            icon={FileText}
            loading={exporting === 'pdf'}
            onClick={() => handleExport('pdf')}
          >
            Xuất PDF
          </Button>
        </div>
      </div>

      {/* Financial Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="text-xs text-text-secondary font-medium">Tổng Thu Nhập</div>
          <div className="mt-2 text-xl font-bold text-status-positive tabular-nums">
            +{formatCurrency(summary.total_income, user?.currency)}
          </div>
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="text-xs text-text-secondary font-medium">Tổng Chi Tiêu</div>
          <div className="mt-2 text-xl font-bold text-status-negative tabular-nums">
            -{formatCurrency(summary.total_expense, user?.currency)}
          </div>
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="text-xs text-text-secondary font-medium">Dòng tiền ròng</div>
          <div className="mt-2 text-xl font-bold text-text-primary tabular-nums">
            {formatCurrency(summary.net_cashflow, user?.currency)}
          </div>
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="text-xs text-text-secondary font-medium">Tỷ Lệ Tiết Kiệm</div>
          <div className="mt-2 text-xl font-bold text-accent-primary tabular-nums">
            {summary.savings_rate}%
          </div>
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
          {trends.length === 0 ? (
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
    </div>
  );
};
