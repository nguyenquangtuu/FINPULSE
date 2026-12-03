import { useEffect } from 'react';

/**
 * Đồng bộ <title> của tab trình duyệt với trang đang mở.
 *
 * Trước đây tab luôn hiển thị tiêu đề chung của sản phẩm ("FINPULSE - Nền tảng Quản lý Thu Chi...")
 * ở mọi route, nên tiêu đề không khớp với trang thực tế người dùng đang xem (và khi mở nhiều tab
 * thì không phân biệt được tab nào là trang nào).
 *
 * @param {string} title tiêu đề đầy đủ, đã gồm hậu tố thương hiệu (vd "Sổ ghi chép giao dịch · FINPULSE")
 */
export const useDocumentTitle = (title) => {
  useEffect(() => {
    if (!title) return undefined;

    const previousTitle = document.title;
    document.title = title;

    return () => {
      document.title = previousTitle;
    };
  }, [title]);
};

export default useDocumentTitle;
