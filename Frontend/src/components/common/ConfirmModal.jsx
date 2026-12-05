import React from 'react';
import { Modal } from './Modal';
import { Button } from './Button';

export const ConfirmModal = ({
  isOpen,
  onClose,
  onConfirm,
  title = 'Xác nhận',
  message = '',
  confirmLabel = 'Xác nhận',
  cancelLabel = 'Hủy',
  variant = 'destructive',
  loading = false,
}) => {
  return (
    <Modal
      isOpen={isOpen}
      onClose={() => {
        if (!loading) onClose?.();
      }}
      title={title}
      maxWidth="max-w-sm"
    >
      <div className="space-y-4">
        <p className="text-xs text-text-secondary leading-relaxed">{message}</p>
        <div className="flex items-center justify-end gap-2 pt-1">
          <Button type="button" variant="secondary" onClick={onClose} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button type="button" variant={variant} loading={loading} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
};

export default ConfirmModal;
