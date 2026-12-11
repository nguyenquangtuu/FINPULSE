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
  Users,
  ScrollText,
  Blocks,
} from 'lucide-react';

export const getAdminNavGroups = () => [
  {
    title: 'Quản trị',
    items: [
      { label: 'Tổng quan', shortLabel: 'Tổng quan', path: '/admin', icon: LayoutDashboard },
      { label: 'Người dùng', shortLabel: 'Người dùng', path: '/admin/users', icon: Users },
      { label: 'Danh mục', shortLabel: 'Danh mục', path: '/admin/categories', icon: FolderTree },
      { label: 'Ứng dụng tích hợp', shortLabel: 'Ứng dụng', path: '/admin/integrations', icon: Blocks },
      { label: 'Thông báo', shortLabel: 'Thông báo', path: '/admin/broadcast', icon: Bell },
      { label: 'Nhật ký', shortLabel: 'Nhật ký', path: '/admin/audit', icon: ScrollText },
    ],
  },
  {
    title: 'Tài khoản',
    items: [
      { label: 'Cài đặt', shortLabel: 'Cài đặt', path: '/admin/settings', icon: Settings },
    ],
  },
];

export const ADMIN_MOBILE_PRIMARY_TABS = [
  { label: 'Tổng quan', path: '/admin', icon: LayoutDashboard },
  { label: 'Người dùng', path: '/admin/users', icon: Users },
  { label: 'Danh mục', path: '/admin/categories', icon: FolderTree },
  { label: 'Thông báo', path: '/admin/broadcast', icon: Bell },
];

export const getAdminMobileMoreItems = () => [
  {
    label: 'Ứng dụng tích hợp',
    desc: 'Kho App, Secret Vault & Logo MinIO',
    path: '/admin/integrations',
    icon: Blocks,
  },
  {
    label: 'Nhật ký quản trị',
    desc: 'Lịch sử thao tác trên hệ thống',
    path: '/admin/audit',
    icon: ScrollText,
  },
  {
    label: 'Cài đặt & Bảo mật',
    desc: 'Hồ sơ, chính sách & phiên đăng nhập',
    path: '/admin/settings',
    icon: Settings,
  },
];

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
      { label: 'Ứng dụng liên kết', shortLabel: 'Ứng dụng', path: '/integrations', icon: Blocks },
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
    label: 'Ứng dụng liên kết',
    desc: 'Kết nối Ngân hàng, Ví điện tử & Hóa đơn',
    path: '/integrations',
    icon: Blocks,
  },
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
    desc: 'Hồ sơ, giao diện & phiên đăng nhập',
    path: '/settings',
    icon: Settings,
    fullWidth: true,
  },
];

export const getRouteTitle = (pathname) => {
  if (pathname.startsWith('/integrations/')) return 'Chi tiết ứng dụng liên kết';
  const allItems = [
    ...getNavGroups().flatMap((g) => g.items),
    ...getAdminNavGroups().flatMap((g) => g.items),
  ];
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
  '/wallets': 'Ví tiền',
  '/integrations': 'Ứng dụng liên kết',
  '/transactions': 'Sổ ghi chép giao dịch',
  '/budgets': 'Ngân sách',
  '/categories': 'Danh mục thu chi',
  '/recurring': 'Giao dịch định kỳ',
  '/analytics': 'Phân tích & Báo cáo',
  '/notifications': 'Thông báo',
  '/settings': 'Cài đặt & Bảo mật',
  '/admin': 'Tổng quan',
  '/admin/users': 'Người dùng',
  '/admin/categories': 'Danh mục',
  '/admin/integrations': 'Ứng dụng tích hợp',
  '/admin/broadcast': 'Thông báo',
  '/admin/audit': 'Nhật ký',
  '/admin/settings': 'Cài đặt & Bảo mật',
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
  if (pathname.startsWith('/integrations/')) return 'Chi tiết ứng dụng · FINPULSE';
  const pageTitle = ROUTE_DOCUMENT_TITLES[pathname];
  return pageTitle ? `${pageTitle} · FINPULSE` : APP_BASE_TITLE;
};
