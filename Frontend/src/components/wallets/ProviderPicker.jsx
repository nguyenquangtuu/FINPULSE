import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Search, Check, PencilLine, X, ChevronDown } from 'lucide-react';
import { ProviderLogo } from './ProviderLogo';
import { normalizeText } from '../../services/accountCatalog';

/**
 * Bộ chọn Ngân hàng / Ví điện tử dạng "select có tìm kiếm".
 *
 * - Đóng: chỉ chiếm đúng 1 dòng (cao bằng ô Input) cho form gọn.
 * - Bấm vào trigger mới xổ panel: ô tìm kiếm + danh sách có logo, cuộn được.
 * - Hỗ trợ bàn phím (↑ ↓ Enter Esc) và tự đóng khi bấm ra ngoài.
 */
export const ProviderPicker = ({
  providers = [],
  value = '',
  onSelect,
  onManual,
  placeholder = 'Chọn ngân hàng',
  searchPlaceholder = 'Tìm ngân hàng...',
  emptyText = 'Không tìm thấy ngân hàng phù hợp',
  manualLabel = 'Không có trong danh sách? Tự nhập tên',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);

  const wrapperRef = useRef(null);
  const searchRef = useRef(null);
  const optionRefs = useRef([]);

  const selected = useMemo(
    () => providers.find((provider) => provider.token === value) || null,
    [providers, value]
  );

  const filtered = useMemo(() => {
    const needle = normalizeText(keyword);
    if (!needle) return providers;
    return providers.filter((provider) =>
      [provider.shortName, provider.name, provider.code, provider.bin]
        .map(normalizeText)
        .some((field) => field.includes(needle))
    );
  }, [providers, keyword]);

  const showGroups = !keyword.trim();
  const popular = showGroups ? filtered.filter((provider) => provider.popular) : [];
  const others = showGroups ? filtered.filter((provider) => !provider.popular) : filtered;
  const hasResults = filtered.length > 0;
  const hasGroups = popular.length > 0 && others.length > 0;

  /* Đóng panel -> reset trạng thái tìm kiếm */
  useEffect(() => {
    if (!isOpen) {
      setKeyword('');
      setActiveIndex(0);
    }
  }, [isOpen]);

  /* Đóng khi bấm ra ngoài */
  useEffect(() => {
    if (!isOpen) return undefined;
    const handlePointerDown = (event) => {
      if (!wrapperRef.current?.contains(event.target)) setIsOpen(false);
    };
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('touchstart', handlePointerDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('touchstart', handlePointerDown);
    };
  }, [isOpen]);

  /* Mở panel -> focus ô tìm kiếm & đặt highlight vào mục đang chọn */
  useEffect(() => {
    if (!isOpen) return undefined;
    const currentIndex = providers.findIndex((provider) => provider.token === value);
    setActiveIndex(currentIndex > 0 ? currentIndex : 0);
    const timer = window.setTimeout(() => searchRef.current?.focus(), 0);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  /* Gõ từ khóa mới -> highlight lại từ đầu */
  useEffect(() => {
    setActiveIndex(0);
  }, [keyword]);

  /* Giữ mục đang highlight trong vùng nhìn thấy */
  useEffect(() => {
    if (!isOpen) return;
    const node = optionRefs.current[activeIndex];
    node?.scrollIntoView?.({ block: 'nearest' });
  }, [isOpen, activeIndex]);

  const close = () => setIsOpen(false);

  const choose = (provider) => {
    onSelect?.(provider);
    close();
  };

  const handleKeyDown = (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!hasResults) return;
      const step = event.key === 'ArrowDown' ? 1 : -1;
      setActiveIndex((prev) => (prev + step + filtered.length) % filtered.length);
      return;
    }
    if (event.key === 'Enter') {
      event.preventDefault();
      if (hasResults) choose(filtered[activeIndex]);
      return;
    }
    if (event.key === 'Escape') {
      // Chặn để không đóng luôn Modal bao ngoài
      event.preventDefault();
      event.stopPropagation();
      close();
    }
  };

  const renderRow = (provider) => {
    const index = filtered.indexOf(provider);
    const isSelected = provider.token === value;
    const isActive = index === activeIndex;
    return (
      <button
        key={provider.token}
        ref={(node) => {
          optionRefs.current[index] = node;
        }}
        type="button"
        role="option"
        aria-selected={isSelected}
        onMouseEnter={() => setActiveIndex(index)}
        onClick={() => choose(provider)}
        className={`w-full px-2.5 py-2 rounded-md flex items-center gap-2.5 text-left transition-colors cursor-pointer ${
          isSelected
            ? 'bg-accent-primary/10 ring-1 ring-accent-primary/40'
            : isActive
              ? 'bg-bg-elevated'
              : 'hover:bg-bg-elevated'
        }`}
      >
        <ProviderLogo provider={provider} size="sm" />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-medium text-text-primary truncate">
            {provider.shortName}
          </span>
          {provider.name && provider.name !== provider.shortName && (
            <span className="block text-[11px] text-text-secondary truncate">{provider.name}</span>
          )}
        </span>
        {isSelected && <Check className="w-4 h-4 text-accent-primary shrink-0" />}
      </button>
    );
  };

  return (
    <div ref={wrapperRef} className="relative">
      {/* Trigger: chỉ chiếm 1 dòng, giống các ô Select/Input khác */}
      <button
        type="button"
        role="combobox"
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        onClick={() => setIsOpen((prev) => !prev)}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown' && !isOpen) {
            event.preventDefault();
            setIsOpen(true);
          }
        }}
        className={`w-full h-9 pl-2 pr-2 flex items-center gap-2 text-sm text-left bg-bg-surface border rounded transition-colors cursor-pointer focus:outline-none focus:ring-2 focus:ring-accent-primary/20 ${
          isOpen
            ? 'border-accent-primary ring-2 ring-accent-primary/20'
            : 'border-border-subtle hover:border-text-secondary/50'
        }`}
      >
        {selected ? (
          <>
            <ProviderLogo provider={selected} size="xs" />
            <span className="min-w-0 flex-1 truncate font-medium text-text-primary">
              {selected.shortName}
            </span>
          </>
        ) : (
          <span className="min-w-0 flex-1 truncate pl-1 text-text-secondary/70">{placeholder}</span>
        )}

        {selected && (
          <span
            role="button"
            tabIndex={-1}
            aria-label="Bỏ chọn"
            title="Bỏ chọn"
            onClick={(event) => {
              event.stopPropagation();
              onSelect?.(null);
              setKeyword('');
            }}
            className="p-0.5 rounded text-text-secondary hover:text-text-primary hover:bg-bg-elevated cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
          </span>
        )}

        <ChevronDown
          className={`w-3.5 h-3.5 shrink-0 text-text-secondary transition-transform ${
            isOpen ? 'rotate-180' : ''
          }`}
        />
      </button>

      {/* Panel xổ xuống */}
      {isOpen && (
        <div className="absolute left-0 right-0 z-30 mt-1 rounded-md border border-border-subtle bg-bg-surface shadow-xl overflow-hidden">
          <div className="relative border-b border-border-subtle">
            <Search className="w-3.5 h-3.5 text-text-secondary absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              ref={searchRef}
              type="text"
              value={keyword}
              onChange={(event) => setKeyword(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={searchPlaceholder}
              aria-autocomplete="list"
              className="w-full h-9 pl-8 pr-2 text-sm bg-transparent text-text-primary placeholder:text-text-secondary/60 border-0 rounded-none focus:outline-none focus:ring-0"
            />
          </div>

          <div role="listbox" className="max-h-56 overflow-y-auto p-1">
            {popular.length > 0 && (
              <p className="px-2.5 pt-1 pb-1 text-[10px] font-semibold uppercase tracking-wide text-text-secondary">
                Phổ biến
              </p>
            )}
            {popular.map(renderRow)}

            {others.length > 0 && (
              <p
                className={`px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wide text-text-secondary ${
                  hasGroups ? 'pt-2' : 'pt-1'
                }`}
              >
                {showGroups ? 'Tất cả' : 'Kết quả tìm kiếm'}
              </p>
            )}
            {others.map(renderRow)}

            {!hasResults && (
              <p className="px-2.5 py-3 text-xs text-text-secondary/80 italic">{emptyText}</p>
            )}
          </div>

          {onManual && (
            <button
              type="button"
              onClick={() => {
                close();
                onManual();
              }}
              className="w-full px-3 py-2 flex items-center gap-1.5 text-xs font-medium text-accent-primary border-t border-border-subtle hover:bg-bg-elevated transition-colors cursor-pointer"
            >
              <PencilLine className="w-3.5 h-3.5" />
              {manualLabel}
            </button>
          )}
        </div>
      )}
    </div>
  );
};

export default ProviderPicker;