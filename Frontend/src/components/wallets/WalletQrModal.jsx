import React, { useEffect, useState } from 'react';
import { AlertCircle, QrCode } from 'lucide-react';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { maskAccountNumber, sanitizeAccountNumber } from '../../services/accountCatalog';
import { buildVietQrPayload } from '../../utils/vietqr';

export const WalletQrModal = ({ wallet, provider, onClose, onEdit }) => {
  const [qrImage, setQrImage] = useState('');
  const [generating, setGenerating] = useState(false);
  const [qrError, setQrError] = useState('');
  const accountNumber = sanitizeAccountNumber(wallet?.account_number);
  const hasBank = provider?.kind === 'bank' && /^\d{6}$/.test(provider.bin || '');
  const hasAccount = /^\d{4,25}$/.test(accountNumber);

  useEffect(() => {
    setQrImage('');
    setQrError('');
    if (!wallet || !hasBank || !hasAccount) {
      setGenerating(false);
      return undefined;
    }

    let active = true;
    setGenerating(true);

    let payload;
    try {
      payload = buildVietQrPayload(provider.bin, accountNumber);
    } catch (error) {
      console.error('Unable to build VietQR payment payload:', error);
      setQrError('Thông tin ngân hàng hoặc số tài khoản không hợp lệ.');
      setGenerating(false);
      return undefined;
    }

    import('qrcode')
      .then(({ default: QRCode }) =>
        QRCode.toDataURL(payload, {
          errorCorrectionLevel: 'M',
          margin: 2,
          width: 280,
          color: { dark: '#111827', light: '#FFFFFF' },
        })
      )
      .then((image) => {
        if (active) setQrImage(image);
      })
      .catch((error) => {
        console.error('Unable to render VietQR payment code:', error);
        if (active) setQrError('Không thể tạo mã QR. Vui lòng thử lại.');
      })
      .finally(() => {
        if (active) setGenerating(false);
      });

    return () => {
      active = false;
    };
  }, [wallet, provider, hasBank, hasAccount, accountNumber]);

  const setupMessage = !hasBank
    ? 'Chưa xác định được ngân hàng. Hãy chỉnh sửa ví và chọn ngân hàng từ danh sách.'
    : 'Ví chưa có đầy đủ số tài khoản. Hãy bổ sung số tài khoản để tạo mã QR.';

  return (
    <Modal
      isOpen={Boolean(wallet)}
      onClose={onClose}
      title="Mã QR nhận chuyển khoản"
      maxWidth="max-w-sm"
    >
      <div className="flex flex-col items-center text-center">
        {!hasBank || !hasAccount ? (
          <>
            <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-status-warning/10 text-status-warning">
              <AlertCircle className="h-5 w-5" />
            </div>
            <p className="text-sm text-text-primary">{setupMessage}</p>
            <Button
              variant="primary"
              size="sm"
              className="mt-4"
              onClick={() => onEdit?.(wallet)}
            >
              Cập nhật thông tin ví
            </Button>
          </>
        ) : qrError ? (
          <div className="flex items-center gap-2 rounded-md border border-status-negative/30 bg-status-negative/10 p-3 text-left text-xs text-status-negative">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{qrError}</span>
          </div>
        ) : generating ? (
          <p className="py-12 text-xs text-text-secondary">Đang tạo mã QR...</p>
        ) : qrImage ? (
          <>
            <img
              src={qrImage}
              alt={`Mã QR nhận chuyển khoản ${provider.shortName}`}
              className="h-64 w-64 rounded-lg border border-border-subtle bg-white p-2"
            />
            <div className="mt-3 flex items-center gap-1.5 text-sm font-semibold text-text-primary">
              <QrCode className="h-4 w-4 text-accent-primary" />
              {provider.shortName}
            </div>
            <p className="mt-1 text-xs text-text-secondary">
              Tài khoản {maskAccountNumber(accountNumber)}
            </p>
            <p className="mt-3 text-[11px] text-text-secondary">
              Người chuyển tự nhập số tiền trong ứng dụng ngân hàng. Mã QR được tạo trên thiết bị;
              số tài khoản không được gửi tới dịch vụ bên ngoài.
            </p>
          </>
        ) : null}
      </div>

      <div className="mt-5 flex justify-end border-t border-border-subtle pt-3">
        <Button variant="secondary" size="sm" onClick={onClose}>
          Đóng
        </Button>
      </div>
    </Modal>
  );
};
