import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { groupAccountNumber, sanitizeAccountNumber } from '../../services/accountCatalog';

/**
 * Số tài khoản dạng gọn "(3354) 👁" — mặc định chỉ hiện 4 số cuối.
 * - Rê chuột (desktop) hoặc chạm (mobile) để xem đầy đủ số, rời chuột tự ẩn lại.
 * - Bấm icon con mắt để ghim (giữ hiện đầy đủ), bấm lần nữa để ẩn.
 * Dùng chung cho form tạo/sửa ví và thẻ ví trong trang Ví (nằm ngay sau loại ví).
 */
export const AccountNumberBadge = ({ value, className = '', title }) => {
  const [pinned, setPinned] = useState(false);
  const [hovered, setHovered] = useState(false);

  const digits = sanitizeAccountNumber(value);
  if (!digits) return null;

  const revealed = pinned || hovered;
  const last4 = digits.slice(-4);
  const tooltip =
    title ||
    (revealed ? 'Bấm để ẩn số tài khoản' : 'Rê chuột / chạm để xem đầy đủ số tài khoản');

  return (
    <span
      className={`inline-flex items-center gap-1.5 align-middle cursor-pointer ${className}`}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      onFocus={() => setHovered(true)}
      onBlur={() => setHovered(false)}
      onClick={() => setPinned((prev) => !prev)}
      title={tooltip}
    >
      <span
        className={`font-mono tabular-nums text-[11px] whitespace-nowrap transition-colors ${
          revealed ? 'text-text-primary' : 'text-text-secondary'
        }`}
      >
        {revealed ? groupAccountNumber(digits) : `•••• ${last4}`}
      </span>
      <button
        type="button"
        aria-pressed={pinned}
        aria-label={
          revealed
            ? `Số tài khoản ${digits}, đang hiện đầy đủ`
            : `Số tài khoản đã ẩn, 4 số cuối ${last4}`
        }
        onClick={(event) => {
          event.stopPropagation();
          setPinned((prev) => !prev);
        }}
        className={`p-0.5 -m-0.5 rounded transition-colors cursor-pointer ${
          revealed ? 'text-accent-primary' : 'text-text-secondary hover:text-text-primary'
        }`}
      >
        {revealed ? <EyeOff className="w-3 h-3" /> : <Eye className="w-3 h-3" />}
      </button>
    </span>
  );
};

export default AccountNumberBadge;
