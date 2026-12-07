import React, { useState, useRef, useEffect } from 'react';
import { Calendar as CalendarIcon, ChevronLeft, ChevronRight, ChevronDown, Check, X } from 'lucide-react';

const WEEKDAYS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];

const toISO = (d) => {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
};

const formatVN = (iso) => {
  if (!iso) return '';
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
};

export const DateRangePicker = ({ fromDate, toDate, onChange, mode = 'transactions', defaultPreset }) => {
  const initialPreset = defaultPreset || (mode === 'dashboard' ? 'month' : 'all');
  const [open, setOpen] = useState(false);
  const [preset, setPreset] = useState(initialPreset);
  const [showCalendar, setShowCalendar] = useState(false);
  const [hoverDate, setHoverDate] = useState(null);
  const containerRef = useRef(null);
  const hadRangeRef = useRef(Boolean(fromDate || toDate));

  const initialMonth = fromDate ? new Date(fromDate + 'T00:00:00') : new Date();
  const [viewYear, setViewYear] = useState(initialMonth.getFullYear());
  const [viewMonth, setViewMonth] = useState(initialMonth.getMonth());

  useEffect(() => {
    const hasRange = Boolean(fromDate || toDate);
    if (!hasRange && hadRangeRef.current) {
      setPreset('all');
    }
    hadRangeRef.current = hasRange;
  }, [fromDate, toDate]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
        setShowCalendar(false);
      }
    };
    if (open) document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [open]);

  const firstDay = new Date(viewYear, viewMonth, 1);
  const startOffset = (firstDay.getDay() + 6) % 7;
  const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();

  const cells = [];
  for (let i = 0; i < startOffset; i++) cells.push(null);
  for (let d = 1; d <= daysInMonth; d++) {
    cells.push(toISO(new Date(viewYear, viewMonth, d)));
  }

  const handleDayClick = (iso) => {
    setPreset('custom');
    if (!fromDate || (fromDate && toDate)) {
      onChange(iso, '');
    } else if (iso < fromDate) {
      onChange(iso, fromDate);
    } else {
      onChange(fromDate, iso);
    }
  };

  const applyPreset = (type) => {
    const now = new Date();
    const today = toISO(now);
    setPreset(type);

    if (type === 'all') {
      onChange('', '', 'all');
      setShowCalendar(false);
      setOpen(false);
    } else if (type === 'today') {
      onChange(today, today, 'today');
      setShowCalendar(false);
      setOpen(false);
    } else if (type === '7d') {
      const start = new Date(now);
      start.setDate(now.getDate() - 6);
      onChange(toISO(start), today, '7d');
      setShowCalendar(false);
      setOpen(false);
    } else if (type === 'month') {
      const start = new Date(now.getFullYear(), now.getMonth(), 1);
      const end = mode === 'dashboard' ? toISO(new Date(now.getFullYear(), now.getMonth() + 1, 0)) : today;
      onChange(toISO(start), end, 'month');
      setShowCalendar(false);
      setOpen(false);
    } else if (type === 'last_month') {
      const start = new Date(now.getFullYear(), now.getMonth() - 1, 1);
      const end = new Date(now.getFullYear(), now.getMonth(), 0);
      onChange(toISO(start), toISO(end), 'last_month');
      setShowCalendar(false);
      setOpen(false);
    } else if (type === '3m') {
      const start = new Date(now.getFullYear(), now.getMonth() - 2, 1);
      const end = mode === 'dashboard' ? toISO(new Date(now.getFullYear(), now.getMonth() + 1, 0)) : today;
      onChange(toISO(start), end, '3m');
      setShowCalendar(false);
      setOpen(false);
    } else if (type === 'year') {
      const start = new Date(now.getFullYear(), 0, 1);
      const end = mode === 'dashboard' ? `${now.getFullYear()}-12-31` : today;
      onChange(toISO(start), end, 'year');
      setShowCalendar(false);
      setOpen(false);
    } else if (type === 'custom') {
      setShowCalendar(true);
    }
  };

  const prevMonth = () => {
    if (viewMonth === 0) {
      setViewMonth(11);
      setViewYear((y) => y - 1);
    } else {
      setViewMonth((m) => m - 1);
    }
  };

  const nextMonth = () => {
    if (viewMonth === 11) {
      setViewMonth(0);
      setViewYear((y) => y + 1);
    } else {
      setViewMonth((m) => m + 1);
    }
  };

  const rangeEnd = toDate || (fromDate && hoverDate && hoverDate >= fromDate ? hoverDate : '');

  const getLabel = () => {
    if (preset === 'all') return 'Tất cả thời gian';
    if (preset === 'today') return 'Hôm nay';
    if (preset === '7d') return '7 ngày qua';
    if (preset === 'month') return 'Tháng này';
    if (preset === 'last_month') return 'Tháng trước';
    if (preset === '3m') return '3 tháng gần nhất';
    if (preset === 'year') return 'Năm nay';
    if (!fromDate && !toDate) return mode === 'dashboard' ? 'Tháng này' : 'Tất cả thời gian';
    if (fromDate && toDate) return `${formatVN(fromDate)} – ${formatVN(toDate)}`;
    return `${formatVN(fromDate)} – ...`;
  };

  const OPTIONS =
    mode === 'dashboard'
      ? [
          { key: 'month', label: 'Tháng này' },
          { key: 'last_month', label: 'Tháng trước' },
          { key: '3m', label: '3 tháng gần nhất' },
          { key: 'year', label: 'Năm nay' },
          { key: 'all', label: 'Tất cả thời gian' },
          { key: 'custom', label: 'Tùy chọn khoảng ngày...' },
        ]
      : [
          { key: 'all', label: 'Tất cả thời gian' },
          { key: 'today', label: 'Hôm nay' },
          { key: '7d', label: '7 ngày qua' },
          { key: 'month', label: 'Tháng này' },
          { key: 'custom', label: 'Tùy chọn khoảng ngày...' },
        ];

  return (
    <div ref={containerRef} className="relative inline-block">
      <button
        type="button"
        onClick={() => {
          setOpen((o) => !o);
          if (open) setShowCalendar(false);
        }}
        className={`h-9 px-3 inline-flex items-center gap-2 text-xs rounded border transition-colors cursor-pointer ${
          open
            ? 'border-accent-primary ring-2 ring-accent-primary/20 bg-bg-surface text-text-primary'
            : 'border-border-subtle bg-bg-surface hover:bg-bg-elevated text-text-primary'
        }`}
      >
        <CalendarIcon className="w-3.5 h-3.5 text-text-secondary shrink-0" />
        <span className="font-medium text-text-primary whitespace-nowrap tabular-nums">
          {getLabel()}
        </span>
        <ChevronDown className="w-3.5 h-3.5 text-text-secondary shrink-0" />
      </button>

      {open && (
        <div className="absolute left-0 sm:left-auto sm:right-0 mt-1.5 z-50 bg-bg-surface border border-border-subtle rounded-lg shadow-lg p-1.5 min-w-[200px] max-w-[calc(100vw-2rem)]">
          {!showCalendar ? (
            <div className="space-y-0.5">
              {OPTIONS.map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => applyPreset(opt.key)}
                  className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded text-xs transition-colors cursor-pointer ${
                    preset === opt.key
                      ? 'bg-accent-primary/10 text-accent-primary font-medium'
                      : 'text-text-primary hover:bg-bg-elevated'
                  }`}
                >
                  <span>{opt.label}</span>
                  {preset === opt.key && opt.key !== 'custom' && (
                    <Check className="w-3.5 h-3.5 shrink-0" />
                  )}
                </button>
              ))}
            </div>
          ) : (
            <div className="w-64 p-1.5">
              <div className="relative flex items-center justify-center mb-2">
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={prevMonth}
                    className="p-1 rounded hover:bg-bg-elevated text-text-secondary hover:text-text-primary cursor-pointer"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <span className="text-xs font-semibold text-text-primary px-1">
                    Tháng {viewMonth + 1}, {viewYear}
                  </span>
                  <button
                    type="button"
                    onClick={nextMonth}
                    className="p-1 rounded hover:bg-bg-elevated text-text-secondary hover:text-text-primary cursor-pointer"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    setShowCalendar(false);
                  }}
                  title="Đóng"
                  className="absolute right-0 p-1 rounded hover:bg-bg-elevated text-text-secondary hover:text-text-primary cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="grid grid-cols-7 mb-1">
                {WEEKDAYS.map((w) => (
                  <div key={w} className="text-center text-[10px] font-medium text-text-secondary py-1">
                    {w}
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-7 gap-y-0.5">
                {cells.map((iso, idx) => {
                  if (!iso) return <div key={`empty-${idx}`} />;
                  const dayNum = Number(iso.slice(8));
                  const isStart = iso === fromDate;
                  const isEnd = iso === toDate;
                  const isInRange = fromDate && rangeEnd && iso > fromDate && iso < rangeEnd;

                  return (
                    <button
                      key={iso}
                      type="button"
                      onClick={() => handleDayClick(iso)}
                      onMouseEnter={() => setHoverDate(iso)}
                      onMouseLeave={() => setHoverDate(null)}
                      className={`h-8 text-xs tabular-nums transition-colors cursor-pointer ${
                        isStart || isEnd
                          ? 'bg-accent-primary text-white font-semibold rounded-md'
                          : isInRange
                          ? 'bg-emerald-600/15 text-text-primary rounded-none'
                          : 'text-text-primary hover:bg-bg-elevated rounded-md'
                      }`}
                    >
                      {dayNum}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default DateRangePicker;
