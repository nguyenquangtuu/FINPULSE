import React, {
  forwardRef,
  useState,
  useRef,
  useEffect,
  useLayoutEffect,
  useMemo,
  useCallback,
  Children,
  isValidElement,
} from 'react';
import { createPortal } from 'react-dom';
import { ChevronDown, Check, Plus } from 'lucide-react';

const flattenText = (node) => {
  if (node === null || node === undefined || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(flattenText).join('');
  if (isValidElement(node)) return flattenText(node.props?.children);
  return '';
};

const parseChildrenOptions = (children) => {
  const items = [];
  const walk = (nodes, groupLabel = null) => {
    Children.forEach(nodes, (child) => {
      if (!isValidElement(child)) return;
      if (child.type === React.Fragment) {
        walk(child.props.children, groupLabel);
        return;
      }
      if (child.type === 'optgroup') {
        walk(child.props.children, child.props.label || null);
        return;
      }
      if (child.type === 'option') {
        const label = flattenText(child.props.children);
        const value = child.props.value !== undefined ? String(child.props.value) : label;
        items.push({
          value,
          label,
          disabled: Boolean(child.props.disabled),
          group: groupLabel,
          isAction: value.startsWith('__ADD_'),
        });
      }
    });
  };
  walk(children);
  return items;
};

export const Select = forwardRef(
  (
    {
      label,
      error,
      options,
      placeholder,
      children,
      value,
      defaultValue,
      onChange,
      name,
      required = false,
      disabled = false,
      emptyText = 'Chưa có dữ liệu',
      className = '',
      containerClassName = '',
      id,
      ...rest
    },
    ref
  ) => {
    const [open, setOpen] = useState(false);
    const [highlightedIndex, setHighlightedIndex] = useState(-1);
    const [menuStyle, setMenuStyle] = useState(null);
    const [internalValue, setInternalValue] = useState(defaultValue ?? '');

    const triggerRef = useRef(null);
    const menuRef = useRef(null);

    // Sync forwarded ref to trigger button
    const setRefs = useCallback(
      (node) => {
        triggerRef.current = node;
        if (typeof ref === 'function') {
          ref(node);
        } else if (ref) {
          ref.current = node;
        }
      },
      [ref]
    );

    const isControlled = value !== undefined;
    const currentValue = isControlled ? String(value ?? '') : String(internalValue ?? '');

    const parsedOptions = useMemo(() => {
      const list = [];
      if (placeholder !== undefined && placeholder !== null) {
        list.push({
          value: '',
          label: placeholder,
          disabled: false,
          isPlaceholder: true,
          isAction: false,
        });
      }
      if (Array.isArray(options)) {
        options.forEach((opt) => {
          const val = opt.value !== undefined && opt.value !== null ? String(opt.value) : '';
          list.push({
            value: val,
            label: opt.label ?? val,
            disabled: Boolean(opt.disabled),
            isAction: Boolean(opt.isAction) || val.startsWith('__ADD_'),
            isPlaceholder: false,
          });
        });
      }
      if (children) {
        list.push(...parseChildrenOptions(children));
      }
      return list;
    }, [placeholder, options, children]);

    const regularOptions = useMemo(
      () => parsedOptions.filter((opt) => !opt.isAction),
      [parsedOptions]
    );
    const actionOptions = useMemo(
      () => parsedOptions.filter((opt) => opt.isAction),
      [parsedOptions]
    );
    const realDataCount = useMemo(
      () => regularOptions.filter((opt) => opt.value !== '').length,
      [regularOptions]
    );

    const orderedOptions = useMemo(
      () => [...regularOptions, ...actionOptions],
      [regularOptions, actionOptions]
    );

    const selectedOption = useMemo(
      () => parsedOptions.find((opt) => opt.value === currentValue && !opt.isAction),
      [parsedOptions, currentValue]
    );

    const displayLabel = selectedOption
      ? selectedOption.label
      : placeholder || parsedOptions[0]?.label || emptyText;

    const isShowingPlaceholder =
      !selectedOption || selectedOption.value === '' || selectedOption.isPlaceholder;

    const computePosition = useCallback(() => {
      if (!triggerRef.current) return null;
      const rect = triggerRef.current.getBoundingClientRect();
      const viewportH = window.innerHeight;
      const viewportW = window.innerWidth;
      const spaceBelow = viewportH - rect.bottom - 12;
      const spaceAbove = rect.top - 12;
      const estimatedHeight = Math.min(orderedOptions.length * 38 + 20, 248);

      const openAbove = spaceBelow < Math.min(estimatedHeight, 160) && spaceAbove > spaceBelow;
      const maxHeight = Math.max(120, Math.min(248, openAbove ? spaceAbove : spaceBelow));

      const width = Math.max(rect.width, 160);
      const left = Math.max(8, Math.min(rect.left, viewportW - width - 8));

      return {
        placement: openAbove ? 'up' : 'down',
        top: openAbove ? undefined : rect.bottom + 4,
        bottom: openAbove ? viewportH - rect.top + 4 : undefined,
        left,
        width: rect.width,
        minWidth: Math.min(width, viewportW - 16),
        maxHeight,
      };
    }, [orderedOptions.length]);

    const updatePosition = useCallback(() => {
      const next = computePosition();
      if (next) setMenuStyle(next);
    }, [computePosition]);

    const toggleOpen = useCallback(() => {
      if (disabled) return;
      setOpen((prev) => {
        if (!prev) {
          const next = computePosition();
          if (next) setMenuStyle(next);
          return true;
        }
        return false;
      });
    }, [disabled, computePosition]);

    useLayoutEffect(() => {
      if (!open) {
        setMenuStyle(null);
        return;
      }
      updatePosition();
    }, [open, updatePosition]);

    useEffect(() => {
      if (!open) return;

      const idx = orderedOptions.findIndex(
        (opt) => opt.value === currentValue && !opt.disabled && !opt.isAction
      );
      setHighlightedIndex(idx >= 0 ? idx : 0);

      const handleOutside = (e) => {
        if (
          triggerRef.current?.contains(e.target) ||
          menuRef.current?.contains(e.target)
        ) {
          return;
        }
        setOpen(false);
      };

      const handleReposition = (e) => {
        if (menuRef.current && e?.target && menuRef.current.contains(e.target)) {
          return;
        }
        updatePosition();
      };

      const handleKey = (e) => {
        if (e.key === 'Escape') {
          e.stopPropagation();
          setOpen(false);
          triggerRef.current?.focus();
        }
      };

      document.addEventListener('mousedown', handleOutside);
      document.addEventListener('touchstart', handleOutside, { passive: true });
      window.addEventListener('keydown', handleKey, true);
      window.addEventListener('resize', handleReposition);
      window.addEventListener('scroll', handleReposition, true);

      return () => {
        document.removeEventListener('mousedown', handleOutside);
        document.removeEventListener('touchstart', handleOutside);
        window.removeEventListener('keydown', handleKey, true);
        window.removeEventListener('resize', handleReposition);
        window.removeEventListener('scroll', handleReposition, true);
      };
    }, [open, updatePosition, orderedOptions, currentValue]);

    const handleSelect = (opt) => {
      if (opt.disabled) return;
      if (!isControlled && !opt.isAction) {
        setInternalValue(opt.value);
      }
      setOpen(false);
      onChange?.({
        target: {
          value: opt.value,
          name,
        },
      });
      triggerRef.current?.focus();
    };

    const handleTriggerKeyDown = (e) => {
      if (disabled) return;
      if (!open) {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          toggleOpen();
        }
        return;
      }

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setHighlightedIndex((prev) => {
          let next = prev + 1;
          while (next < orderedOptions.length && orderedOptions[next]?.disabled) next++;
          return next < orderedOptions.length ? next : prev;
        });
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setHighlightedIndex((prev) => {
          let next = prev - 1;
          while (next >= 0 && orderedOptions[next]?.disabled) next--;
          return next >= 0 ? next : prev;
        });
      } else if (e.key === 'Enter') {
        e.preventDefault();
        const item = orderedOptions[highlightedIndex];
        if (item && !item.disabled) {
          handleSelect(item);
        }
      } else if (e.key === 'Tab') {
        setOpen(false);
      }
    };

    const hasCustomTextSize = /\btext-(xs|sm|base|lg)\b/.test(className);
    const hasCustomHeight = /\bh-\d+/.test(className);
    const isSmallText = /\btext-xs\b/.test(className);

    return (
      <div className={`flex flex-col gap-1.5 ${containerClassName}`}>
        {label && (
          <label
            htmlFor={id}
            onClick={() => !disabled && triggerRef.current?.focus()}
            className="text-xs font-medium text-text-secondary select-none"
          >
            {label} {required && <span className="text-status-negative">*</span>}
          </label>
        )}

        <div className="relative">
          {/* Hidden input for native HTML5 required form validation */}
          {required && (
            <input
              type="text"
              tabIndex={-1}
              aria-hidden="true"
              required
              value={currentValue}
              onChange={() => {}}
              className="absolute inset-0 w-full h-full opacity-0 pointer-events-none -z-10"
            />
          )}

          <button
            ref={setRefs}
            id={id}
            type="button"
            disabled={disabled}
            aria-haspopup="listbox"
            aria-expanded={open}
            onClick={toggleOpen}
            onKeyDown={handleTriggerKeyDown}
            className={`w-full px-3 bg-bg-surface text-left border rounded transition-colors flex items-center justify-between gap-2 focus:outline-none ${
              hasCustomHeight ? '' : 'h-10 sm:h-9'
            } ${hasCustomTextSize ? '' : 'text-sm'} ${
              open
                ? 'border-accent-primary ring-2 ring-accent-primary/20'
                : error
                ? 'border-status-negative'
                : 'border-border-subtle hover:border-text-secondary/50 focus:border-accent-primary focus:ring-2 focus:ring-accent-primary/20'
            } ${
              disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'
            } ${className}`}
            {...rest}
          >
            <span
              className={`truncate ${
                isShowingPlaceholder ? 'text-text-secondary/75' : 'text-text-primary'
              }`}
            >
              {displayLabel}
            </span>
            <ChevronDown
              className={`w-4 h-4 text-text-secondary shrink-0 transition-transform duration-150 ${
                open ? 'rotate-180 text-accent-primary' : ''
              }`}
            />
          </button>
        </div>

        {error && <span className="text-xs text-status-negative">{error}</span>}

        {open &&
          menuStyle &&
          createPortal(
            <div
              ref={menuRef}
              role="listbox"
              style={{
                position: 'fixed',
                top: menuStyle.top !== undefined ? `${menuStyle.top}px` : undefined,
                bottom: menuStyle.bottom !== undefined ? `${menuStyle.bottom}px` : undefined,
                left: `${menuStyle.left}px`,
                width: `${menuStyle.width}px`,
                minWidth: `${menuStyle.minWidth}px`,
                maxHeight: `${menuStyle.maxHeight}px`,
              }}
              className={`z-[9999] bg-bg-surface border border-border-subtle rounded-lg shadow-xl py-1 overflow-y-auto ${
                menuStyle.placement === 'up' ? 'select-menu-up' : 'select-menu-down'
              } ${isSmallText ? 'text-xs' : 'text-sm'}`}
            >
              {regularOptions.map((opt, idx) => {
                const isSelected = opt.value === currentValue && opt.value !== '';
                const isPlaceholderSelected = opt.value === '' && currentValue === '';
                const isHighlighted = highlightedIndex === idx;
                const cleanLabel =
                  typeof opt.label === 'string' && opt.isAction
                    ? opt.label.replace(/^\+\s*/, '')
                    : opt.label;

                return (
                  <button
                    key={`${opt.value}-${idx}`}
                    type="button"
                    role="option"
                    aria-selected={isSelected || isPlaceholderSelected}
                    disabled={opt.disabled}
                    onMouseEnter={() => setHighlightedIndex(idx)}
                    onClick={() => handleSelect(opt)}
                    className={`w-full px-3 py-2.5 sm:py-2 text-left flex items-center justify-between gap-2 transition-colors ${
                      opt.disabled
                        ? 'opacity-50 cursor-not-allowed text-text-secondary'
                        : isSelected || isPlaceholderSelected
                        ? 'bg-accent-primary/10 text-accent-primary font-medium cursor-pointer'
                        : isHighlighted
                        ? 'bg-bg-elevated text-text-primary cursor-pointer'
                        : opt.value === ''
                        ? 'text-text-secondary hover:bg-bg-elevated cursor-pointer'
                        : 'text-text-primary hover:bg-bg-elevated cursor-pointer'
                    }`}
                  >
                    <span className="truncate">{cleanLabel}</span>
                    {(isSelected || isPlaceholderSelected) && opt.value !== '' && (
                      <Check className="w-3.5 h-3.5 text-accent-primary shrink-0" />
                    )}
                  </button>
                );
              })}

              {regularOptions.length === 0 && (
                <div className="px-3 py-2 text-xs text-text-secondary/80 italic">
                  {emptyText}
                </div>
              )}

              {actionOptions.length > 0 && (
                <div className="border-t border-border-subtle mt-1 pt-1">
                  {actionOptions.map((opt, actionIdx) => {
                    const globalIdx = regularOptions.length + actionIdx;
                    const isHighlighted = highlightedIndex === globalIdx;
                    const cleanLabel =
                      typeof opt.label === 'string'
                        ? opt.label.replace(/^\+\s*/, '')
                        : opt.label;

                    return (
                      <button
                        key={`${opt.value}-${actionIdx}`}
                        type="button"
                        role="option"
                        aria-selected={false}
                        onMouseEnter={() => setHighlightedIndex(globalIdx)}
                        onClick={() => handleSelect(opt)}
                        className={`w-full px-3 py-2.5 sm:py-2 text-left flex items-center gap-1.5 font-medium text-accent-primary transition-colors cursor-pointer ${
                          isHighlighted ? 'bg-accent-primary/15' : 'hover:bg-accent-primary/10'
                        }`}
                      >
                        <Plus className="w-3.5 h-3.5 shrink-0" />
                        <span className="truncate">{cleanLabel}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>,
            document.body
          )}
      </div>
    );
  }
);

Select.displayName = 'Select';
