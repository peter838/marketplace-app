import { Link } from 'react-router-dom'
import { Star, Download, ArrowUpRight } from 'lucide-react'
import { AppSummary } from '../types'
import { formatNumber } from '../utils/helpers'
import { Avatar } from './OptimizedImage'

interface Props {
  app: AppSummary
}

export default function AppCard({ app }: Props) {
  return (
    <Link
      to={`/apps/${app.slug}`}
      className="group bg-white rounded-xl border border-gray-200 overflow-hidden hover:shadow-lg hover:border-primary-200 transition-all duration-200"
      aria-label={`View ${app.name} app details`}
    >
      <div className="p-5">
        <div className="flex items-start gap-4">
          <Avatar
            src={app.logo_url}
            alt={app.name}
            size="lg"
            className="flex-shrink-0 rounded-xl"
          />
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2">
              <h3 className="font-semibold text-gray-900 group-hover:text-primary-600 transition-colors truncate">
                {app.name}
              </h3>
              <ArrowUpRight className="w-4 h-4 text-gray-400 opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
            <p className="text-sm text-gray-500 mb-1">{app.developer_name}</p>
            <p className="text-sm text-gray-600 line-clamp-2">{app.short_description}</p>
          </div>
        </div>
        
        <div className="flex items-center justify-between mt-4 pt-4 border-t border-gray-100">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1" title={`${app.average_rating.toFixed(1)} rating`}>
              <Star className="w-4 h-4 text-yellow-400 fill-yellow-400" />
              <span className="text-sm font-medium text-gray-700">{app.average_rating.toFixed(1)}</span>
            </div>
            <div className="flex items-center gap-1 text-gray-500" title={`${formatNumber(app.install_count)} installs`}>
              <Download className="w-4 h-4" />
              <span className="text-sm">{formatNumber(app.install_count)}</span>
            </div>
          </div>
          
          {app.pricing_type && app.pricing_type !== 'free' && (
            <span className="text-xs px-2 py-1 bg-primary-50 text-primary-700 rounded-full font-medium">
              {app.pricing_type === 'paid' ? 'Paid' : 'Freemium'}
            </span>
          )}
        </div>
      </div>
    </Link>
  )
}
