import { useEffect } from 'react'

interface SEOProps {
  title?: string
  description?: string
  image?: string
  url?: string
  type?: string
  noindex?: boolean
}

export default function SEO({
  title = 'SourceSage App Marketplace',
  description = 'Discover and install apps that extend your SourceSage marketplace experience.',
  image = 'https://sourcesage.co/og-image.png',
  url = 'https://sourcesage.co/app-marketplace',
  type = 'website',
  noindex = false
}: SEOProps) {
  useEffect(() => {
    // Update document title
    document.title = title

    // Helper to update or create meta tag
    const setMeta = (name: string, content: string, property = false) => {
      const selector = property ? `meta[property="${name}"]` : `meta[name="${name}"]`
      let meta = document.querySelector(selector) as HTMLMetaElement
      
      if (!meta) {
        meta = document.createElement('meta')
        if (property) {
          meta.setAttribute('property', name)
        } else {
          meta.setAttribute('name', name)
        }
        document.head.appendChild(meta)
      }
      meta.content = content
    }

    // Standard meta tags
    setMeta('description', description)
    if (noindex) {
      setMeta('robots', 'noindex, nofollow')
    }

    // Open Graph
    setMeta('og:title', title, true)
    setMeta('og:description', description, true)
    setMeta('og:image', image, true)
    setMeta('og:url', url, true)
    setMeta('og:type', type, true)

    // Twitter Card
    setMeta('twitter:card', 'summary_large_image')
    setMeta('twitter:title', title)
    setMeta('twitter:description', description)
    setMeta('twitter:image', image)

    // Cleanup not needed as we want to keep the meta tags
  }, [title, description, image, url, type, noindex])

  return null
}
