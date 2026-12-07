import React, { useState, useEffect } from 'react';
import {
  Plus,
  Edit2,
  RotateCcw,
  EyeOff,
  Check,
} from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { useNotifications } from '../../contexts/NotificationContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { CategoryColumnsSkeleton } from '../../components/common/Skeleton';

const PRESET_COLORS = [
  '#247A61', // Emerald
  '#EF4444', // Red
  '#3B82F6', // Blue
  '#F59E0B', // Amber
  '#8B5CF6', // Purple
  '#EC4899', // Pink
  '#10B981', // Green
  '#14B8A6', // Teal
  '#6366F1', // Indigo
  '#64748B', // Slate
];

export const Categories = () => {
  const { user } = useAuth();
  const { showToast } = useNotifications();
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('ALL'); // 'ALL' | 'EXPENSE' | 'INCOME' | 'ARCHIVED'
  const [modalOpen, setModalOpen] = useState(false);
  const [editingCategory, setEditingCategory] = useState(null);
  const [archiveTarget, setArchiveTarget] = useState(null);
  const [archiving, setArchiving] = useState(false);
  const [archiveError, setArchiveError] = useState('');

  // Form states
  const [name, setName] = useState('');
  const [type, setType] = useState('EXPENSE');
  const [parentId, setParentId] = useState('');
  const [color, setColor] = useState('#247A61');
  const [icon, setIcon] = useState('folder');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const loadCategories = async () => {
    setLoading(true);
    try {
      const res = await api.get('/api/categories?format=tree&include_archived=true');
      setCategories(res.data || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCategories();
  }, []);

  const openCreateModal = (parent = null, defaultType = 'EXPENSE') => {
    setEditingCategory(null);
    setName('');
    setType(parent ? parent.type : defaultType);
    setParentId(parent ? parent.category_id : '');
    setColor(parent ? parent.color : '#247A61');
    setIcon('folder');
    setError('');
    setModalOpen(true);
  };

  const openEditModal = (cat) => {
    setEditingCategory(cat);
    setName(cat.name);
    setType(cat.type);
    setParentId(cat.parent_id || '');
    setColor(cat.color || '#247A61');
    setIcon(cat.icon || 'folder');
    setError('');
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Vui lòng nhập tên danh mục');
      return;
    }

    setSubmitting(true);
    setError('');

    try {
      if (editingCategory) {
        // Update existing category
        await api.put(`/api/categories/${editingCategory.category_id}`, {
          name: name.trim(),
          color,
          icon,
          parent_id: parentId || null,
        });
      } else {
        // Create new category
        await api.post('/api/categories', {
          name: name.trim(),
          type,
          color,
          icon,
          parent_id: parentId || null,
        });
      }
      setModalOpen(false);
      setName('');
      setEditingCategory(null);
      showToast(editingCategory ? 'Đã cập nhật danh mục' : 'Đã tạo danh mục mới');
      loadCategories();
    } catch (err) {
      setError(err.message || 'Lỗi lưu thông tin danh mục');
    } finally {
      setSubmitting(false);
    }
  };

  const handleArchive = (cat) => {
    setArchiveError('');
    setArchiveTarget(cat);
  };

  const confirmArchive = async () => {
    if (!archiveTarget || archiving) return;
    setArchiving(true);
    setArchiveError('');
    try {
      await api.delete(`/api/categories/${archiveTarget.category_id}`);
      setArchiveTarget(null);
      showToast('Đã ẩn danh mục');
      loadCategories();
    } catch (err) {
      setArchiveError(err.message || 'Không thể ẩn danh mục này');
    } finally {
      setArchiving(false);
    }
  };

  const handleRestore = async (cat) => {
    try {
      await api.post(`/api/categories/${cat.category_id}/restore`);
      showToast('Đã khôi phục danh mục');
      loadCategories();
    } catch (err) {
      showToast('Không thể khôi phục danh mục', err.message || 'Thất bại', 'ERROR');
    }
  };

  // Separate active and archived categories (including archived subcategories)
  const activeCategories = categories
    .filter((c) => !c.is_archived)
    .map((c) => ({
      ...c,
      children: (c.children || []).filter((sub) => !sub.is_archived),
    }));

  const archivedCategories = categories.flatMap((c) => {
    const archivedChildren = (c.children || []).filter((sub) => sub.is_archived);
    return c.is_archived ? [c, ...archivedChildren] : archivedChildren;
  });

  const activeExpense = activeCategories.filter((c) => c.type === 'EXPENSE');
  const activeIncome = activeCategories.filter((c) => c.type === 'INCOME');

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text-primary">
            Danh mục
          </h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Quản lý danh mục thu chi và phân cấp nhóm.
          </p>
        </div>
        <Button
          variant="primary"
          size="sm"
          icon={Plus}
          className="self-start sm:self-auto"
          onClick={() => openCreateModal()}
        >
          Tạo danh mục mới
        </Button>
      </div>

      {/* Filter Tabs */}
      <div className="flex border-b border-border-subtle text-xs gap-5 overflow-x-auto no-scrollbar">
        <button
          type="button"
          onClick={() => setActiveTab('ALL')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            activeTab === 'ALL'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Tất cả ({activeCategories.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('EXPENSE')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            activeTab === 'EXPENSE'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Chi tiêu ({activeExpense.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('INCOME')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            activeTab === 'INCOME'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Thu nhập ({activeIncome.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('ARCHIVED')}
          className={`pb-2.5 font-medium border-b-2 transition-colors cursor-pointer whitespace-nowrap ${
            activeTab === 'ARCHIVED'
              ? 'border-accent-primary text-accent-primary font-semibold'
              : 'border-transparent text-text-secondary hover:text-text-primary'
          }`}
        >
          Đã ẩn ({archivedCategories.length})
        </button>
      </div>

      {/* Main Content Area */}
      {loading ? (
        <CategoryColumnsSkeleton singleColumn={activeTab !== 'ALL'} />
      ) : activeTab === 'ARCHIVED' ? (
        /* Archived Categories View */
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary flex items-center gap-2">
              <EyeOff className="w-4 h-4 text-text-secondary" />
              Danh mục đã ẩn
            </h2>
          </div>

          {archivedCategories.length === 0 ? (
            <div className="py-12 text-center text-xs text-text-secondary">
              Không có danh mục nào đang bị ẩn.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {archivedCategories.map((cat) => (
                <div
                  key={cat.category_id}
                  className="flex items-center justify-between gap-3 p-3.5 rounded-lg border border-border-subtle bg-bg-main/40 hover:bg-bg-elevated/50 transition-colors"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0 opacity-60"
                      style={{ backgroundColor: cat.color }}
                    />
                    <div className="truncate">
                      <span className="text-xs font-medium text-text-primary/80">
                        {cat.name}
                      </span>
                      <span className="block text-[11px] text-text-secondary">
                        {cat.type === 'INCOME' ? 'Khoản thu' : 'Khoản chi'}
                      </span>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRestore(cat)}
                    title="Khôi phục danh mục này"
                    className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border border-border-subtle bg-bg-surface hover:bg-bg-elevated text-xs font-medium text-text-primary transition-colors shrink-0 cursor-pointer"
                  >
                    <RotateCcw className="w-3.5 h-3.5 text-accent-primary" />
                    <span>Khôi phục</span>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        /* Active Categories Grid */
        <div className={`grid grid-cols-1 ${activeTab === 'ALL' ? 'md:grid-cols-2' : ''} gap-6 items-start`}>
          {/* Expenses Column */}
          {(activeTab === 'ALL' || activeTab === 'EXPENSE') && (
            <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-text-primary flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-status-negative" />
                  Danh mục Chi Tiêu
                </h2>
                <button
                  onClick={() => openCreateModal(null, 'EXPENSE')}
                  className="text-text-secondary hover:text-accent-primary p-1 rounded hover:bg-bg-elevated transition-colors cursor-pointer"
                  title="Thêm danh mục chi tiêu"
                >
                  <Plus className="w-4 h-4" />
                </button>
              </div>

              <div className="space-y-2.5">
                {activeExpense.map((cat) => (
                  <div
                    key={cat.category_id}
                    className="border border-border-subtle rounded p-3 bg-bg-elevated/30 hover:border-border-subtle/80 transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span
                          className="w-3.5 h-3.5 rounded-full shrink-0 shadow-xs"
                          style={{ backgroundColor: cat.color }}
                        />
                        <span className="text-xs font-semibold text-text-primary truncate">
                          {cat.name}
                        </span>
                      </div>

                      {/* Actions */}
                      <div className="flex items-center gap-0.5 sm:gap-1 shrink-0">
                        <button
                          type="button"
                          onClick={() => openCreateModal(cat, 'EXPENSE')}
                          className="text-text-secondary hover:text-accent-primary p-2 sm:p-1.5 rounded hover:bg-bg-surface cursor-pointer transition-colors"
                          title="Thêm danh mục con thuộc mục này"
                        >
                          <Plus className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => openEditModal(cat)}
                          className="text-text-secondary hover:text-text-primary p-2 sm:p-1.5 rounded hover:bg-bg-surface cursor-pointer transition-colors"
                          title="Chỉnh sửa tên và màu sắc"
                        >
                          <Edit2 className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleArchive(cat)}
                          className="text-text-secondary hover:text-status-negative p-2 sm:p-1.5 rounded hover:bg-bg-surface cursor-pointer transition-colors"
                          title="Ẩn danh mục này"
                        >
                          <EyeOff className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* Subcategories (Children) */}
                    {cat.children && cat.children.length > 0 && (
                      <div className="mt-2 ml-1.5 pl-3.5 sm:pl-4 border-l border-border-subtle space-y-1">
                        {cat.children.map((sub) => (
                          <div
                            key={sub.category_id}
                            className="flex items-center justify-between gap-2 text-xs py-1.5 px-2 rounded hover:bg-bg-surface group transition-colors"
                          >
                            <div className="flex items-center gap-2 min-w-0">
                              <span
                                className="w-2.5 h-2.5 rounded-full shadow-xs shrink-0"
                                style={{ backgroundColor: sub.color || cat.color }}
                              />
                              <span className="text-text-primary font-medium truncate">{sub.name}</span>
                            </div>

                            <div className="flex items-center gap-0.5 sm:gap-1 shrink-0 sm:opacity-80 sm:group-hover:opacity-100">
                              <button
                                type="button"
                                onClick={() => openEditModal(sub)}
                                className="text-text-secondary hover:text-text-primary p-2 sm:p-1 rounded hover:bg-bg-elevated cursor-pointer"
                                title="Chỉnh sửa"
                              >
                                <Edit2 className="w-3.5 h-3.5 sm:w-3 sm:h-3" />
                              </button>
                              <button
                                type="button"
                                onClick={() => handleArchive(sub)}
                                className="text-text-secondary hover:text-status-negative p-2 sm:p-1 rounded hover:bg-bg-elevated cursor-pointer"
                                title="Ẩn danh mục"
                              >
                                <EyeOff className="w-3.5 h-3.5 sm:w-3 sm:h-3" />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Income Column */}
          {(activeTab === 'ALL' || activeTab === 'INCOME') && (
            <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-text-primary flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-status-positive" />
                  Danh mục Thu Nhập
                </h2>
                <button
                  onClick={() => openCreateModal(null, 'INCOME')}
                  className="text-text-secondary hover:text-accent-primary p-1 rounded hover:bg-bg-elevated transition-colors cursor-pointer"
                  title="Thêm danh mục thu nhập"
                >
                  <Plus className="w-4 h-4" />
                </button>
              </div>

              <div className="space-y-2.5">
                {activeIncome.map((cat) => (
                  <div
                    key={cat.category_id}
                    className="border border-border-subtle rounded p-3 bg-bg-elevated/30 hover:border-border-subtle/80 transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span
                          className="w-3.5 h-3.5 rounded-full shrink-0 shadow-xs"
                          style={{ backgroundColor: cat.color }}
                        />
                        <span className="text-xs font-semibold text-text-primary truncate">
                          {cat.name}
                        </span>
                      </div>

                      {/* Actions */}
                      <div className="flex items-center gap-0.5 sm:gap-1 shrink-0">
                        <button
                          type="button"
                          onClick={() => openCreateModal(cat, 'INCOME')}
                          className="text-text-secondary hover:text-accent-primary p-2 sm:p-1.5 rounded hover:bg-bg-surface cursor-pointer transition-colors"
                          title="Thêm danh mục con"
                        >
                          <Plus className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => openEditModal(cat)}
                          className="text-text-secondary hover:text-text-primary p-2 sm:p-1.5 rounded hover:bg-bg-surface cursor-pointer transition-colors"
                          title="Chỉnh sửa"
                        >
                          <Edit2 className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleArchive(cat)}
                          className="text-text-secondary hover:text-status-negative p-2 sm:p-1.5 rounded hover:bg-bg-surface cursor-pointer transition-colors"
                          title="Ẩn danh mục"
                        >
                          <EyeOff className="w-4 h-4 sm:w-3.5 sm:h-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* Subcategories (Children) */}
                    {cat.children && cat.children.length > 0 && (
                      <div className="mt-2 ml-1.5 pl-3.5 sm:pl-4 border-l border-border-subtle space-y-1">
                        {cat.children.map((sub) => (
                          <div
                            key={sub.category_id}
                            className="flex items-center justify-between gap-2 text-xs py-1.5 px-2 rounded hover:bg-bg-surface group transition-colors"
                          >
                            <div className="flex items-center gap-2 min-w-0">
                              <span
                                className="w-2.5 h-2.5 rounded-full shadow-xs shrink-0"
                                style={{ backgroundColor: sub.color || cat.color }}
                              />
                              <span className="text-text-primary font-medium truncate">{sub.name}</span>
                            </div>

                            <div className="flex items-center gap-0.5 sm:gap-1 shrink-0 sm:opacity-80 sm:group-hover:opacity-100">
                              <button
                                type="button"
                                onClick={() => openEditModal(sub)}
                                className="text-text-secondary hover:text-text-primary p-2 sm:p-1 rounded hover:bg-bg-elevated cursor-pointer"
                                title="Chỉnh sửa"
                              >
                                <Edit2 className="w-3.5 h-3.5 sm:w-3 sm:h-3" />
                              </button>
                              <button
                                type="button"
                                onClick={() => handleArchive(sub)}
                                className="text-text-secondary hover:text-status-negative p-2 sm:p-1 rounded hover:bg-bg-elevated cursor-pointer"
                                title="Ẩn danh mục"
                              >
                                <EyeOff className="w-3.5 h-3.5 sm:w-3 sm:h-3" />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingCategory ? 'Chỉnh sửa danh mục' : 'Tạo danh mục mới'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <div className="p-3 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {error}
            </div>
          )}

          {!editingCategory && (
            <Select
              label="Loại giao dịch"
              value={type}
              onChange={(e) => {
                setType(e.target.value);
                setParentId('');
              }}
            >
              <option value="EXPENSE">Chi tiêu</option>
              <option value="INCOME">Thu nhập</option>
            </Select>
          )}

          <Input
            label="Tên danh mục"
            placeholder="Nhập tên danh mục"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />

          <Select
            label="Danh mục cha"
            value={parentId}
            onChange={(e) => setParentId(e.target.value)}
          >
            <option value="">Không có</option>
            {activeCategories
              .filter(
                (c) =>
                  c.type === type &&
                  (!editingCategory || c.category_id !== editingCategory.category_id)
              )
              .map((c) => (
                <option key={c.category_id} value={c.category_id}>
                  {c.name}
                </option>
              ))}
          </Select>

          {/* Color Picker with Preset Palettes */}
          <div>
            <label className="text-xs font-medium text-text-secondary block mb-1.5">
              Màu sắc
            </label>
            <div className="flex flex-wrap items-center gap-2.5 mb-2">
              {PRESET_COLORS.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  aria-label={`Chọn màu ${preset}`}
                  onClick={() => setColor(preset)}
                  className={`w-8 h-8 sm:w-7 sm:h-7 rounded-full cursor-pointer transition-transform flex items-center justify-center ${
                    color.toLowerCase() === preset.toLowerCase()
                      ? 'scale-110 ring-2 ring-accent-primary ring-offset-2'
                      : 'hover:scale-105'
                  }`}
                  style={{ backgroundColor: preset }}
                >
                  {color.toLowerCase() === preset.toLowerCase() && (
                    <Check className="w-3.5 h-3.5 text-white" />
                  )}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={color}
                onChange={(e) => setColor(e.target.value)}
                className="w-8 h-8 p-0.5 border border-border-subtle rounded cursor-pointer bg-bg-surface"
              />
              <span className="text-xs font-mono text-text-secondary">{color}</span>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              {editingCategory ? 'Lưu thay đổi' : 'Tạo danh mục'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Archive Confirmation Modal */}
      <Modal
        isOpen={Boolean(archiveTarget)}
        onClose={() => {
          if (!archiving) setArchiveTarget(null);
        }}
        title="Ẩn danh mục"
        maxWidth="max-w-sm"
      >
        <div className="space-y-4">
          <p className="text-xs text-text-secondary leading-relaxed">
            Bạn có chắc muốn ẩn danh mục{' '}
            <span className="font-semibold text-text-primary">{archiveTarget?.name}</span>?
            Danh mục sẽ tạm ẩn khỏi biểu mẫu nhập giao dịch, lịch sử giao dịch cũ vẫn được giữ nguyên.
          </p>

          {archiveError && (
            <div className="p-2.5 rounded bg-status-negative/10 border border-status-negative/30 text-xs text-status-negative">
              {archiveError}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-1">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setArchiveTarget(null)}
              disabled={archiving}
            >
              Hủy
            </Button>
            <Button
              type="button"
              variant="primary"
              loading={archiving}
              onClick={confirmArchive}
            >
              Ẩn danh mục
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
