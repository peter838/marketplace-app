import { useEffect } from 'react'
import { useMarketplace } from '../contexts/MarketplaceContext'
import AppCard from './AppCard'
import type { AppSummary } from '../types'

interface AppGridProps {
  /** Callback when an app card is clicked */
  onAppClick?: (app: AppSummary, index: number) => void
}

export default function AppGrid({ onAppClick }: AppGridProps) {
  const { apps, loading, error, fetchApps } = useMarketplace()

  useEffect(() => {
    fetchApps(1)
  }, [])

  const handleAppClick = (app: AppSummary, index: number) => {
    onAppClick?.(app, index)
  }

  if (loading && apps.length === 0) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="bg-white rounded-xl border border-gray-200 p-5 animate-pulse">
            <div className="flex items-start gap-4">
              <div className="w-16 h-16 bg-gray-200 rounded-xl" />
              <div className="flex-1 space-y-2">
                <div className="h-4 bg-gray-200 rounded w-3/4" />
                <div className="h-3 bg-gray-200 rounded w-1/2" />
              </div>
            </div>
          </div>
        ))}
      </div>
    )
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600">{error}</p>
        <button
          onClick={() => fetchApps(1)}
          className="mt-4 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700"
        >
          Try Again
        </button>
      </div>
    )
  }

  if (apps.length === 0) {
    return <div className="text-center py-12 text-gray-500">No apps found</div>
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {apps.map((app, index) => (
        <div key={app.id} onClick={() => handleAppClick(app, index)}>
          <AppCard app={app} />
        </div>
      ))}
    </div>
  )
}
