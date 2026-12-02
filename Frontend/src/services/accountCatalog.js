import api from './api';
import bundledCatalog from '../constants/accountCatalog.json';

/**
 * Danh mục Ngân hàng / Ví điện tử dùng cho bộ chọn "Ví tài chính".
 *
 * Nguồn chuẩn nằm ở finance-core-service (GET /api/finance/catalog/providers,
 * snapshot từ VietQR). UI luôn giữ sẵn bản JSON bundled trong repo nên danh sách
 * không bao giờ trắng kể cả khi backend/mạng chưa sẵn sàng.
 */

const CACHE_KEY = 'finpulse_account_catalog';
const CACHE_TTL_MS = 7 * 24 * 60 * 60 * 1000;

export const PROVIDER_KIND = {
  BANK: 'bank',
  E_WALLET: 'ewallet',
};

/** Bỏ dấu tiếng Việt để tìm kiếm/so khớp không phân biệt dấu ("việt" = "viet"). */
export const normalizeText = (value) =>
  String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()
    .trim();

const normalizeCatalog = (raw) => ({
  version: raw?.version || null,
  source: raw?.source || null,
  banks: Array.isArray(raw?.banks) ? raw.banks : [],
  eWallets: Array.isArray(raw?.eWallets) ? raw.eWallets : [],
});

const buildIndex = (catalog) => {
  const byToken = new Map();
  const byKind = { [PROVIDER_KIND.BANK]: [], [PROVIDER_KIND.E_WALLET]: [] };

  const register = (kind, item) => {
    const token = `${kind}:${item.code}`;
    const provider = { ...item, kind, token };
    byToken.set(token, provider);
    byKind[kind].push(provider);
    return provider;
  };

  catalog.banks.forEach((bank) => register(PROVIDER_KIND.BANK, bank));
  catalog.eWallets.forEach((wallet) => register(PROVIDER_KIND.E_WALLET, wallet));

  return { byToken, byKind };
};

const readCache = () => {
  try {
    const raw = localStorage.getItem(CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed?.savedAt || Date.now() - parsed.savedAt > CACHE_TTL_MS) return null;
    const catalog = normalizeCatalog(parsed.catalog);
    return catalog.banks.length ? catalog : null;
  } catch {
    return null;
  }
};

const writeCache = (catalog) => {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify({ savedAt: Date.now(), catalog }));
  } catch {
    /* localStorage đầy hoặc bị chặn -> bỏ qua, vẫn dùng cache bộ nhớ */
  }
};

let currentCatalog = { version: null, source: null, banks: [], eWallets: [] };
let currentIndex = new Map();
let inflight = null;
let loadedFromApi = false;

const listeners = new Set();
const notify = () => listeners.forEach((listener) => listener());

/**
 * Chuẩn hoá + đánh token cho từng provider rồi lưu vào store.
 * Nhờ vậy `catalog.banks[i].token` luôn dùng được ngay ở UI.
 */
const commit = (raw) => {
  const catalog = normalizeCatalog(raw);
  const index = buildIndex(catalog);
  currentIndex = index.byToken;
  currentCatalog = {
    version: catalog.version,
    source: catalog.source,
    banks: index.byKind[PROVIDER_KIND.BANK],
    eWallets: index.byKind[PROVIDER_KIND.E_WALLET],
  };
  notify();
  return currentCatalog;
};

commit(readCache() || bundledCatalog);

/** Lấy catalog hiện tại (đồng bộ) — luôn có dữ liệu nhờ bản bundled. */
export const getAccountCatalog = () => currentCatalog;

/** Đăng ký nhận cập nhật khi catalog tải xong từ API. */
export const subscribeAccountCatalog = (listener) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

/**
 * Tải catalog từ finance-core-service (chỉ 1 request cho cả phiên làm việc).
 * Lỗi mạng/offline thì im lặng dùng bản bundled.
 */
export const loadAccountCatalog = () => {
  if (inflight) return inflight;
  if (loadedFromApi) return Promise.resolve(currentCatalog);

  inflight = api
    .get('/api/finance/catalog/providers')
    .then((res) => {
      const remote = normalizeCatalog(res?.data);
      if (remote.banks.length) {
        loadedFromApi = true;
        commit(remote);
        writeCache(getAccountCatalog());
      }
      return currentCatalog;
    })
    .catch(() => currentCatalog)
    .finally(() => {
      inflight = null;
    });

  return inflight;
};

/** Danh sách provider theo loại ví: BANK -> ngân hàng, E_WALLET -> ví điện tử. */
export const getProvidersForWalletType = (walletType) => {
  if (walletType === 'BANK') return currentCatalog.banks;
  if (walletType === 'E_WALLET') return currentCatalog.eWallets;
  return [];
};

/** Ví dụ: token "bank:MB" -> provider MBBank (null nếu là icon lucide cũ). */
export const getProviderByToken = (token) =>
  (typeof token === 'string' && currentIndex.get(token)) || null;

export const toProviderToken = (kind, code) => (kind && code ? `${kind}:${code}` : null);

/**
 * Đoán thương hiệu từ tên ví có sẵn (dữ liệu cũ do người dùng tự gõ),
 * ví dụ "MBBank (****3210)" -> provider MBBank để tự gắn logo.
 */
export const findProviderByName = (name, walletType) => {
  const needle = normalizeText(name);
  if (!needle) return null;

  const pool = getProvidersForWalletType(walletType);
  const matches = pool
    .filter((provider) => provider.shortName && provider.shortName.length >= 2)
    .filter((provider) => needle.includes(normalizeText(provider.shortName)))
    .sort((a, b) => b.shortName.length - a.shortName.length);

  return matches[0] || null;
};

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

/**
 * Tên hiển thị chuẩn cho ví: "MBBank" hoặc "MBBank (****3210)".
 * Nhận cả số tài khoản đầy đủ — hệ thống tự ẩn về 4 số cuối (an toàn khi hiển thị).
 */
export const buildWalletName = (provider, accountNumber = '') => {
  const base = provider?.shortName || provider?.name || '';
  const mask = maskAccountNumber(accountNumber);
  return mask ? `${base} (${mask})` : base;
};

/** Tách 4 số cuối đã lưu trong tên ví (nếu có) để điền lại form. */
export const extractLast4 = (name = '') => {
  const match = String(name).match(/\*{2,}\s*(\d{1,4})/) || String(name).match(/\((\d{1,4})\)\s*$/);
  return match ? match[1] : '';
};