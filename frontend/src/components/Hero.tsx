import { Search } from 'lucide-react'
import { useMarketplace } from '../contexts/MarketplaceContext'

export default function Hero() {
  const { searchQuery, setSearchQuery, fetchApps } = useMarketplace()

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    fetchApps(1)
  }

  return (
    <div className="bg-gradient-to-br from-primary-600 to-primary-800 rounded-2xl p-8 md:p-12 mb-8">
      <div className="max-w-2xl mx-auto text-center">
        <h1 className="text-3xl md:text-4xl font-bold text-white mb-4">
          Discover Apps for SourceSage
        </h1>
        <p className="text-primary-100 text-lg mb-8">
          Browse and install apps that extend your SourceSage marketplace experience
        </p>
        <form onSubmit={handleSearch} className="relative max-w-md mx-auto">
          <input
            type="text"
            placeholder="Search apps..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-12 pr-4 py-3 rounded-xl border-0 focus:ring-2 focus:ring-white/50 text-gray-900"
          />
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
        </form>
      </div>
    </div>
  )
}
