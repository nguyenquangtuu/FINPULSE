/** Chuẩn hóa số tài khoản: chỉ giữ chữ số, tối đa 25 ký tự. */
export const sanitizeAccountNumber = (value) =>
  String(value || '')
    .replace(/\D/g, '')
    .slice(0, 25);

/** Ẩn số tài khoản để hiển thị: "****3210" (chỉ giữ 4 số cuối). */
export const maskAccountNumber = (value) => {
  const digits = sanitizeAccountNumber(value);
  return digits ? `****${digits.slice(-4)}` : '';
};

/** Nhóm 4 chữ số cho dễ đọc khi người dùng xem đầy đủ: 0123 4567 8901. */
export const groupAccountNumber = (value) => {
  const digits = sanitizeAccountNumber(value);
  return digits.replace(/(\d{4})(?=\d)/g, '$1 ');
};
