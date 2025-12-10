import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios';

// Detectar dinámicamente la URL base de la API
const getApiBaseUrl = (): string => {
  const currentHost = window.location.hostname;
  // Si estamos accediendo desde una IP de red, usar esa misma IP para la API
  if (currentHost !== 'localhost' && currentHost !== '127.0.0.1') {
    return `http://${currentHost}:8000`;
  }
  return 'http://localhost:8000';
};

const API_VERSION = 'v1';

// Create axios instance sin baseURL fijo
const apiClient: AxiosInstance = axios.create({
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000, // 30 seconds
});

// Interceptor para establecer baseURL dinámicamente en cada request
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    // Establecer baseURL dinámicamente
    const baseUrl = getApiBaseUrl();
    config.baseURL = `${baseUrl}/api/${API_VERSION}`;
    
    // Agregar token de autenticación
    const token = localStorage.getItem('access_token');
    if (token && config.headers) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error: AxiosError) => {
    return Promise.reject(error);
  }
);

// Response interceptor to handle errors and token refresh
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };

    // Handle 401 errors (unauthorized)
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;

      try {
        const refreshToken = localStorage.getItem('refresh_token');
        if (refreshToken) {
          // Try to refresh the token
          const baseUrl = getApiBaseUrl();
          const response = await axios.post(`${baseUrl}/api/${API_VERSION}/auth/refresh`, {
            refresh_token: refreshToken,
          });

          const { access_token } = response.data;
          localStorage.setItem('access_token', access_token);

          // Retry the original request with new token
          if (originalRequest.headers) {
            originalRequest.headers.Authorization = `Bearer ${access_token}`;
          }
          return apiClient(originalRequest);
        }
      } catch (refreshError) {
        // Refresh token failed, logout user
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('currentUser');
        window.location.href = '/';
        return Promise.reject(refreshError);
      }
    }

    return Promise.reject(error);
  }
);

export default apiClient;

// Helper function to handle API errors
export const handleApiError = (error: unknown): string => {
  if (axios.isAxiosError(error)) {
    if (error.response) {
      // Server responded with error
      const message = error.response.data?.detail || error.response.data?.message || error.message;
      return typeof message === 'string' ? message : 'An error occurred';
    } else if (error.request) {
      // Request made but no response
      return 'No response from server. Please check your connection.';
    }
  }
  return 'An unexpected error occurred';
};
