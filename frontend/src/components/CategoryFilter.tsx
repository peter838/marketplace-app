import { useMarketplace } from '../contexts/MarketplaceContext'
import { cn } from '../utils/helpers'

export default function CategoryFilter() {
  const { categories, selectedCategory, setSelectedCategory, fetchApps } = useMarketplace()

  const handleClick = (slug: string | null) => {
    setSelectedCategory(slug)
    fetchApps(1)
  }

  return (
    <div className="flex flex-wrap gap-2 mb-6">
      <button
        onClick={() => handleClick(null)}
        className={cn(
          'px-4 py-2 rounded-full text-sm font-medium transition-colors',
          selectedCategory === null
            ? 'bg-primary-600 text-white'
            : 'bg-white text-gray-700 hover:bg-gray-100 border border-gray-200'
        )}
      >
        All
      </button>
      {categories.map((cat) => (
        <button
          key={cat.id}
          onClick={() => handleClick(cat.slug)}
          className={cn(
            'px-4 py-2 rounded-full text-sm font-medium transition-colors',
            selectedCategory === cat.slug
              ? 'bg-primary-600 text-white'
              : 'bg-white text-gray-700 hover:bg-gray-100 border border-gray-200'
          )}
        >
          {cat.name}
        </button>
      ))}
    </div>
  )
}
