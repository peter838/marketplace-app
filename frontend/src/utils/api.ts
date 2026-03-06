import { AppDetail, AppListResponse, CategoryList } from '../types'

// Use relative URL for same-origin requests (works with Vercel rewrites)
// In development, use localhost:8000
const API_BASE = (import.meta.env as any).VITE_API_URL || ((import.meta as any).env.DEV ? 'http://localhost:8000' : '/api')

// Request cache for deduplication
const requestCache = new Map<string, Promise<any>>()

// Cache duration in milliseconds
const CACHE_DURATION = 60000 // 1 minute

interface CachedResponse<T> {
  data: T
  timestamp: number
}

const responseCache = new Map<string, CachedResponse<any>>()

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
      const error = await response.json().catch(() => ({ error: 'Unknown error' }))
      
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
      
      throw new Error(error.error || (error as any).detail || `HTTP ${response.status}`)
    }
    return response.json()
  }).finally(() => {
    requestCache.delete(cacheKey)
  })
  
  requestCache.set(cacheKey, requestPromise)
  
  const data = await requestPromise
  
  // Cache successful GET responses
  if (useCache && (!options.method || options.method === 'GET')) {
    responseCache.set(cacheKey, { data, timestamp: Date.now() })
    
    // Limit cache size
    if (responseCache.size > 100) {
      const firstKey = responseCache.keys().next().value
      responseCache.delete(firstKey as string)
    }
  }
  
  return data as T
}

/**
 * Clear API cache
 */
export function clearAPICache(): void {
  responseCache.clear()
  requestCache.clear()
}

/**
 * Invalidate specific cache entry
 */
export function invalidateCache(urlPattern: RegExp): void {
  for (const [key] of responseCache) {
    if (urlPattern.test(key)) {
      responseCache.delete(key)
    }
  }
}

export const api = {
  marketplace: {
    listApps: (params?: { page?: number; per_page?: number; category?: string; search?: string; sort_by?: string }) =>
      fetchAPI<AppListResponse>(`/marketplace/apps?${new URLSearchParams(params as Record<string, string>)}`),
    getApp: (slug: string) => fetchAPI<AppDetail>(`/marketplace/apps/${encodeURIComponent(slug)}`),
    listCategories: () => fetchAPI<CategoryList>('/marketplace/categories', {}, true),
    getAppStats: (slug: string) => fetchAPI<{ views_24h: number; installs_24h: number; total_installs: number }>(`/marketplace/apps/${encodeURIComponent(slug)}/stats`),
  },
  
  admin: {
    createApp: (data: any, signature?: string) =>
      fetchAPI('/admin/apps', {
        method: 'POST',
        headers: signature ? { 'X-Request-Signature': signature } : {},
        body: JSON.stringify(data),
      }, false),
    
    updateApp: (slug: string, data: any, signature?: string) =>
      fetchAPI(`/admin/apps/${encodeURIComponent(slug)}`, {
        method: 'PUT',
        headers: signature ? { 'X-Request-Signature': signature } : {},
        body: JSON.stringify(data),
      }, false),
    
    deleteApp: (slug: string, signature?: string) =>
      fetchAPI(`/admin/apps/${encodeURIComponent(slug)}`, {
        method: 'DELETE',
        headers: signature ? { 'X-Request-Signature': signature } : {},
      }, false),
    
    publishApp: (slug: string) =>
      fetchAPI(`/admin/apps/${encodeURIComponent(slug)}/publish`, {
        method: 'PATCH',
      }, false),
    
    unpublishApp: (slug: string) =>
      fetchAPI(`/admin/apps/${encodeURIComponent(slug)}/unpublish`, {
        method: 'PATCH',
      }, false),
    
    generateSignature: (payload: string) =>
      fetchAPI('/admin/generate-signature', {
        method: 'POST',
        body: JSON.stringify({ payload }),
      }, false),
  },
}

// Health check utility
export async function checkHealth(): Promise<{ healthy: boolean; version?: string }> {
  try {
    const response = await fetch(`${API_BASE}/health`, {
      method: 'GET',
      cache: 'no-cache',
    })
    
    if (!response.ok) {
      return { healthy: false }
    }
    
    const data = await response.json()
    return { healthy: data.status === 'healthy', version: data.version }
  } catch {
    return { healthy: false }
  }
}
