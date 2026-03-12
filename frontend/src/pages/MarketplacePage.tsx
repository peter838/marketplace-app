import { useEffect, useRef, useCallback } from 'react'
import Hero from '../components/Hero'
import CategoryFilter from '../components/CategoryFilter'
import SortDropdown from '../components/SortDropdown'
import AppGrid from '../components/AppGrid'
import { useMarketplace } from '../contexts/MarketplaceContext'
import { trackSearchImmediate, trackSearchResultClick } from '../utils/searchAnalytics'
import type { AppSummary } from '../types'

export default function MarketplacePage() {
  const { 
    totalApps, 
    apps, 
    searchQuery, 
    selectedCategory,
    sortBy,
    loading: isLoading 
  } = useMarketplace()
  
  // Track search timing
  const searchStartTime = useRef<number>(0)
  const lastTrackedQuery = useRef<string>('')
  const lastTrackedFilters = useRef<string>('')

  // Track search when results change
  useEffect(() => {
    // Only track when not loading and we have results
    if (isLoading) {
      // Record start time when search begins
      if (searchStartTime.current === 0) {
        searchStartTime.current = performance.now()
      }
      return
    }

    // Calculate response time
    const responseTimeMs = searchStartTime.current 
      ? Math.round(performance.now() - searchStartTime.current) 
      : undefined
    
    // Build filters object
    const filters: Record<string, string | undefined> = {
      category: selectedCategory || undefined,
      sort_by: sortBy,
    }
    
    // Create a unique key for this search combination
    const filterKey = JSON.stringify(filters)
    const shouldTrack = 
      searchQuery !== lastTrackedQuery.current ||
      filterKey !== lastTrackedFilters.current

    if (shouldTrack) {
      trackSearchImmediate(
        searchQuery,
        filters,
        totalApps,
        responseTimeMs
      ).catch(() => {
        // Silently fail - analytics should not break UX
      })

      lastTrackedQuery.current = searchQuery
      lastTrackedFilters.current = filterKey
    }

    // Reset timer for next search
    searchStartTime.current = 0
  }, [apps, isLoading, searchQuery, selectedCategory, sortBy, totalApps])

  // Handle app click tracking
  const handleAppClick = useCallback((app: AppSummary, index: number) => {
    // Track the click with position (1-indexed)
    trackSearchResultClick(app.id, index + 1).catch(() => {
      // Silently fail
    })
  }, [])

  return (
    <div>
      <Hero />
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
        <div>
          <h2 className="text-xl font-semibold text-gray-900">Browse Apps</h2>
          <p className="text-sm text-gray-500">{totalApps} apps available</p>
        </div>
        <SortDropdown />
      </div>
      <CategoryFilter />
      <AppGrid onAppClick={handleAppClick} />
    </div>
  )
}
