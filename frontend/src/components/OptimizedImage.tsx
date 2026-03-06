import { useState, useEffect, ImgHTMLAttributes } from 'react'
import { useIntersectionObserver } from '../hooks/useIntersectionObserver'

interface OptimizedImageProps extends ImgHTMLAttributes<HTMLImageElement> {
  src: string
  alt: string
  placeholderSrc?: string
  lazy?: boolean
  rootMargin?: string
}

/**
 * Optimized image component with lazy loading and blur-up effect
 */
export function OptimizedImage({
  src,
  alt,
  placeholderSrc,
  lazy = true,
  rootMargin = '50px',
  className = '',
  ...props
}: OptimizedImageProps) {
  const [isLoaded, setIsLoaded] = useState(false)
  const [imageSrc, setImageSrc] = useState(lazy ? placeholderSrc || '' : src)
  const [ref, isIntersecting] = useIntersectionObserver<HTMLDivElement>({
    rootMargin,
    triggerOnce: true,
  })

  useEffect(() => {
    if (!lazy || isIntersecting) {
      const img = new Image()
      img.src = src
      img.onload = () => {
        setImageSrc(src)
        setIsLoaded(true)
      }
      img.onerror = () => {
        // Fallback to placeholder on error
        setImageSrc(placeholderSrc || 'https://placehold.co/400x400?text=Error')
        setIsLoaded(true)
      }
    }
  }, [src, lazy, isIntersecting, placeholderSrc])

  return (
    <div ref={ref} className={`relative overflow-hidden ${className}`}>
      <img
        src={imageSrc}
        alt={alt}
        className={`w-full h-full object-cover transition-opacity duration-300 ${
          isLoaded ? 'opacity-100' : 'opacity-0'
        }`}
        onLoad={() => setIsLoaded(true)}
        {...props}
      />
      {!isLoaded && (
        <div className="absolute inset-0 bg-gray-200 animate-pulse" />
      )}
    </div>
  )
}

/**
 * Avatar image component with fallback
 */
export function Avatar({
  src,
  alt,
  size = 'md',
  className = '',
}: {
  src?: string | null
  alt: string
  size?: 'sm' | 'md' | 'lg' | 'xl'
  className?: string
}) {
  const [error, setError] = useState(false)
  
  const sizeClasses = {
    sm: 'w-8 h-8',
    md: 'w-12 h-12',
    lg: 'w-16 h-16',
    xl: 'w-24 h-24',
  }

  if (error || !src) {
    return (
      <div
        className={`${sizeClasses[size]} rounded-full bg-gradient-to-br from-primary-400 to-primary-600 flex items-center justify-center text-white font-semibold ${className}`}
      >
        {alt.charAt(0).toUpperCase()}
      </div>
    )
  }

  return (
    <img
      src={src}
      alt={alt}
      onError={() => setError(true)}
      className={`${sizeClasses[size]} rounded-full object-cover ${className}`}
      loading="lazy"
    />
  )
}
