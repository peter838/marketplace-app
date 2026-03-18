import { AppDetail, AppListResponse, CategoryList } from '../types'

// Use relative URL for same-origin requests (works with Vercel rewrites)
// In development, use localhost:8000
const API_BASE = (import.meta.env as { VITE_API_URL?: string }).VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '/api')

// Request cache for deduplication
const requestCache = new Map<string, Promise<unknown>>()

// Cache duration in milliseconds
const CACHE_DURATION = 60000 // 1 minute

interface CachedResponse<T> {
  data: T
  timestamp: number
}

const responseCache = new Map<string, CachedResponse<unknown>>()

/**
 * Generate request signature for admin operations
 * This is a placeholder - implement actual HMAC signing in production
 */
export async function generateRequestSignature(_payload: string): Promise<string> {
  // In production, this should generate HMAC signature server-side
  // For now, return empty string (requires admin API key)
  return ''
}

/**
 * Fetch with caching and deduplication
 */
async function fetchAPI<T>(
  url: string,
  options: RequestInit = {},
  useCache: boolean = true
): Promise<T> {
  const fullUrl = `${API_BASE}${url}`
  const cacheKey = `${fullUrl}:${JSON.stringify(options)}`
  
  // Check memory cache for GET requests
  if (useCache && (!options.method || options.method === 'GET')) {
    const cached = responseCache.get(cacheKey)
    if (cached && Date.now() - cached.timestamp < CACHE_DURATION) {
      return cached.data as T
    }
  }
  
  // Deduplicate concurrent requests
  if (requestCache.has(cacheKey)) {
    return requestCache.get(cacheKey) as Promise<T>
  }
  
  // Generate request ID for tracing
  const requestId = Math.random().toString(36).substring(2, 10)
  
  const requestPromise = fetch(fullUrl, {
    ...options,
    headers: {
      ...options.headers,
      'X-Request-ID': requestId,
      'Accept': 'application/json',
      'Content-Type': 'application/json',
    },
  }).then(async (response) => {
    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: 'Unknown error' })) as { error?: string; detail?: string }
      
      // Handle specific error codes
      if (response.status === 429) {
        throw new Error('Rate limit exceeded. Please try again later.')
      }
      if (response.status === 401) {
        throw new Error('Authentication required. Please log in.')
      }
      if (response.status === 403) {
        throw new Error('You do not have permission to perform this action.')
      }
      
      throw new Error(error.error || error.detail || `HTTP ${response.status}`)
    }
    
    const data = await response.json() as T
    
    // Cache successful GET responses
    if (useCache && (!options.method || options.method === 'GET')) {
      responseCache.set(cacheKey, { data, timestamp: Date.now() })
    }
    
    return data
  }).finally(() => {
    // Clean up request cache
    requestCache.delete(cacheKey)
  })
  
  requestCache.set(cacheKey, requestPromise)
  return requestPromise
}

/**
 * Clear the response cache
 */
export function clearAPICache(): void {
  responseCache.clear()
}

/**
 * Generic GET request
 */
export async function get<T>(url: string, useCache = true): Promise<T> {
  return fetchAPI<T>(url, { method: 'GET' }, useCache)
}

/**
 * Generic POST request
 */
export async function post<T>(url: string, body: unknown): Promise<T> {
  return fetchAPI<T>(url, {
    method: 'POST',
    body: JSON.stringify(body),
  }, false)
}

/**
 * Generic PUT request
 */
export async function put<T>(url: string, body: unknown): Promise<T> {
  return fetchAPI<T>(url, {
    method: 'PUT',
    body: JSON.stringify(body),
  }, false)
}

/**
 * Generic DELETE request
 */
export async function del<T>(url: string): Promise<T> {
  return fetchAPI<T>(url, { method: 'DELETE' }, false)
}

// Marketplace API
export const marketplace = {
  listApps: (params?: { page?: number; per_page?: number; category?: string; search?: string; sort_by?: string }): Promise<AppListResponse> => {
    const searchParams = new URLSearchParams()
    if (params?.page) searchParams.set('page', params.page.toString())
    if (params?.per_page) searchParams.set('per_page', params.per_page.toString())
    if (params?.category) searchParams.set('category', params.category)
    if (params?.search) searchParams.set('search', params.search)
    if (params?.sort_by) searchParams.set('sort_by', params.sort_by)
    
    const query = searchParams.toString()
    return get<AppListResponse>(`/marketplace/apps${query ? `?${query}` : ''}`)
  },
  
  getApp: (slug: string): Promise<AppDetail> => 
    get<AppDetail>(`/marketplace/apps/${slug}`),
  
  listCategories: (): Promise<CategoryList> => 
    get<CategoryList>('/marketplace/categories'),
  
  getAppStats: (slug: string): Promise<{ views: number; installs: number; rating: number }> =>
    get<{ views: number; installs: number; rating: number }>(`/marketplace/apps/${slug}/stats`),

  // Install endpoints
  getInstallStatus: (slug: string): Promise<{ success: boolean; is_installed: boolean; installed_at?: string }> =>
    get<{ success: boolean; is_installed: boolean; installed_at?: string }>(`/marketplace/apps/${slug}/install-status`),

  installApp: (slug: string): Promise<{ success: boolean; app_slug: string; install_id: string; installed_at: string; message: string }> =>
    post<{ success: boolean; app_slug: string; install_id: string; installed_at: string; message: string }>(`/marketplace/apps/${slug}/install`),

  uninstallApp: (slug: string): Promise<{ success: boolean; app_slug: string; uninstalled_at: string; message: string }> =>
    delete<{ success: boolean; app_slug: string; uninstalled_at: string; message: string }>(`/marketplace/apps/${slug}/install`),

  getMyInstalls: (): Promise<{ success: boolean; apps: { slug: string; app_name: string; installed_at: string }[] }> =>
    get<{ success: boolean; apps: { slug: string; app_name: string; installed_at: string }[] }>('/marketplace/my-installs'),
}

// Admin API
export const admin = {
  login: (email: string, password: string): Promise<{ token: string }> => 
    post<{ token: string }>('/admin/auth/login', { email, password }),
  
  listApps: (): Promise<AppListResponse> => 
    get<AppListResponse>('/admin/apps', false),
  
  createApp: (data: unknown): Promise<AppDetail> => 
    post<AppDetail>('/admin/apps', data),
  
  updateApp: (slug: string, data: unknown): Promise<AppDetail> => 
    put<AppDetail>(`/admin/apps/${slug}`, data),
  
  deleteApp: (slug: string): Promise<void> => 
    del<void>(`/admin/apps/${slug}`),
}

// Health API
export const health = {
  check: (): Promise<{ status: string; timestamp: string }> => 
    get<{ status: string; timestamp: string }>('/health', false),
  
  detailed: (): Promise<unknown> => 
    get<unknown>('/health/detailed', false),
}

// Export main API object
export const api = {
  get,
  post,
  put,
  delete: del,
  marketplace,
  admin,
  health,
  clearCache: clearAPICache,
}

export default api
