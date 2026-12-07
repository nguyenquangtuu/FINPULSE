import { useEffect, useState } from 'react';
import {
  getAccountCatalog,
  loadAccountCatalog,
  subscribeAccountCatalog,
} from '../services/accountCatalog';

/**
 * Catalog ngân hàng / ví điện tử dùng chung.
 * Render ngay bằng dữ liệu bundled, tự cập nhật khi API trả về.
 */
export const useAccountCatalog = () => {
  const [catalog, setCatalog] = useState(getAccountCatalog);

  useEffect(() => {
    const unsubscribe = subscribeAccountCatalog(() => setCatalog(getAccountCatalog()));
    loadAccountCatalog();
    return unsubscribe;
  }, []);

  return catalog;
};

export default useAccountCatalog;