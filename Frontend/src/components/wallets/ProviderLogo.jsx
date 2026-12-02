import React, { useEffect, useState } from 'react';
import { getProviderByToken } from '../../services/accountCatalog';

const SIZE_PX = { xs: 20, sm: 28, md: 32, lg: 40 };

const initials = (provider) => {
  const source = provider?.shortName || provider?.name || '?';
  const ascii = source
    .replace(/[^A-Za-z0-9]/g, '')
    .slice(0, 2)
    .toUpperCase();
  return ascii || '?';
};

/**
 * Logo thương hiệu ngân hàng / ví điện tử.
 *
 * Hiển thị logo gốc (VietQR CDN); nếu ảnh lỗi hoặc chưa có logo (ví điện tử nhỏ)
 * thì tự vẽ monogram nền màu thương hiệu để UI không bao giờ bị "ảnh vỡ".
 */
export const ProviderLogo = ({ provider, token, size = 'md', rounded = 'md', className = '' }) => {
  const resolved = provider || getProviderByToken(token);
  const [broken, setBroken] = useState(false);

  useEffect(() => {
    setBroken(false);
  }, [resolved?.logo]);

  if (!resolved) return null;

  const px = SIZE_PX[size] || SIZE_PX.md;
  const radius = rounded === 'full' ? '9999px' : rounded === 'none' ? '0' : '6px';

  if (resolved.logo && !broken) {
    return (
      <img
        src={resolved.logo}
        alt={resolved.shortName}
        loading="lazy"
        onError={() => setBroken(true)}
        className={`object-contain shrink-0 ${className}`}
        style={{ width: px, height: px, borderRadius: radius }}
      />
    );
  }

  return (
    <span
      className={`inline-flex items-center justify-center font-bold text-white shrink-0 ${className}`}
      style={{
        width: px,
        height: px,
        borderRadius: radius,
        fontSize: Math.max(9, Math.round(px * 0.36)),
        backgroundColor: resolved.color || '#64748B',
      }}
      title={resolved.shortName}
    >
      {initials(resolved)}
    </span>
  );
};

export default ProviderLogo;