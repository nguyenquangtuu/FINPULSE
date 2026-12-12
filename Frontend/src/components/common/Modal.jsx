import React, { useEffect, useId, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';

// Global stack of open modals so nested modals (e.g. Quick-Add Wallet inside TransactionModal)
// layer cleanly, lock background scroll once, and only close the topmost dialog on Escape.
const openModalStack = [];
let savedBodyOverflow = null;

export const Modal = ({
  isOpen,
  onClose,
  title,
  children,
  maxWidth = 'max-w-md',
  dialogClassName = '',
  scrollableBody = true,
}) => {
  const modalId = useId();
  const [stackIndex, setStackIndex] = useState(0);

  useEffect(() => {
    if (!isOpen) return undefined;

    if (openModalStack.length === 0 && typeof document !== 'undefined') {
      savedBodyOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
    }

    if (!openModalStack.includes(modalId)) {
      openModalStack.push(modalId);
    }
    setStackIndex(Math.max(0, openModalStack.indexOf(modalId)));

    return () => {
      const idx = openModalStack.indexOf(modalId);
      if (idx !== -1) openModalStack.splice(idx, 1);

      if (openModalStack.length === 0 && typeof document !== 'undefined') {
        document.body.style.overflow = savedBodyOverflow ?? '';
        savedBodyOverflow = null;
      }
    };
  }, [isOpen, modalId]);

  useEffect(() => {
    if (!isOpen) return undefined;

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        const topModalId = openModalStack[openModalStack.length - 1];
        if (topModalId === modalId) {
          e.stopPropagation();
          onClose();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, modalId, onClose]);

  if (!isOpen) return null;

  const zIndex = 60 + stackIndex * 10;
  const isNested = stackIndex > 0;

  const dialog = (
    <div
      style={{ zIndex }}
      className="fixed inset-0 flex items-end sm:items-center justify-center p-0 sm:p-4"
      role="dialog"
      aria-modal="true"
    >
      {/* Backdrop */}
      <div
        className={`fixed inset-0 ${
          isNested ? 'bg-black/35' : 'bg-black/50 backdrop-blur-xs'
        } transition-opacity`}
        onClick={onClose}
      />

      {/* Modal Dialog (Bottom sheet on mobile, 10px rounded dialog on desktop) */}
      <div
        className={`relative w-full ${maxWidth} ${dialogClassName} bg-bg-surface border border-border-subtle rounded-t-2xl sm:rounded-xl shadow-xl overflow-hidden z-10 animate-in flex flex-col max-h-[92dvh] sm:max-h-[88vh] transition-[max-width] duration-200`}
      >
        {/* Mobile Bottom-Sheet Handle */}
        <div className="sm:hidden w-10 h-1 rounded-full bg-border-subtle mx-auto mt-2.5 shrink-0" />

        {/* Header */}
        <div className="flex items-center justify-between gap-3 px-4 sm:px-6 pt-3.5 sm:pt-5 pb-3 shrink-0 border-b border-border-subtle/60">
          <h3 className="text-base sm:text-lg font-semibold text-text-primary leading-snug line-clamp-2">
            {title}
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại"
            className="text-text-secondary hover:text-text-primary p-2 -mr-1.5 rounded-md hover:bg-bg-elevated transition-colors cursor-pointer shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div
          className={
            scrollableBody
              ? 'px-4 sm:px-6 pt-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] sm:pb-6 overflow-y-auto overscroll-contain flex-1'
              : 'flex flex-col flex-1 min-h-0 overflow-hidden'
          }
        >
          {children}
        </div>
      </div>
    </div>
  );

  return typeof document !== 'undefined' ? createPortal(dialog, document.body) : dialog;
};
