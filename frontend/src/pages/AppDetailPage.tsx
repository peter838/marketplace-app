import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { ArrowLeft, Star, Download, ExternalLink, Loader2 } from 'lucide-react'
import { AppDetail } from '../types'
import { api } from '../utils/api'
import { formatNumber } from '../utils/helpers'
import { FeedbackWidget, InlineFeedback } from '../components/FeedbackWidget'
import { LazyImage } from '../components/LazyImage'
import { InstallProvider, InstallButton } from '../components/InstallContext'

/**
 * App detail page with install functionality
 */
export default function AppDetailPage() {
  const { slug } = useParams<{ slug: string }>()
  const [app, setApp] = useState<AppDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const load = async () => {
      if (!slug) return
      try {
        const data = await api.marketplace.getApp(slug)
        setApp(data)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [slug])

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto animate-pulse">
        <div className="h-8 bg-gray-200 rounded w-1/4 mb-6" />
        <div className="flex gap-6">
          <div className="w-24 h-24 bg-gray-200 rounded-xl" />
          <div className="flex-1 space-y-3">
            <div className="h-6 bg-gray-200 rounded w-1/3" />
            <div className="h-4 bg-gray-200 rounded w-1/4" />
          </div>
        </div>
      </div>
    )
  }

  if (error || !app) {
    return (
      <div className="max-w-4xl mx-auto text-center py-12">
        <p className="text-red-600">{error || 'App not found'}</p>
        <Link to="/" className="mt-4 inline-flex items-center gap-2 text-primary-600">
          <ArrowLeft className="w-4 h-4" /> Back
        </Link>
      </div>
    )
  }

  return (
    <InstallProvider appSlug={slug}>
      <div className="max-w-4xl mx-auto">
        <Link to="/" className="inline-flex items-center gap-2 text-gray-600 hover:text-gray-900 mb-6">
          <ArrowLeft className="w-4 h-4" /> Back to Marketplace
        </Link>

        <div className="bg-white rounded-2xl border border-gray-200 overflow-hidden">
          <div className="p-6 md:p-8">
            <div className="flex flex-col md:flex-row md:items-start gap-6">
              <LazyImage
                src={app.logo_url || 'https://placehold.co/128x128'}
                alt={app.name}
                className="w-24 h-24 md:w-32 md:h-32 rounded-2xl flex-shrink-0"
                objectFit="cover"
                lazy={false}
              />

              <div className="flex-1">
                <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
                  <div>
                    <h1 className="text-2xl md:text-3xl font-bold text-gray-900">{app.name}</h1>
                    <p className="text-gray-500 mt-1">{app.developer_name}</p>
                  </div>

                  <InstallButton appSlug={slug} />
                </div>

                <div className="flex items-center gap-6 mt-4">
                  <div className="flex items-center gap-1">
                    <Star className="w-5 h-5 text-yellow-400 fill-yellow-400" />
                    <span className="font-semibold text-gray-900">{app.average_rating.toFixed(1)}</span>
                    <span className="text-gray-500">({app.review_count} reviews)</span>
                  </div>
                  <div className="flex items-center gap-1 text-gray-600">
                    <Download className="w-5 h-5" />
                    <span>{formatNumber(app.install_count)} installs</span>
                  </div>
                </div>
              </div>
            </div>

            {app.description && (
              <div className="mt-8">
                <h2 className="text-lg font-semibold text-gray-900 mb-3">About</h2>
                <p className="text-gray-600 leading-relaxed whitespace-pre-line">{app.description}</p>
              </div>
            )}

            {app.key_features?.length > 0 && (
              <div className="mt-8">
                <h2 className="text-lg font-semibold text-gray-900 mb-3">Key Features</h2>
                <ul className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {app.key_features.map((feature, i) => (
                    <li key={i} className="flex items-center gap-2 text-gray-600">
                      <span className="w-1.5 h-1.5 bg-primary-600 rounded-full" />
                      {feature}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {app.screenshots?.length > 0 && (
              <div className="mt-8">
                <h2 className="text-lg font-semibold text-gray-900 mb-3">Screenshots</h2>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                  {app.screenshots.map((url, i) => (
                    <LazyImage
                      key={i}
                      src={url}
                      alt={`Screenshot ${i + 1}`}
                      className="rounded-lg border border-gray-200 aspect-video"
                      objectFit="cover"
                      aspectRatio={16 / 9}
                      lazy={i > 2}
                    />
                  ))}
                </div>
              </div>
            )}

            <div className="mt-8 pt-8 border-t border-gray-100">
              <div className="flex flex-wrap gap-4">
                {app.website_url && (
                  <a
                    href={app.website_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-2 text-primary-600 hover:text-primary-700"
                  >
                    <ExternalLink className="w-4 h-4" />
                    Website
                  </a>
                )}
                {app.documentation_url && (
                  <a
                    href={app.documentation_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-2 text-primary-600 hover:text-primary-700"
                  >
                    <ExternalLink className="w-4 h-4" />
                    Documentation
                  </a>
                )}
              </div>
            </div>

            {/* Inline Feedback Section */}
            <div className="mt-8 pt-8 border-t border-gray-100">
              <InlineFeedback
                pageUrl={typeof window !== 'undefined' ? window.location.href : ''}
                className="max-w-md"
              />
            </div>
          </div>
        </div>

        {/* Floating Feedback Widget */}
        <FeedbackWidget />
      </div>
    </InstallProvider>
  )
}
