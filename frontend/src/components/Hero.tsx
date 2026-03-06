import { Search, Sparkles } from 'lucide-react'
import { useMarketplace } from '../contexts/MarketplaceContext'
import { useDebounce } from '../hooks/useDebounce'
import { useEffect, useState } from 'react'

export default function Hero() {
  const { searchQuery, setSearchQuery, fetchApps } = useMarketplace()
  const [localQuery, setLocalQuery] = useState(searchQuery)
  
  // Debounce the search query to avoid excessive API calls
  const debouncedQuery = useDebounce(localQuery, 300)
  
  // Update context when debounced query changes
  useEffect(() => {
    if (debouncedQuery !== searchQuery) {
      setSearchQuery(debouncedQuery)
      fetchApps(1)
    }
  }, [debouncedQuery, searchQuery, setSearchQuery, fetchApps])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    // Immediate search on form submit
    setSearchQuery(localQuery)
    fetchApps(1)
  }

  return (
    <div className="relative bg-gradient-to-br from-primary-600 to-primary-800 rounded-2xl p-8 md:p-12 mb-8 overflow-hidden">
      {/* Background decoration */}
      <div className="absolute inset-0 opacity-10">
        <div className="absolute top-0 right-0 w-64 h-64 bg-white rounded-full blur-3xl transform translate-x-1/2 -translate-y-1/2" />
        <div className="absolute bottom-0 left-0 w-48 h-48 bg-white rounded-full blur-3xl transform -translate-x-1/2 translate-y-1/2" />
      </div>
      
      <div className="relative max-w-2xl mx-auto text-center">
        <div className="inline-flex items-center gap-2 px-3 py-1 bg-white/10 rounded-full text-white/90 text-sm mb-4">
          <Sparkles className="w-4 h-4" />
          <span>New apps added weekly</span>
        </div>
        
        <h1 className="text-3xl md:text-4xl font-bold text-white mb-4">
          Discover Apps for SourceSage
        </h1>
        <p className="text-primary-100 text-lg mb-8">
          Browse and install apps that extend your SourceSage marketplace experience
        </p>
        <form onSubmit={handleSubmit} className="relative max-w-md mx-auto">
          <input
            type="text"
            placeholder="Search apps..."
            value={localQuery}
            onChange={(e) => setLocalQuery(e.target.value)}
            className="w-full pl-12 pr-4 py-3 rounded-xl border-0 focus:ring-2 focus:ring-white/50 text-gray-900 shadow-lg transition-shadow"
            aria-label="Search apps"
          />
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
        </form>
      </div>
    </div>
  )
}
