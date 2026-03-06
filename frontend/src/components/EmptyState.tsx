import { PackageSearch, SearchX, WifiOff, AlertCircle } from 'lucide-react'

interface Props {
  type?: 'empty' | 'search' | 'error' | 'offline'
  title?: string
  description?: string
  action?: {
    label: string
    onClick: () => void
  }
}

const config = {
  empty: {
    icon: PackageSearch,
    defaultTitle: 'No apps found',
    defaultDescription: 'There are no apps available at the moment.'
  },
  search: {
    icon: SearchX,
    defaultTitle: 'No results found',
    defaultDescription: 'Try adjusting your search or filters to find what you\'re looking for.'
  },
  error: {
    icon: AlertCircle,
    defaultTitle: 'Something went wrong',
    defaultDescription: 'We encountered an error while loading the data. Please try again.'
  },
  offline: {
    icon: WifiOff,
    defaultTitle: 'You\'re offline',
    defaultDescription: 'Please check your internet connection and try again.'
  }
}

export default function EmptyState({
  type = 'empty',
  title,
  description,
  action
}: Props) {
  const { icon: Icon, defaultTitle, defaultDescription } = config[type]

  return (
    <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
      <div className="w-16 h-16 bg-gray-100 rounded-full flex items-center justify-center mb-4">
        <Icon className="w-8 h-8 text-gray-400" />
      </div>
      
      <h3 className="text-lg font-semibold text-gray-900 mb-2">
        {title || defaultTitle}
      </h3>
      
      <p className="text-gray-500 max-w-md mb-6">
        {description || defaultDescription}
      </p>
      
      {action && (
        <button
          onClick={action.onClick}
          className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
        >
          {action.label}
        </button>
      )}
    </div>
  )
}
