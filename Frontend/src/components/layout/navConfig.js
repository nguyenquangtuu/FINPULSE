import {
  LayoutDashboard,
  ArrowLeftRight,
  PieChart,
  FolderTree,
  Repeat,
  BarChart3,
  Bell,
  Settings,
  Wallet,
} from 'lucide-react';

export const getNavGroups = (unreadCount = 0) => [
  {
    title: 'Overview',
    items: [
      { label: 'Dashboard', shortLabel: 'Tổng quan', path: '/', icon: LayoutDashboard },
    ],
  },
  {
    title: 'Finance',
    items: [
      { label: 'Ví & Nguồn tiền', shortLabel: 'Ví tiền', path: '/wallets', icon: Wallet },
      { label: 'Giao dịch', shortLabel: 'Giao dịch', path: '/transactions', icon: ArrowLeftRight },
      { label: 'Ngân sách', shortLabel: 'Ngân sách', path: '/budgets', icon: PieChart },
      { label: 'Danh mục', shortLabel: 'Danh mục', path: '/categories', icon: FolderTree },
      { label: 'Giao dịch định kỳ', shortLabel: 'Định kỳ', path: '/recurring', icon: Repeat },
    ],
  },
  {
    title: 'Analytics',
    items: [
      { label: 'Báo cáo & Phân tích', shortLabel: 'Báo cáo', path: '/analytics', icon: BarChart3 },
    ],
  },
  {
    title: 'Utilities',
    items: [
      { label: 'Thông báo', shortLabel: 'Thông báo', path: '/notifications', icon: Bell, badge: unreadCount },
    ],
  },
  {
    title: 'Settings',
    items: [
      { label: 'Cài đặt & Bảo mật', shortLabel: 'Cài đặt', path: '/settings', icon: Settings },
    ],
  },
];

export const MOBILE_PRIMARY_TABS = [
  { label: 'Tổng quan', path: '/', icon: LayoutDashboard },
  { label: 'Giao dịch', path: '/transactions', icon: ArrowLeftRight },
  { label: 'Ví tiền', path: '/wallets', icon: Wallet },
  { label: 'Ngân sách', path: '/budgets', icon: PieChart },
];

export const getMobileMoreItems = (unreadCount = 0) => [
  {
    label: 'Báo cáo & Phân tích',
    desc: 'Xu hướng dòng tiền & xuất file',
    path: '/analytics',
    icon: BarChart3,
  },
  {
    label: 'Danh mục thu chi',
    desc: 'Phân nhóm thu nhập & chi tiêu',
    path: '/categories',
    icon: FolderTree,
  },
  {
    label: 'Giao dịch định kỳ',
    desc: 'Lịch thu chi tự động theo chu kỳ',
    path: '/recurring',
    icon: Repeat,
  },
  {
    label: 'Thông báo',
    desc: 'Cảnh báo ngân sách & hệ thống',
    path: '/notifications',
    icon: Bell,
    badge: unreadCount,
  },
  {
    label: 'Cài đặt & Bảo mật',
    desc: 'Tài khoản, tiền tệ & mật khẩu',
    path: '/settings',
    icon: Settings,
    fullWidth: true,
  },
];

export const getRouteTitle = (pathname) => {
  const allItems = getNavGroups().flatMap((g) => g.items);
  const match = allItems.find((item) => item.path === pathname);
  return match ? match.shortLabel : 'FINPULSE';
};
