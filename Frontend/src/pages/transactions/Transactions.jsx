import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Plus,
  Search,
  Edit2,
  Trash2,
  FileText,
  Wallet,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import api from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { formatCurrency, formatDate } from '../../utils/formatters';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { Badge } from '../../components/common/Badge';
import { ConfirmModal } from '../../components/common/ConfirmModal';
import { DateRangePicker } from '../../components/common/DateRangePicker';
import { MobileCardsSkeleton, TableRowsSkeleton } from '../../components/common/Skeleton';
import { TransactionModal } from './TransactionModal';

export const Transactions = () => {
  const { user } = useAuth();
  const { showToast } = useNotifications();
  const [searchParams, setSearchParams] = useSearchParams();
  const [transactions, setTransactions] = useState([]);
  const [categories, setCategories] = useState([]);
  const [wallets, setWallets] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const limit = 15;

  const [typeFilter, setTypeFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [walletFilter, setWalletFilter] = useState(() => searchParams.get('wallet_id') || '');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [keyword, setKeyword] = useState(() => searchParams.get('keyword') || '');
  const [debouncedKeyword, setDebouncedKeyword] = useState(() => searchParams.get('keyword') || '');
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [selectedTx, setSelectedTx] = useState(null);
  const [highlightedTxId, setHighlightedTxId] = useState('');
  const [deleteTargetId, setDeleteTargetId] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadMetaData = async () => {
    try {
      const [cRes, wRes] = await Promise.all([
        api.get('/api/categories?format=flat&include_archived=true'),
        api.get('/api/finance/wallets?include_archived=true'),
      ]);
      setCategories(cRes.data || []);
      setWallets(wRes.data?.wallets || []);
    } catch (e) {
      console.error(e);
    }
  };

  const loadTransactions = async (signal) => {
    setLoading(true);
    try {
      const params = {
        page,
        limit,
      };
      if (typeFilter) params.type = typeFilter;
      if (categoryFilter) params.category_id = categoryFilter;
      if (walletFilter) params.wallet_id = walletFilter;
      if (fromDate) params.from_date = `${fromDate}T00:00:00`;
      if (toDate) params.to_date = `${toDate}T23:59:59`;
      if (debouncedKeyword.trim()) params.keyword = debouncedKeyword.trim();

      const res = await api.get('/api/finance/transactions', { params, signal });
      if (signal?.aborted) return;
      setTransactions(res.data.items || []);
      setTotal(res.data.total || 0);
    } catch (err) {
      if (!signal?.aborted && err?.code !== 'ERR_CANCELED') {
        showToast('Không thể tải sổ giao dịch', err.message || 'Thất bại', 'ERROR');
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  };

  useEffect(() => {
    loadMetaData();
  }, []);

  // Định vị và làm nổi bật đúng giao dịch khi điều hướng từ trang Ứng dụng liên kết (?tx=<id>)
  useEffect(() => {
    const txId = searchParams.get('tx');
    if (!txId) return;
    let cancelled = false;
    (async () => {
      try {
        const res = await api.get(`/api/finance/transactions/${txId}`);
        if (cancelled || !res?.data) return;
        const tx = res.data;
        if (tx.wallet_id) setWalletFilter(tx.wallet_id);
        const dayStr = String(tx.transaction_date || '').slice(0, 10);
        if (/^\d{4}-\d{2}-\d{2}$/.test(dayStr)) {
          setFromDate(dayStr);
          setToDate(dayStr);
        }
        setPage(1);
        setHighlightedTxId(txId);
      } catch {
        showToast('Không tìm thấy giao dịch', 'Giao dịch này có thể đã bị xóa khỏi Sổ thu chi.', 'INFO');
      } finally {
        if (!cancelled) {
          const next = new URLSearchParams(searchParams);
          next.delete('tx');
          setSearchParams(next, { replace: true });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [searchParams]);

  useEffect(() => {
    if (!highlightedTxId || loading) return;
    const el = document.querySelector(`[data-tx-id="${highlightedTxId}"]`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    const timer = setTimeout(() => setHighlightedTxId(''), 6000);
    return () => clearTimeout(timer);
  }, [highlightedTxId, loading, transactions]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedKeyword(keyword);
      setPage(1);
    }, 350);
    return () => clearTimeout(timer);
  }, [keyword]);

  useEffect(() => {
    if (fromDate && !toDate) return undefined;
    const controller = new AbortController();
    loadTransactions(controller.signal);
    return () => controller.abort();
  }, [page, typeFilter, categoryFilter, walletFilter, fromDate, toDate, debouncedKeyword]);

  const handleSearch = (e) => {
    e.preventDefault();
    if (page === 1) {
      loadTransactions();
    } else {
      setPage(1);
    }
  };

  const handleDelete = (id) => {
    setDeleteTargetId(id);
  };

  const confirmDelete = async () => {
    if (!deleteTargetId || deleting) return;
    setDeleting(true);
    try {
      await api.delete(`/api/finance/transactions/${deleteTargetId}`);
      setDeleteTargetId(null);
      showToast('Đã xóa giao dịch');
      loadTransactions();
    } catch (err) {
      showToast('Không thể xóa giao dịch', err.message || 'Thất bại', 'ERROR');
    } finally {
      setDeleting(false);
    }
  };

  const handleViewAttachment = async (attachmentId) => {
    try {
      const res = await api.get(`/api/attachments/${attachmentId}/url`);
      const url = res.data?.presigned_url;
      if (url) {
        window.open(url, '_blank');
      } else {
        showToast('Không tìm thấy tệp chứng từ', '', 'ERROR');
      }
    } catch (err) {
      showToast('Không thể mở tệp đính kèm', err.message || 'Lỗi', 'ERROR');
    }
  };

  const catMap = categories.reduce((acc, c) => {
    acc[c.category_id] = c;
    return acc;
  }, {});

  const walletMap = wallets.reduce((acc, w) => {
    acc[w.wallet_id] = w;
    return acc;
  }, {});

  const totalPages = Math.ceil(total / limit) || 1;

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Giao dịch
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Ghi nhận và tra cứu các khoản thu, chi và chuyển khoản.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            icon={Plus}
            onClick={() => {
              setSelectedTx(null);
              setModalOpen(true);
            }}
          >
            Thêm giao dịch
          </Button>
        </div>
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-3.5 space-y-2.5 text-xs">
        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-2.5">
          <div className="relative w-full md:w-80 shrink-0">
            <Search className="w-4 h-4 text-text-secondary absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              placeholder="Tìm kiếm theo ghi chú..."
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              className="w-full h-10 sm:h-9 pl-8 pr-3 text-base sm:text-xs bg-bg-surface text-text-primary border border-border-subtle rounded transition-colors focus:outline-none focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20"
            />
          </div>

          <div className="grid grid-cols-2 sm:flex sm:flex-wrap sm:items-center gap-2">
            <Select
              value={typeFilter}
              onChange={(e) => {
                setTypeFilter(e.target.value);
                setPage(1);
              }}
              containerClassName="w-full sm:w-36"
              className="w-full h-10 sm:h-9 text-xs"
            >
              <option value="">Tất cả loại</option>
              <option value="EXPENSE">Chi tiêu</option>
              <option value="INCOME">Thu nhập</option>
              <option value="TRANSFER">Chuyển tiền</option>
            </Select>

            <Select
              value={walletFilter}
              onChange={(e) => {
                setWalletFilter(e.target.value);
                setPage(1);
              }}
              containerClassName="w-full sm:w-40"
              className="w-full h-10 sm:h-9 text-xs"
            >
              <option value="">Tất cả ví</option>
              {wallets.map((w) => (
                <option key={w.wallet_id} value={w.wallet_id}>
                  {w.name}
                </option>
              ))}
            </Select>

            <Select
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value);
                setPage(1);
              }}
              containerClassName="w-full sm:w-44"
              className="w-full h-10 sm:h-9 text-xs"
            >
              <option value="">Tất cả danh mục</option>
              {categories.map((c) => (
                <option key={c.category_id} value={c.category_id}>
                  {c.name}
                </option>
              ))}
            </Select>

            <DateRangePicker
              className="w-full sm:w-auto"
              fromDate={fromDate}
              toDate={toDate}
              onChange={(from, to) => {
                setFromDate(from);
                setToDate(to);
                setPage(1);
              }}
            />

            {(typeFilter || categoryFilter || walletFilter || fromDate || toDate || keyword) && (
              <button
                type="button"
                onClick={() => {
                  setTypeFilter('');
                  setCategoryFilter('');
                  setWalletFilter('');
                  setFromDate('');
                  setToDate('');
                  setKeyword('');
                  setPage(1);
                }}
                className="col-span-2 sm:col-span-1 h-9 px-2 text-xs text-accent-primary hover:underline font-medium cursor-pointer text-left sm:text-center"
              >
                Xóa lọc
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Data List (Mobile Cards + Desktop Table) */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg overflow-hidden shadow-xs">
        {/* Mobile Card View */}
        <div className="md:hidden divide-y divide-border-subtle">
          {loading ? (
            <MobileCardsSkeleton rows={5} />
          ) : transactions.length === 0 ? (
            <div className="py-12 px-4 text-center text-xs text-text-secondary">
              Không tìm thấy giao dịch nào phù hợp với bộ lọc.
            </div>
          ) : (
            transactions.map((tx) => {
              const isTransfer = tx.type === 'TRANSFER';
              const isIncome = tx.type === 'INCOME';
              const cat = catMap[tx.category_id];
              const fromW = walletMap[tx.wallet_id];
              const toW = walletMap[tx.to_wallet_id];

              const isHighlighted = highlightedTxId === tx.transaction_id;
              return (
                <div
                  key={tx.transaction_id}
                  data-tx-id={tx.transaction_id}
                  className={`p-3.5 space-y-2 transition-colors ${
                    isHighlighted ? 'bg-accent-primary/10 ring-1 ring-inset ring-accent-primary/60' : ''
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        {isTransfer ? (
                          <Badge variant="info">Chuyển tiền</Badge>
                        ) : (
                          <Badge variant={isIncome ? 'positive' : 'negative'}>
                            {isIncome ? 'Thu nhập' : 'Chi tiêu'}
                          </Badge>
                        )}
                        <span className="text-[11px] text-text-secondary">
                          {formatDate(tx.transaction_date, true)}
                        </span>
                      </div>

                      <div className="mt-1.5 text-xs font-semibold text-text-primary flex items-center gap-1.5 truncate">
                        {isTransfer ? (
                          <span className="text-accent-primary truncate">
                            {fromW?.name || 'Ví'} ➔ {toW?.name || 'Ví'}
                          </span>
                        ) : (
                          <>
                            <span
                              className="w-2 h-2 rounded-full shrink-0"
                              style={{ backgroundColor: cat?.color || '#94A3B8' }}
                            />
                            <span className="truncate">{cat?.name || 'Chưa phân loại'}</span>
                          </>
                        )}
                      </div>
                    </div>

                    <div
                      className={`text-sm font-bold tabular-nums whitespace-nowrap ${
                        isTransfer
                          ? 'text-text-primary'
                          : isIncome
                          ? 'text-status-positive'
                          : 'text-status-negative'
                      }`}
                    >
                      {isTransfer ? '⇄ ' : isIncome ? '+' : '-'}
                      {formatCurrency(tx.amount, user?.currency)}
                    </div>
                  </div>

                  {tx.note && (
                    <p className="text-xs text-text-secondary line-clamp-2">
                      {tx.note}
                    </p>
                  )}

                  <div className="flex items-center justify-between pt-1 text-[11px] text-text-secondary">
                    <div className="flex items-center gap-2 min-w-0">
                      {!isTransfer && (
                        <span className="inline-flex items-center gap-1 truncate">
                          <Wallet className="w-3 h-3 shrink-0" />
                          <span className="truncate">{fromW?.name || 'Ví mặc định'}</span>
                        </span>
                      )}
                      {tx.attachment_id && (
                        <button
                          onClick={() => handleViewAttachment(tx.attachment_id)}
                          className="inline-flex items-center gap-1 text-accent-primary hover:underline cursor-pointer shrink-0"
                        >
                          <FileText className="w-3 h-3" /> Chứng từ
                        </button>
                      )}
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedTx(tx);
                          setModalOpen(true);
                        }}
                        className="p-2 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer"
                        title="Chỉnh sửa giao dịch"
                      >
                        <Edit2 className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(tx.transaction_id)}
                        className="p-2 rounded text-text-secondary hover:text-status-negative hover:bg-status-negative/10 transition-colors cursor-pointer"
                        title="Xóa giao dịch"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Desktop Table View */}
        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-bg-elevated border-b border-border-subtle text-text-secondary uppercase text-[11px] font-semibold tracking-wider">
              <tr>
                <th className="py-3 px-4">Ngày giao dịch</th>
                <th className="py-3 px-4">Loại</th>
                <th className="py-3 px-4">Ví tiền</th>
                <th className="py-3 px-4">Danh mục</th>
                <th className="py-3 px-4">Ghi chú</th>
                <th className="py-3 px-4">Chứng từ</th>
                <th className="py-3 px-4 text-right">Số tiền</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {loading ? (
                <TableRowsSkeleton rows={6} columns={8} />
              ) : transactions.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-text-secondary">
                    Không tìm thấy giao dịch nào phù hợp với bộ lọc.
                  </td>
                </tr>
              ) : (
                transactions.map((tx) => {
                  const isTransfer = tx.type === 'TRANSFER';
                  const isIncome = tx.type === 'INCOME';
                  const cat = catMap[tx.category_id];
                  const fromW = walletMap[tx.wallet_id];
                  const toW = walletMap[tx.to_wallet_id];

                  const isHighlighted = highlightedTxId === tx.transaction_id;
                  return (
                    <tr
                      key={tx.transaction_id}
                      data-tx-id={tx.transaction_id}
                      className={`transition-colors ${
                        isHighlighted
                          ? 'bg-accent-primary/10 ring-1 ring-inset ring-accent-primary/60'
                          : 'hover:bg-bg-elevated/60'
                      }`}
                    >
                      {/* Date */}
                      <td className="py-3 px-4 text-text-secondary whitespace-nowrap">
                        {formatDate(tx.transaction_date, true)}
                      </td>

                      {/* Type */}
                      <td className="py-3 px-4 whitespace-nowrap">
                        {isTransfer ? (
                          <Badge variant="info">Chuyển tiền</Badge>
                        ) : (
                          <Badge variant={isIncome ? 'positive' : 'negative'}>
                            {isIncome ? 'Thu nhập' : 'Chi tiêu'}
                          </Badge>
                        )}
                      </td>

                      {/* Wallet */}
                      <td className="py-3 px-4 whitespace-nowrap text-text-primary">
                        {isTransfer ? (
                          <span className="font-medium text-text-primary flex items-center gap-1 text-xs">
                            {fromW?.name || 'Ví'} &rarr; {toW?.name || 'Ví'}
                          </span>
                        ) : (
                          <span className="text-text-secondary">
                            {fromW?.name || 'Ví mặc định'}
                          </span>
                        )}
                      </td>

                      {/* Category */}
                      <td className="py-3 px-4 whitespace-nowrap font-medium text-text-primary">
                        {isTransfer ? (
                          <span className="text-text-secondary/50">&mdash;</span>
                        ) : !tx.category_id && String(tx.note || '').startsWith('[Điều chỉnh số dư]') ? (
                          <span className="text-text-secondary italic">Đối soát số dư</span>
                        ) : (
                          <span className="flex items-center gap-1.5">
                            <span
                              className="w-2 h-2 rounded-full"
                              style={{ backgroundColor: cat?.color || '#94A3B8' }}
                            />
                            {cat?.name || 'Chưa phân loại'}
                          </span>
                        )}
                      </td>

                      {/* Note */}
                      <td className="py-3 px-4 max-w-xs truncate text-text-primary">
                        {tx.note || '—'}
                      </td>

                      {/* Attachment */}
                      <td className="py-3 px-4 whitespace-nowrap">
                        {tx.attachment_id ? (
                          <button
                            onClick={() => handleViewAttachment(tx.attachment_id)}
                            className="inline-flex items-center gap-1 text-[11px] text-accent-primary hover:underline cursor-pointer"
                          >
                            <FileText className="w-3.5 h-3.5" /> Chứng từ
                          </button>
                        ) : (
                          <span className="text-text-secondary/50">—</span>
                        )}
                      </td>

                      {/* Amount */}
                      <td
                        className={`py-3 px-4 text-right font-semibold tabular-nums whitespace-nowrap ${
                          isTransfer
                            ? 'text-text-primary'
                            : isIncome
                            ? 'text-status-positive'
                            : 'text-status-negative'
                        }`}
                      >
                        {isTransfer ? '⇄ ' : isIncome ? '+' : '-'}{formatCurrency(tx.amount, user?.currency)}
                      </td>

                      {/* Actions */}
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        <button
                          onClick={() => {
                            setSelectedTx(tx);
                            setModalOpen(true);
                          }}
                          className="p-1 rounded text-text-secondary hover:text-accent-primary hover:bg-accent-primary/10 transition-colors cursor-pointer mr-1.5"
                          title="Chỉnh sửa giao dịch"
                        >
                          <Edit2 className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDelete(tx.transaction_id)}
                          className="p-1 rounded text-text-secondary hover:text-status-negative hover:bg-status-negative/10 transition-colors cursor-pointer"
                          title="Xóa giao dịch"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        {totalPages > 1 && (
          <div className="p-3 border-t border-border-subtle flex items-center justify-end gap-2 text-xs text-text-secondary">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              title="Trang trước"
              aria-label="Trang trước"
              className="p-2 sm:p-1.5 rounded border border-border-subtle bg-bg-surface text-text-secondary hover:text-text-primary hover:bg-bg-elevated disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-semibold text-text-primary tabular-nums px-1">
              {page} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              title="Trang sau"
              aria-label="Trang sau"
              className="p-2 sm:p-1.5 rounded border border-border-subtle bg-bg-surface text-text-secondary hover:text-text-primary hover:bg-bg-elevated disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>

      {/* Transaction Modal */}
      <TransactionModal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        onSuccess={() => {
          loadMetaData();
          loadTransactions();
        }}
        initialData={selectedTx}
      />

      <ConfirmModal
        isOpen={Boolean(deleteTargetId)}
        onClose={() => setDeleteTargetId(null)}
        onConfirm={confirmDelete}
        title="Xóa giao dịch"
        message="Bạn có chắc chắn muốn xóa giao dịch này? Số tiền sẽ được hoàn trả về ví và cập nhật lại hạn mức ngân sách."
        confirmLabel="Xóa giao dịch"
        loading={deleting}
      />
    </div>
  );
};
