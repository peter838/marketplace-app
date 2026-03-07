/**
 * Search Analytics Utility
 * 
 * Tracks search queries, filters used, and result clicks for analytics.
 * Provides insights into user search behavior and popular queries.
 */

import { api } from './api'

// Types
export interface SearchFilters {
  category?: string
  sort_by?: string
  [key: string]: string | undefined
}

export interface SearchEvent {
  query: string
  filters: SearchFilters
  resultsCount: number
  timestamp: number
  responseTimeMs?: number
}

export interface SearchClickEvent {
  query: string
  appId: string
  position: number
  timestamp: number
}

export interface TrendingSearch {
  query: string
  count: number
}

// Session management
const SESSION_KEY = 'marketplace_session_id'
const SESSION_DURATION = 24 * 60 * 60 * 1000 // 24 hours

/**
 * Generate or retrieve session ID for anonymous tracking
 */
function getSessionId(): string {
  let sessionId = sessionStorage.getItem(SESSION_KEY)
  
  if (!sessionId) {
    sessionId = `${Date.now()}-${Math.random().toString(36).substring(2, 11)}`
    sessionStorage.setItem(SESSION_KEY, sessionId)
  }
  
  return sessionId
}

/**
 * Get stored search context for click tracking
 */
function getLastSearchQuery(): string {
  return sessionStorage.getItem('last_search_query') || ''
}

function setLastSearchQuery(query: string): void {
  sessionStorage.setItem('last_search_query', query)
}

// Debounce timer for search tracking
let searchDebounceTimer: ReturnType<typeof setTimeout> | null = null
const SEARCH_DEBOUNCE_MS = 1000 // Wait 1 second after typing stops

/**
 * Track a search query event
 * 
 * @param query - The search query string
 * @param filters - Applied filters (category, sort, etc.)
 * @param resultsCount - Number of results returned
 * @param responseTimeMs - Search response time in milliseconds
 */
export async function trackSearch(
  query: string,
  filters: SearchFilters = {},
  resultsCount: number,
  responseTimeMs?: number
): Promise<void> {
  // Don't track empty queries
  if (!query || query.trim().length === 0) {
    return
  }

  const trimmedQuery = query.trim()
  
  // Store for click tracking
  setLastSearchQuery(trimmedQuery)
  
  // Debounce to avoid tracking every keystroke
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer)
  }
  
  searchDebounceTimer = setTimeout(async () => {
    try {
      await api.post('/analytics/search/track', {
        query: trimmedQuery,
        filters,
        results_count: resultsCount,
        response_time_ms: responseTimeMs,
      })
    } catch (error) {
      // Silently fail - analytics should not break user experience
      if (process.env.NODE_ENV === 'development') {
        console.warn('Failed to track search:', error)
      }
    }
  }, SEARCH_DEBOUNCE_MS)
}

/**
 * Track immediate search (without debounce)
 * Use this for explicit search actions (e.g., pressing Enter)
 */
export async function trackSearchImmediate(
  query: string,
  filters: SearchFilters = {},
  resultsCount: number,
  responseTimeMs?: number
): Promise<void> {
  if (!query || query.trim().length === 0) {
    return
  }

  const trimmedQuery = query.trim()
  setLastSearchQuery(trimmedQuery)
  
  // Clear any pending debounced search
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer)
    searchDebounceTimer = null
  }
  
  try {
    await api.post('/analytics/search/track', {
      query: trimmedQuery,
      filters,
      results_count: resultsCount,
      response_time_ms: responseTimeMs,
    })
  } catch (error) {
    if (process.env.NODE_ENV === 'development') {
      console.warn('Failed to track search:', error)
    }
  }
}

/**
 * Track when a user clicks on a search result
 * 
 * @param appId - ID of the clicked app
 * @param position - Position in results (1-indexed)
 * @param query - Optional query override (uses last search if not provided)
 */
export async function trackSearchResultClick(
  appId: string,
  position: number,
  query?: string
): Promise<void> {
  const searchQuery = query || getLastSearchQuery()
  
  if (!searchQuery) {
    return
  }
  
  try {
    await api.post('/analytics/search/click', {
      query: searchQuery,
      app_id: appId,
      position,
    })
  } catch (error) {
    if (process.env.NODE_ENV === 'development') {
      console.warn('Failed to track search click:', error)
    }
  }
}

/**
 * Get trending searches
 * 
 * @param limit - Maximum number of results
 * @returns Array of trending searches
 */
export async function getTrendingSearches(limit: number = 10): Promise<TrendingSearch[]> {
  try {
    const response = await api.get<{ query: string; count: number }[]>(
      `/analytics/trending?limit=${limit}`
    )
    return response.map(item => ({
      query: item.query,
      count: item.count,
    }))
  } catch (error) {
    if (process.env.NODE_ENV === 'development') {
      console.warn('Failed to get trending searches:', error)
    }
    return []
  }
}

/**
 * Hook-compatible search tracking
 * Returns functions and state for React components
 */
export function useSearchAnalytics() {
  return {
    trackSearch,
    trackSearchImmediate,
    trackSearchResultClick,
    getTrendingSearches,
    getSessionId,
  }
}

/**
 * Clear search analytics session data
 */
export function clearSearchSession(): void {
  sessionStorage.removeItem(SESSION_KEY)
  sessionStorage.removeItem('last_search_query')
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer)
    searchDebounceTimer = null
  }
}

/**
 * Get search suggestions based on trending searches
 * 
 * @param partial - Partial query to match
 * @param limit - Maximum suggestions
 * @returns Filtered trending searches matching the partial query
 */
export async function getSearchSuggestions(
  partial: string,
  limit: number = 5
): Promise<TrendingSearch[]> {
  if (!partial || partial.length < 2) {
    return []
  }
  
  try {
    const trending = await getTrendingSearches(20)
    const lowerPartial = partial.toLowerCase()
    
    return trending
      .filter(item => item.query.toLowerCase().includes(lowerPartial))
      .slice(0, limit)
  } catch (error) {
    return []
  }
}
