import { Link } from 'react-router-dom'
import { Star, Download } from 'lucide-react'
import { AppSummary } from '../types'
import { formatNumber } from '../utils/helpers'

interface Props {
  app: AppSummary
}

export default function AppCard({ app }: Props) {
  return (
    <Link
      to={`/apps/${app.slug}`}
      className="group bg-white rounded-xl border border-gray-200 overflow-hidden hover:shadow-lg transition-shadow"
    >
      <div className="p-5">
        <div className="flex items-start gap-4">
          <img
            src={app.logo_url || 'https://placehold.co/128x128'}
            alt={app.name}
            className="w-16 h-16 rounded-xl object-cover flex-shrink-0"
          />
          <div className="flex-1 min-w-0">
            <h3 className="font-semibold text-gray-900 group-hover:text-primary-600 transition-colors truncate">
              {app.name}
            </h3>
            <p className="text-sm text-gray-500 mb-1">{app.developer_name}</p>
            <p className="text-sm text-gray-600 line-clamp-2">{app.short_description}</p>
          </div>
        </div>
        <div className="flex items-center justify-between mt-4 pt-4 border-t border-gray-100">
          <div className="flex items-center gap-1">
            <Star className="w-4 h-4 text-yellow-400 fill-yellow-400" />
            <span className="text-sm font-medium text-gray-700">{app.average_rating.toFixed(1)}</span>
          </div>
          <div className="flex items-center gap-1 text-gray-500">
            <Download className="w-4 h-4" />
            <span className="text-sm">{formatNumber(app.install_count)}</span>
          </div>
        </div>
      </div>
    </Link>
  )
}
