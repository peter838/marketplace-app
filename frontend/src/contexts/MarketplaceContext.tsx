import { createContext, useContext, useState, useCallback, ReactNode, useEffect } from 'react'
import { AppSummary, Category, SortOption } from '../types'
import { api } from '../utils/api'

interface MarketplaceContextType {
  apps: AppSummary[]
  categories: Category[]
  loading: boolean
  error: string | null
  selectedCategory: string | null
  searchQuery: string
  sortBy: SortOption
  totalApps: number
  currentPage: number
  totalPages: number
  fetchApps: (page?: number) => Promise<void>
  fetchCategories: () => Promise<void>
  setSelectedCategory: (slug: string | null) => void
  setSearchQuery: (query: string) => void
  setSortBy: (sort: SortOption) => void
}

const MarketplaceContext = createContext<MarketplaceContextType | undefined>(undefined)

export function MarketplaceProvider({ children }: { children: ReactNode }) {
  const [apps, setApps] = useState<AppSummary[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<SortOption>('newest')
  const [totalApps, setTotalApps] = useState(0)
  const [currentPage, setCurrentPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)

  const fetchApps = useCallback(async (page = 1) => {
    setLoading(true)
    setError(null)
    try {
      const response = await api.marketplace.listApps({
        page,
        per_page: 12,
        category: selectedCategory || undefined,
        search: searchQuery || undefined,
        sort_by: sortBy,
      })
      setApps(response.items)
      setTotalApps(response.total)
      setCurrentPage(response.page)
      setTotalPages(response.pages)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch apps')
    } finally {
      setLoading(false)
    }
  }, [selectedCategory, searchQuery, sortBy])

  const fetchCategories = useCallback(async () => {
    try {
      const data = await api.marketplace.listCategories()
      setCategories(data.items)
    } catch (err) {
      console.error('Failed to fetch categories:', err)
    }
  }, [])

  useEffect(() => {
    fetchCategories()
  }, [fetchCategories])

  return (
    <MarketplaceContext.Provider
      value={{
        apps,
        categories,
        loading,
        error,
        selectedCategory,
        searchQuery,
        sortBy,
        totalApps,
        currentPage,
        totalPages,
        fetchApps,
        fetchCategories,
        setSelectedCategory,
        setSearchQuery,
        setSortBy,
      }}
    >
      {children}
    </MarketplaceContext.Provider>
  )
}

export function useMarketplace() {
  const context = useContext(MarketplaceContext)
  if (context === undefined) {
    throw new Error('useMarketplace must be used within a MarketplaceProvider')
  }
  return context
}
