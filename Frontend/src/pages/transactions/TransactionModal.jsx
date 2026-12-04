import React, { useState, useEffect, useRef } from 'react';
import { Modal } from '../../components/common/Modal';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { CurrencyInput } from '../../components/common/CurrencyInput';
import { Select } from '../../components/common/Select';
import { WalletFormModal } from '../../components/wallets/WalletFormModal';
import { TransferWalletFields } from '../../components/wallets/TransferWalletFields';
import { Upload, CheckCircle2, ArrowRightLeft, Plus } from 'lucide-react';
import api from '../../services/api';
import { formatCurrency } from '../../utils/formatters';
import { getIdempotencyKey } from '../../utils/idempotency';

const ADD_WALLET_OPTION = '__ADD_WALLET__';
const ADD_CATEGORY_OPTION = '__ADD_CATEGORY__';

export const TransactionModal = ({ isOpen, onClose, onSuccess, initialData = null }) => {
  const [type, setType] = useState('EXPENSE'); // 'EXPENSE' | 'INCOME' | 'TRANSFER'
  const [amount, setAmount] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [walletId, setWalletId] = useState('');
  const [toWalletId, setToWalletId] = useState('');
  const [transactionDate, setTransactionDate] = useState(new Date().toISOString().slice(0, 10));
  const [note, setNote] = useState('');
  const [categories, setCategories] = useState([]);
  const [wallets, setWallets] = useState([]);
  const [attachmentFile, setAttachmentFile] = useState(null);
  const [attachmentId, setAttachmentId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const createAttempt = useRef(null);

  // Quick-add wallet modal state
  const [walletModalOpen, setWalletModalOpen] = useState(false);
  const [walletTarget, setWalletTarget] = useState('source'); // 'source' | 'destination'

  // Quick-add category modal state
  const [categoryModalOpen, setCategoryModalOpen] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState('');
  const [creatingCategory, setCreatingCategory] = useState(false);
  const [categoryError, setCategoryError] = useState('');

  const loadWallets = async () => {
    const wRes = await api.get('/api/finance/wallets');
    const wList = wRes.data?.wallets || [];
    setWallets(wList);
    return wList;
  };

  useEffect(() => {
    const loadData = async () => {
      try {
        const [cRes, wList] = await Promise.all([
          api.get('/api/categories?format=flat'),
          loadWallets(),
        ]);
        setCategories(cRes.data || []);

        if (!initialData) {
          const defaultW = wList.find((w) => w.is_default) || wList[0];
          if (defaultW) {
            setWalletId(defaultW.wallet_id);
            const secondW = wList.find((w) => w.wallet_id !== defaultW.wallet_id);
            setToWalletId(secondW ? secondW.wallet_id : '');
          } else {
            setWalletId('');
            setToWalletId('');
          }
        }
      } catch (err) {
        console.error('Error loading modal data:', err);
      }
    };

    if (isOpen) {
      loadData();
      if (initialData) {
        setType(initialData.type || 'EXPENSE');
        setAmount(initialData.amount ? String(initialData.amount) : '');
        setCategoryId(initialData.category_id || '');
        setWalletId(initialData.wallet_id || '');
        setToWalletId(initialData.to_wallet_id || '');
        setTransactionDate(
          initialData.transaction_date
            ? String(initialData.transaction_date).slice(0, 10)
            : new Date().toISOString().slice(0, 10)
        );
        setNote(initialData.note || '');
        setAttachmentId(initialData.attachment_id || null);
        setAttachmentFile(null);
      } else {
        setType('EXPENSE');
        setAmount('');
        setCategoryId('');
        setTransactionDate(new Date().toISOString().slice(0, 10));
        setNote('');
        setAttachmentFile(null);
        setAttachmentId(null);
      }
      setError('');
    }
  }, [isOpen, initialData]);

  const openQuickWalletModal = (target) => {
    setWalletTarget(target);
    setWalletModalOpen(true);
  };

  const handleWalletCreated = async (createdWallet) => {
    try {
      const wList = await loadWallets();
      const newId = createdWallet?.wallet_id;
      if (newId) {
        if (walletTarget === 'destination') {
          setToWalletId(newId);
          if (!walletId) {
            const other = wList.find((w) => w.wallet_id !== newId);
            if (other) setWalletId(other.wallet_id);
          }
        } else {
          setWalletId(newId);
          if (!toWalletId || toWalletId === newId) {
            const other = wList.find((w) => w.wallet_id !== newId);
            if (other) setToWalletId(other.wallet_id);
          }
        }
      }
    } catch (err) {
      console.error('Error refreshing wallets:', err);
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!newCategoryName.trim()) {
      setCategoryError('Vui lòng nhập tên danh mục');
      return;
    }

    setCreatingCategory(true);
    setCategoryError('');
    try {
      const res = await api.post('/api/categories', {
        name: newCategoryName.trim(),
        type: type === 'INCOME' ? 'INCOME' : 'EXPENSE',
        color: type === 'INCOME' ? '#10B981' : '#247A61',
        icon: 'folder',
      });
      const created = res.data;
      const cRes = await api.get('/api/categories?format=flat');
      setCategories(cRes.data || []);
      if (created?.category_id) {
        setCategoryId(created.category_id);
      }
      setNewCategoryName('');
      setCategoryModalOpen(false);
    } catch (err) {
      setCategoryError(err.message || 'Không thể tạo danh mục mới');
    } finally {
      setCreatingCategory(false);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (file.size > 10 * 1024 * 1024) {
      setError('Tệp đính kèm không được vượt quá 10MB (BR-08)');
      return;
    }

    setAttachmentFile(file);
    const formData = new FormData();
    formData.append('file', file);

    try {
      setLoading(true);
      const res = await api.post('/api/attachments/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setAttachmentId(res.data.attachment_id);
      setError('');
    } catch (err) {
      setError('Lỗi tải tệp chứng từ: ' + (err.message || 'Thất bại'));
      setAttachmentFile(null);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!amount || Number(amount) <= 0) {
      setError('Số tiền phát sinh bắt buộc phải lớn hơn 0 (BR-04)');
      return;
    }

    if (type === 'TRANSFER') {
      if (!walletId || !toWalletId) {
        setError('Vui lòng chọn ví nguồn và ví đích');
        return;
      }
      if (walletId === toWalletId) {
        setError('Ví nguồn và ví đích không được trùng nhau');
        return;
      }
    } else {
      if (!categoryId) {
        setError('Vui lòng chọn danh mục thu chi');
        return;
      }
    }

    setLoading(true);
    try {
      if (type === 'TRANSFER') {
        const payload = {
          from_wallet_id: walletId,
          to_wallet_id: toWalletId,
          amount: Number(amount),
          note: note.trim() || undefined,
          transaction_date: `${transactionDate}T12:00:00`,
        };
        await api.post('/api/finance/transfers', payload, {
          headers: {
            'Idempotency-Key': getIdempotencyKey(createAttempt, payload),
          },
        });
      } else {
        const payload = {
          type,
          amount: Number(amount),
          category_id: categoryId,
          wallet_id: walletId || undefined,
          transaction_date: `${transactionDate}T12:00:00`,
          note,
          attachment_id: attachmentId,
        };

        if (initialData?.transaction_id) {
          await api.put(`/api/finance/transactions/${initialData.transaction_id}`, payload);
        } else {
          await api.post('/api/finance/transactions', payload, {
            headers: {
              'Idempotency-Key': getIdempotencyKey(createAttempt, payload),
            },
          });
        }
      }

      createAttempt.current = null;
      onSuccess?.();
      onClose();
    } catch (err) {
      setError(err.message || 'Không thể lưu giao dịch. Vui lòng thử lại.');
    } finally {
      setLoading(false);
    }
  };

  const filteredCategories = categories.filter((c) => c.type === type);

  const getWalletOptions = (target) => [
    ...wallets.map((w) => ({
      value: w.wallet_id,
      label: `${w.name} (${formatCurrency(w.balance, 'VND')})`,
      disabled: type === 'TRANSFER' && target === 'destination' && w.wallet_id === walletId,
    })),
    { value: ADD_WALLET_OPTION, label: '+ Thêm Ví mới...' },
  ];

  const renderWalletField = ({
    label,
    value,
    onValueChange,
    target,
    showQuickAdd,
    isRequired = false,
  }) => {
    const emptyPlaceholder =
      wallets.length === 0
        ? '-- Chưa có ví nào --'
        : target === 'destination' && wallets.length < 2
        ? '-- Chưa có ví đích --'
        : '-- Chọn ví --';

    return (
      <div>
        <label className="text-xs font-medium text-text-secondary mb-1.5 block">
          {label} {isRequired && <span className="text-status-negative">*</span>}
        </label>
        <div className="flex items-center gap-2">
          <Select
            containerClassName="flex-1 min-w-0"
            className="w-full"
            value={value}
            required={isRequired}
            emptyText="Chưa có ví tài chính nào"
            onChange={(e) => {
              if (e.target.value === ADD_WALLET_OPTION) {
                openQuickWalletModal(target);
                return;
              }
              onValueChange(e.target.value);
            }}
            placeholder={!value ? emptyPlaceholder : undefined}
            options={getWalletOptions(target)}
          />
          {showQuickAdd && (
            <button
              type="button"
              onClick={() => openQuickWalletModal(target)}
              className="h-9 px-3 shrink-0 inline-flex items-center gap-1.5 text-xs font-medium rounded border border-dashed border-accent-primary/60 bg-accent-primary/10 text-accent-primary hover:bg-accent-primary/15 transition-colors cursor-pointer"
              title="Thêm ví mới để dễ quản lý nguồn tiền"
            >
              <Plus className="w-3.5 h-3.5" />
              Thêm Ví
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <>
      <Modal
        isOpen={isOpen}
        onClose={() => {
          if (!walletModalOpen && !categoryModalOpen) onClose();
        }}
        title={
          initialData
            ? 'Chỉnh sửa giao dịch'
            : type === 'TRANSFER'
            ? 'Chuyển tiền giữa các ví'
            : 'Ghi chép giao dịch mới'
        }
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {error}
            </div>
          )}

          {/* 3-Way Type Toggle: Chi - Thu - Chuyển */}
          {!initialData && (
            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                Loại giao dịch
              </label>
              <div className="grid grid-cols-3 gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setType('EXPENSE');
                    setCategoryId('');
                  }}
                  className={`py-2 px-2 text-xs font-semibold rounded border transition-colors cursor-pointer ${
                    type === 'EXPENSE'
                      ? 'bg-status-negative/15 text-status-negative border-status-negative/40 font-bold'
                      : 'bg-bg-elevated text-text-secondary border-border-subtle hover:bg-border-subtle/50'
                  }`}
                >
                  Chi Tiêu (-)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setType('INCOME');
                    setCategoryId('');
                  }}
                  className={`py-2 px-2 text-xs font-semibold rounded border transition-colors cursor-pointer ${
                    type === 'INCOME'
                      ? 'bg-status-positive/15 text-status-positive border-status-positive/40 font-bold'
                      : 'bg-bg-elevated text-text-secondary border-border-subtle hover:bg-border-subtle/50'
                  }`}
                >
                  Thu Nhập (+)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setType('TRANSFER');
                    setCategoryId('');
                  }}
                  className={`py-2 px-2 text-xs font-semibold rounded border transition-colors cursor-pointer flex items-center justify-center gap-1 ${
                    type === 'TRANSFER'
                      ? 'bg-accent-primary/15 text-accent-primary border-accent-primary/40 font-bold'
                      : 'bg-bg-elevated text-text-secondary border-border-subtle hover:bg-border-subtle/50'
                  }`}
                >
                  <ArrowRightLeft className="w-3.5 h-3.5" />
                  Chuyển Tiền
                </button>
              </div>
            </div>
          )}

          {/* Chuyển tiền: cặp ví nguồn → đích nằm trên MỘT hàng và đặt TRÊN phần số tiền */}
          {type === 'TRANSFER' && (
            <TransferWalletFields
              wallets={wallets}
              fromWalletId={walletId}
              toWalletId={toWalletId}
              onFromChange={(nextId) => {
                setWalletId(nextId);
                if (nextId === toWalletId) {
                  const other = wallets.find((w) => w.wallet_id !== nextId);
                  setToWalletId(other ? other.wallet_id : '');
                }
              }}
              onToChange={setToWalletId}
              onQuickAdd={openQuickWalletModal}
              amount={amount}
              required
            />
          )}

          {/* Amount Input with VNĐ Formatting */}
          <CurrencyInput
            label="Số tiền giao dịch (VNĐ)"
            placeholder="Ví dụ: 50.000"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            quickPresets
            required
          />

          {/* Source Wallet Selector (chỉ dùng cho Chi tiêu / Thu nhập) */}
          {type !== 'TRANSFER' &&
            renderWalletField({
              label: type === 'INCOME' ? 'Ví nhận tiền' : 'Ví chi tiêu',
              value: walletId,
              onValueChange: setWalletId,
              target: 'source',
              showQuickAdd: wallets.length === 0,
            })}

          {/* Category Select (Only for INCOME or EXPENSE) */}
          {type !== 'TRANSFER' && (
            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                Danh mục thu chi <span className="text-status-negative">*</span>
              </label>
              <div className="flex items-center gap-2">
                <Select
                  containerClassName="flex-1 min-w-0"
                  className="w-full"
                  value={categoryId}
                  onChange={(e) => {
                    if (e.target.value === ADD_CATEGORY_OPTION) {
                      setCategoryError('');
                      setNewCategoryName('');
                      setCategoryModalOpen(true);
                      return;
                    }
                    setCategoryId(e.target.value);
                  }}
                  required
                >
                  <option value="">
                    {filteredCategories.length === 0 ? '-- Chưa có danh mục nào --' : '-- Chọn danh mục --'}
                  </option>
                  {filteredCategories.map((c) => (
                    <option key={c.category_id} value={c.category_id}>
                      {c.parent_id ? `↳ ${c.name}` : c.name}
                    </option>
                  ))}
                  <option value={ADD_CATEGORY_OPTION}>+ Thêm danh mục mới...</option>
                </Select>
                {filteredCategories.length === 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setCategoryError('');
                      setNewCategoryName('');
                      setCategoryModalOpen(true);
                    }}
                    className="h-9 px-3 shrink-0 inline-flex items-center gap-1.5 text-xs font-medium rounded border border-dashed border-accent-primary/60 bg-accent-primary/10 text-accent-primary hover:bg-accent-primary/15 transition-colors cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Thêm danh mục
                  </button>
                )}
              </div>
            </div>
          )}

          {/* Date Input */}
          <Input
            label="Ngày giao dịch"
            type="date"
            value={transactionDate}
            onChange={(e) => setTransactionDate(e.target.value)}
            required
          />

          {/* Note Input */}
          <Input
            label="Ghi chú chi tiết"
            placeholder={
              type === 'TRANSFER'
                ? 'Ví dụ: Nạp ví MoMo, Rút tiền ATM...'
                : 'Ví dụ: Cà phê sáng với đồng nghiệp...'
            }
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />

          {/* Attachment Upload (for Income/Expense) */}
          {type !== 'TRANSFER' && (
            <div>
              <label className="text-xs font-medium text-text-secondary mb-1.5 block">
                Hóa đơn chứng từ đính kèm (JPEG, PNG, PDF &le; 10MB)
              </label>
              <div className="flex items-center gap-2">
                <label className="flex-1 flex items-center justify-center gap-2 px-3 py-2 text-xs border border-dashed border-border-subtle hover:border-accent-primary rounded bg-bg-elevated cursor-pointer transition-colors">
                  <Upload className="w-4 h-4 text-accent-primary" />
                  <span className="text-text-secondary truncate">
                    {attachmentFile ? attachmentFile.name : 'Tải lên ảnh hoặc tệp chứng từ đính kèm'}
                  </span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,application/pdf"
                    className="hidden"
                    onChange={handleFileUpload}
                  />
                </label>
                {attachmentId && (
                  <span className="p-2 text-status-positive" title="Đã tải lên MinIO S3 an toàn">
                    <CheckCircle2 className="w-5 h-5" />
                  </span>
                )}
              </div>
            </div>
          )}

          {/* Actions */}
          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" onClick={onClose}>
              Hủy bỏ
            </Button>
            <Button type="submit" variant="primary" loading={loading}>
              {initialData
                ? 'Cập nhật giao dịch'
                : type === 'TRANSFER'
                ? 'Xác nhận chuyển tiền'
                : 'Ghi nhận giao dịch'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Quick Create Wallet Modal */}
      <WalletFormModal
        isOpen={walletModalOpen}
        onClose={() => setWalletModalOpen(false)}
        onSuccess={handleWalletCreated}
        defaultIsDefault={wallets.length === 0}
      />

      {/* Quick Create Category Modal */}
      <Modal
        isOpen={categoryModalOpen}
        onClose={() => setCategoryModalOpen(false)}
        title={`Thêm danh mục ${type === 'INCOME' ? 'Thu nhập' : 'Chi tiêu'} mới`}
        maxWidth="max-w-sm"
      >
        <form onSubmit={handleCreateCategory} className="space-y-4">
          {categoryError && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {categoryError}
            </div>
          )}
          <Input
            label="Tên danh mục"
            placeholder={type === 'INCOME' ? 'Ví dụ: Lương, Thưởng...' : 'Ví dụ: Ăn uống, Di chuyển...'}
            value={newCategoryName}
            onChange={(e) => setNewCategoryName(e.target.value)}
            required
          />
          <div className="flex items-center justify-end gap-2 pt-3 border-t border-border-subtle">
            <Button type="button" variant="secondary" onClick={() => setCategoryModalOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={creatingCategory}>
              Tạo danh mục
            </Button>
          </div>
        </form>
      </Modal>
    </>
  );
};

export default TransactionModal;
