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
    title: 'Tổng quan',
    items: [
      { label: 'Tổng quan', shortLabel: 'Tổng quan', path: '/', icon: LayoutDashboard },
    ],
  },
  {
    title: 'Tài chính',
    items: [
      { label: 'Ví tiền', shortLabel: 'Ví tiền', path: '/wallets', icon: Wallet },
      { label: 'Giao dịch', shortLabel: 'Giao dịch', path: '/transactions', icon: ArrowLeftRight },
      { label: 'Ngân sách', shortLabel: 'Ngân sách', path: '/budgets', icon: PieChart },
      { label: 'Danh mục', shortLabel: 'Danh mục', path: '/categories', icon: FolderTree },
      { label: 'Giao dịch định kỳ', shortLabel: 'Định kỳ', path: '/recurring', icon: Repeat },
    ],
  },
  {
    title: 'Phân tích',
    items: [
      { label: 'Báo cáo & Phân tích', shortLabel: 'Báo cáo', path: '/analytics', icon: BarChart3 },
    ],
  },
  {
    title: 'Tiện ích',
    items: [
      { label: 'Thông báo', shortLabel: 'Thông báo', path: '/notifications', icon: Bell, badge: unreadCount },
    ],
  },
  {
    title: 'Cài đặt',
    items: [
      { label: 'Cài đặt', shortLabel: 'Cài đặt', path: '/settings', icon: Settings },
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
    desc: 'Xu hướng dòng tiền & xuất báo cáo',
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
    desc: 'Lịch tự động hàng tháng',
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
  return match ? match.label : 'FINPULSE';
};

/**
 * Tiêu đề của từng trang, dùng cho <title> của tab trình duyệt.
 * Đặt tên bám sát tên trang hiển thị cho người dùng (H1 / nhãn sidebar) nhưng ngắn gọn
 * vì tab trình duyệt chỉ hiển thị được ~20-25 ký tự trước khi bị cắt.
 */
export const ROUTE_DOCUMENT_TITLES = {
  '/': 'Tổng quan tài chính',
  '/wallets': 'Ví & Nguồn tiền',
  '/transactions': 'Sổ ghi chép giao dịch',
  '/budgets': 'Ngân sách',
  '/categories': 'Danh mục thu chi',
  '/recurring': 'Giao dịch định kỳ',
  '/analytics': 'Phân tích & Báo cáo',
  '/notifications': 'Thông báo',
  '/settings': 'Cài đặt & Bảo mật',
  '/login': 'Đăng nhập',
};

/** Tiêu đề dự phòng (trang không xác định) — trùng với <title> trong index.html */
export const APP_BASE_TITLE = 'FINPULSE – Nền tảng Quản lý Thu Chi & Lập Ngân sách';

/**
 * Tiêu đề tab trình duyệt theo route hiện tại: "<Tên trang> · FINPULSE".
 * @param {string} pathname vd "/transactions"
 * @returns {string}
 */
export const getDocumentTitle = (pathname = '/') => {
  const pageTitle = ROUTE_DOCUMENT_TITLES[pathname];
  return pageTitle ? `${pageTitle} · FINPULSE` : APP_BASE_TITLE;
};
