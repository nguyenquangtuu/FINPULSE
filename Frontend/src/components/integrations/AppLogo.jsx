import React, { useEffect, useState } from 'react';

const SIZE_MAP = {
  xs: 18,
  sm: 28,
  md: 36,
  lg: 44,
};

export const AppLogo = ({ appId, name = 'App', logoUrl, brandColor = '#10B981', size = 'md', className = '' }) => {
  const [failed, setFailed] = useState(false);
  const src = logoUrl || (appId ? `/api/integrations/apps/${appId}/logo` : '');
  const px = SIZE_MAP[size] || SIZE_MAP.md;

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (src && !failed) {
    return (
      <span
        className={`inline-flex items-center justify-center rounded-lg shrink-0 border border-border-subtle/70 bg-white p-1 overflow-hidden shadow-2xs ${className}`}
        style={{ width: px, height: px }}
        title={name}
      >
        <img
          src={src}
          alt={name}
          loading="lazy"
          onError={() => setFailed(true)}
          className="w-full h-full object-contain"
        />
      </span>
    );
  }

  const initials = String(name || 'AP')
    .replace(/[^A-Za-z0-9]/g, '')
    .slice(0, 2)
    .toUpperCase() || 'AP';

  return (
    <span
      className={`inline-flex items-center justify-center rounded-lg font-bold text-white shrink-0 ${className}`}
      style={{
        width: px,
        height: px,
        fontSize: Math.max(10, Math.round(px * 0.36)),
        backgroundColor: brandColor || '#10B981',
      }}
      title={name}
    >
      {initials}
    </span>
  );
};

export default AppLogo;
