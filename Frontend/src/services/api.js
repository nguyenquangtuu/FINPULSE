import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request Interceptor: Attach Access Token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('finpulse_access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response Interceptor: Handle Token Expiration (deduplicated across concurrent 401s)
let refreshPromise = null;

const clearAuthAndRedirect = () => {
  localStorage.removeItem('finpulse_access_token');
  localStorage.removeItem('finpulse_refresh_token');
  localStorage.removeItem('finpulse_user');
  if (window.location.pathname !== '/login') {
    window.location.href = '/login';
  }
};

const PUBLIC_AUTH_PATHS = [
  '/api/auth/login-request',
  '/api/auth/register-request',
  '/api/auth/verify-otp',
  '/api/auth/refresh-token',
];

api.interceptors.response.use(
  (response) => response.data,
  async (error) => {
    const originalRequest = error.config || {};
    const reqUrl = String(originalRequest.url || '');
    const isPublicAuthCall = PUBLIC_AUTH_PATHS.some((p) => reqUrl.includes(p));

    if (error.response?.status === 401 && !originalRequest._retry && !isPublicAuthCall) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem('finpulse_refresh_token');
      if (refreshToken) {
        try {
          if (!refreshPromise) {
            refreshPromise = axios
              .post(`${API_BASE_URL}/api/auth/refresh-token`, {
                refresh_token: refreshToken,
              })
              .then((res) => {
                const newToken = res.data?.data?.access_token;
                if (!newToken) throw new Error('Missing access_token');
                localStorage.setItem('finpulse_access_token', newToken);
                return newToken;
              })
              .finally(() => {
                refreshPromise = null;
              });
          }
          const newToken = await refreshPromise;
          originalRequest.headers = originalRequest.headers || {};
          originalRequest.headers.Authorization = `Bearer ${newToken}`;
          return api(originalRequest);
        } catch (refreshErr) {
          const refStatus = refreshErr?.response?.status;
          // Only destroy local session if the server explicitly rejected the refresh token (401/403)
          if (refStatus === 401 || refStatus === 403) {
            clearAuthAndRedirect();
          }
        }
      } else {
        clearAuthAndRedirect();
      }
    }

    // Decode error payload even when responseType === 'blob' (e.g. failed CSV/PDF/Excel export)
    let respData = error.response?.data;
    if (respData instanceof Blob && respData.type && respData.type.includes('application/json')) {
      try {
        const text = await respData.text();
        respData = JSON.parse(text);
      } catch {
        // ignore parse error
      }
    }

    const errMessage = respData?.error?.message || error.message || 'Lỗi kết nối máy chủ';
    return Promise.reject(new Error(errMessage));
  }
);

export default api;
