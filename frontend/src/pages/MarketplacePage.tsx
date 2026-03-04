import Hero from '../components/Hero'
import CategoryFilter from '../components/CategoryFilter'
import SortDropdown from '../components/SortDropdown'
import AppGrid from '../components/AppGrid'
import { useMarketplace } from '../contexts/MarketplaceContext'

export default function MarketplacePage() {
  const { totalApps } = useMarketplace()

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
      <AppGrid />
    </div>
  )
}
