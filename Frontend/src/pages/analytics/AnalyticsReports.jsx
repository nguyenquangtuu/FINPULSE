import React, { useState, useEffect } from 'react';
import {
  BarChart3,
  Download,
  Calendar,
  Sparkles,
  TrendingUp,
  FileSpreadsheet,
  FileText,
  AlertCircle,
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
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Select } from '../../components/common/Select';
import { Badge } from '../../components/common/Badge';

export const AnalyticsReports = () => {
  const { user } = useAuth();
  const [summary, setSummary] = useState({
    total_income: 0,
    total_expense: 0,
    net_cashflow: 0,
    savings_rate: 0,
  });
  const [trends, setTrends] = useState([]);
  const [breakdown, setBreakdown] = useState([]);
  const [selectedMonth, setSelectedMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [monthPickerOpen, setMonthPickerOpen] = useState(false);
  const [pickerYear, setPickerYear] = useState(() => new Date().getFullYear());
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState('');

  const [selYear, selMonthNum] = selectedMonth.split('-').map(Number);

  const getMonthDateRange = (ym) => {
    const [year, month] = ym.split('-').map(Number);
    const lastDay = new Date(year, month, 0).getDate();
    return {
      fromDate: `${ym}-01`,
      toDate: `${ym}-${String(lastDay).padStart(2, '0')}`,
    };
  };

  const loadAnalytics = async () => {
    setLoading(true);
    try {
      const { fromDate, toDate } = getMonthDateRange(selectedMonth);
      const query = `?from_date=${fromDate}&to_date=${toDate}`;
      const [sumRes, trendRes, breakRes] = await Promise.all([
        api.get(`/api/analytics/cashflow${query}`),
        api.get(`/api/analytics/trends${query}`),
        api.get(`/api/analytics/breakdown${query}`),
      ]);

      setSummary(sumRes.data || {});
      setTrends(trendRes.data || []);
      setBreakdown(breakRes.data || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, [selectedMonth]);

  const handleExport = async (format) => {
    setExporting(format);
    try {
      const { fromDate, toDate } = getMonthDateRange(selectedMonth);
      const response = await api.get(
        `/api/analytics/export?format=${format}&from_date=${fromDate}&to_date=${toDate}`,
        {
          responseType: 'blob',
        }
      );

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
      alert('Lỗi xuất báo cáo: ' + (err.message || 'Thất bại'));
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
            Phân tích Tài chính & Kết xuất Báo cáo
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Tổng hợp dòng tiền ròng, phân tích thói quen tiêu dùng và xuất bảng kê PDF, Excel (.xlsx), CSV.
          </p>
        </div>

        {/* Month Filter & 1-Click Export Actions */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setPickerYear(selYear);
                setMonthPickerOpen((prev) => !prev);
              }}
              className="inline-flex items-center gap-2 h-8 px-3 bg-bg-surface border border-border-subtle rounded text-xs font-medium text-text-primary hover:bg-bg-elevated transition-colors"
            >
              <Calendar className="w-3.5 h-3.5 text-text-secondary" />
              <span>Tháng {selMonthNum}/{selYear}</span>
            </button>

            {monthPickerOpen && (
              <>
                <div
                  className="fixed inset-0 z-20"
                  onClick={() => setMonthPickerOpen(false)}
                />
                <div className="absolute right-0 mt-1.5 w-64 bg-bg-surface border border-border-subtle rounded-lg shadow-lg p-3 z-30">
                  <div className="flex items-center justify-between mb-2.5">
                    <button
                      type="button"
                      onClick={() => setPickerYear((y) => y - 1)}
                      className="px-2 py-1 text-xs rounded hover:bg-bg-elevated text-text-secondary"
                    >
                      &lsaquo;
                    </button>
                    <span className="text-xs font-bold text-text-primary">{pickerYear}</span>
                    <button
                      type="button"
                      onClick={() => setPickerYear((y) => y + 1)}
                      className="px-2 py-1 text-xs rounded hover:bg-bg-elevated text-text-secondary"
                    >
                      &rsaquo;
                    </button>
                  </div>

                  <div className="grid grid-cols-3 gap-1.5">
                    {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => {
                      const isActive = pickerYear === selYear && m === selMonthNum;
                      return (
                        <button
                          key={m}
                          type="button"
                          onClick={() => {
                            setSelectedMonth(`${pickerYear}-${String(m).padStart(2, '0')}`);
                            setMonthPickerOpen(false);
                          }}
                          className={`py-1.5 text-xs rounded font-medium transition-colors ${
                            isActive
                              ? 'bg-accent-primary text-white'
                              : 'text-text-primary hover:bg-bg-elevated'
                          }`}
                        >
                          Tháng {m}
                        </button>
                      );
                    })}
                  </div>

                  <div className="mt-2.5 pt-2 border-t border-border-subtle flex justify-end">
                    <button
                      type="button"
                      onClick={() => {
                        const now = new Date();
                        setSelectedMonth(now.toISOString().slice(0, 7));
                        setPickerYear(now.getFullYear());
                        setMonthPickerOpen(false);
                      }}
                      className="text-[11px] font-medium text-accent-primary hover:underline"
                    >
                      Tháng này
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
          <Button
            variant="secondary"
            size="sm"
            icon={FileSpreadsheet}
            loading={exporting === 'xlsx'}
            onClick={() => handleExport('xlsx')}
          >
            Xuất Excel (.xlsx)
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
            Xuất PDF (.pdf)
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
          <div className="text-xs text-text-secondary font-medium">Dòng Tiền Ròng (Surplus)</div>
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

      {/* Area Trends Chart */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
        <h2 className="text-sm font-semibold text-text-primary mb-1">
          Xu hướng Dòng tiền theo Thời gian
        </h2>
        <p className="text-xs text-text-secondary mb-4">
          Biểu đồ biến động giữa Thu nhập, Chi tiêu và Thặng dư
        </p>

        <div className="h-72 w-full">
          {trends.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs text-text-secondary">
              Chưa có dữ liệu giao dịch
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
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
                  tickFormatter={(val) => `${(val / 1000).toFixed(0)}k`}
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
