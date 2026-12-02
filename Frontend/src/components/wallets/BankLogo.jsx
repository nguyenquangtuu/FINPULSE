import React, { useState, useEffect } from 'react';
import { Building2 } from 'lucide-react';

export const BANK_CATALOG = [
  {
    code: 'Vietcombank',
    short: 'VCB',
    label: 'Vietcombank',
    fullName: 'TMCP Ngoại thương Việt Nam',
    aliases: ['vietcombank', 'vcb'],
    logo: 'https://cdn.vietqr.io/img/VCB.png',
    color: '#15803D',
  },
  {
    code: 'MBBank',
    short: 'MB',
    label: 'MBBank',
    fullName: 'Ngân hàng TMCP Quân đội',
    aliases: ['mbbank', 'mb bank', 'mb'],
    logo: 'https://cdn.vietqr.io/img/MB.png',
    color: '#1D4ED8',
  },
  {
    code: 'Techcombank',
    short: 'TCB',
    label: 'Techcombank',
    fullName: 'TMCP Kỹ thương Việt Nam',
    aliases: ['techcombank', 'tcb'],
    logo: 'https://cdn.vietqr.io/img/TCB.png',
    color: '#B91C1C',
  },
  {
    code: 'ACB',
    short: 'ACB',
    label: 'ACB',
    fullName: 'Ngân hàng TMCP Á Châu',
    aliases: ['acb'],
    logo: 'https://cdn.vietqr.io/img/ACB.png',
    color: '#0284C7',
  },
  {
    code: 'BIDV',
    short: 'BIDV',
    label: 'BIDV',
    fullName: 'TMCP Đầu tư và Phát triển VN',
    aliases: ['bidv'],
    logo: 'https://cdn.vietqr.io/img/BIDV.png',
    color: '#0F766E',
  },
  {
    code: 'VietinBank',
    short: 'CTG',
    label: 'VietinBank',
    fullName: 'TMCP Công Thương Việt Nam',
    aliases: ['vietinbank', 'ctg', 'icb'],
    logo: 'https://cdn.vietqr.io/img/ICB.png',
    color: '#0369A1',
  },
  {
    code: 'TPBank',
    short: 'TPB',
    label: 'TPBank',
    fullName: 'Ngân hàng TMCP Tiên Phong',
    aliases: ['tpbank', 'tp bank', 'tpb'],
    logo: 'https://cdn.vietqr.io/img/TPB.png',
    color: '#7C3AED',
  },
  {
    code: 'VPBank',
    short: 'VPB',
    label: 'VPBank',
    fullName: 'TMCP Việt Nam Thịnh Vượng',
    aliases: ['vpbank', 'vp bank', 'vpb'],
    logo: 'https://cdn.vietqr.io/img/VPB.png',
    color: '#16A34A',
  },
  {
    code: 'Sacombank',
    short: 'STB',
    label: 'Sacombank',
    fullName: 'TMCP Sài Gòn Thương Tín',
    aliases: ['sacombank', 'stb'],
    logo: 'https://cdn.vietqr.io/img/SACOMBANK.png',
    color: '#1E40AF',
  },
  {
    code: 'Agribank',
    short: 'VBA',
    label: 'Agribank',
    fullName: 'NN&PTNT Việt Nam',
    aliases: ['agribank', 'vba'],
    logo: 'https://cdn.vietqr.io/img/VBA.png',
    color: '#991B1B',
  },
  {
    code: 'OCB',
    short: 'OCB',
    label: 'OCB',
    fullName: 'Ngân hàng TMCP Phương Đông',
    aliases: ['ocb'],
    logo: 'https://cdn.vietqr.io/img/OCB.png',
    color: '#15803D',
  },
  {
    code: 'VIB',
    short: 'VIB',
    label: 'VIB',
    fullName: 'Ngân hàng TMCP Quốc tế',
    aliases: ['vib'],
    logo: 'https://cdn.vietqr.io/img/VIB.png',
    color: '#2563EB',
  },
  {
    code: 'KienLongBank',
    short: 'KLB',
    label: 'KienLong',
    fullName: 'Ngân hàng TMCP Kiên Long',
    aliases: ['kienlongbank', 'kienlong', 'klb'],
    logo: 'https://cdn.vietqr.io/img/KLB.png',
    color: '#B45309',
  },
];

export const getBankMeta = (brand) => {
  if (!brand) return null;
  const key = brand.toLowerCase().trim();
  return (
    BANK_CATALOG.find(
      (b) =>
        b.code.toLowerCase() === key ||
        b.label.toLowerCase() === key ||
        b.short.toLowerCase() === key ||
        b.aliases?.some((a) => a === key)
    ) || null
  );
};

export const inferBankBrand = (walletName) => {
  if (!walletName) return '';
  const normalized = walletName.toLowerCase().trim();
  for (const b of BANK_CATALOG) {
    const terms = [b.code, b.label, ...(b.aliases || [])].filter((t) => t.length >= 3);
    if (terms.some((t) => normalized.includes(t.toLowerCase()))) {
      return b.code;
    }
  }
  return '';
};

export const BankLogo = ({ brand, size = 'md', className = '' }) => {
  const [imgFailed, setImgFailed] = useState(false);
  const meta = getBankMeta(brand);

  useEffect(() => {
    setImgFailed(false);
  }, [brand]);

  const sizeClasses = {
    sm: 'w-7 h-7 p-0.5',
    md: 'w-9 h-9 p-1',
    lg: 'w-14 h-8 p-1',
  };

  if (meta?.logo && !imgFailed) {
    return (
      <div
        className={`rounded-md bg-white border border-border-subtle flex items-center justify-center overflow-hidden shrink-0 ${sizeClasses[size]} ${className}`}
      >
        <img
          src={meta.logo}
          alt={meta.label || brand}
          onError={() => setImgFailed(true)}
          className="w-full h-full object-contain"
          loading="lazy"
        />
      </div>
    );
  }

  return (
    <div
      className={`rounded-md bg-accent-primary/10 text-accent-primary border border-border-subtle flex items-center justify-center shrink-0 ${sizeClasses[size]} ${className}`}
    >
      <Building2 className="w-4 h-4" />
    </div>
  );
};
