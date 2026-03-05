import { AppDetail, AppListResponse, CategoryList } from '../types'

// Use relative URL for same-origin requests (works with Vercel rewrites)
// In development, use localhost:8000
const API_BASE = (import.meta.env as any).VITE_API_URL || ((import.meta as any).env.DEV ? 'http://localhost:8000' : '/api')

async function fetchAPI<T>(url: string): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`)
  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: 'Unknown error' }))
    throw new Error(error.error || `HTTP ${response.status}`)
  }
  return response.json()
}

export const api = {
  marketplace: {
    listApps: (params?: { page?: number; per_page?: number; category?: string; search?: string; sort_by?: string }) =>
      fetchAPI<AppListResponse>(`/marketplace/apps?${new URLSearchParams(params as Record<string, string>)}`),
    getApp: (slug: string) => fetchAPI<AppDetail>(`/marketplace/apps/${slug}`),
    listCategories: () => fetchAPI<CategoryList>('/marketplace/categories'),
  },
}
