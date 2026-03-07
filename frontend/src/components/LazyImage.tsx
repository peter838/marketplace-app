/**
 * LazyImage Component
 * 
 * A performant image component with lazy loading, blur placeholder,
 * and smooth fade-in transitions. Uses Intersection Observer for
 * efficient viewport detection.
 */

import { useState, useEffect, useRef, useCallback } from 'react'

export interface LazyImageProps {
  /** Image source URL */
  src: string
  /** Alt text for accessibility */
  alt: string
  /** Optional placeholder image (low-res or blur) */
  placeholderSrc?: string
  /** Blur hash for placeholder (optional) */
  blurHash?: string
  /** Aspect ratio to prevent layout shift */
  aspectRatio?: number
  /** Object fit style */
  objectFit?: 'cover' | 'contain' | 'fill' | 'none' | 'scale-down'
  /** Optional className for the container */
  className?: string
  /** Optional className for the image */
  imgClassName?: string
  /** Root margin for intersection observer */
  rootMargin?: string
  /** Whether to lazy load (false for above-fold images) */
  lazy?: boolean
  /** Callback when image loads */
  onLoad?: () => void
  /** Callback on error */
  onError?: () => void
  /** Loading priority */
  priority?: 'high' | 'low' | 'auto'
  /** Image sizes for responsive images */
  sizes?: string
  /** Srcset for responsive images */
  srcSet?: string
}

/**
 * Generate a simple blur hash placeholder (CSS gradient fallback)
 */
function generateBlurPlaceholder(): string {
  // Returns a subtle gradient that works as generic placeholder
  return 'linear-gradient(135deg, #f3f4f6 0%, #e5e7eb 50%, #f3f4f6 100%)'
}

/**
 * LazyImage - Lazy loading image with blur placeholder
 */
export function LazyImage({
  src,
  alt,
  placeholderSrc,
  blurHash,
  aspectRatio,
  objectFit = 'cover',
  className = '',
  imgClassName = '',
  rootMargin = '50px',
  lazy = true,
  onLoad,
  onError,
  priority = 'auto',
  sizes,
  srcSet,
}: LazyImageProps) {
  const [isLoaded, setIsLoaded] = useState(false)
  const [isInView, setIsInView] = useState(!lazy)
  const [hasError, setHasError] = useState(false)
  const [currentSrc, setCurrentSrc] = useState(lazy ? placeholderSrc || '' : src)
  const containerRef = useRef<HTMLDivElement>(null)
  const imageRef = useRef<HTMLImageElement>(null)

  // Intersection Observer for lazy loading
  useEffect(() => {
    if (!lazy || isInView) return

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsInView(true)
          observer.disconnect()
        }
      },
      {
        rootMargin,
        threshold: 0,
      }
    )

    if (containerRef.current) {
      observer.observe(containerRef.current)
    }

    return () => observer.disconnect()
  }, [lazy, rootMargin, isInView])

  // Load image when in view
  useEffect(() => {
    if (!isInView || hasError) return

    // If we already have the full src, mark as loaded
    if (currentSrc === src && imageRef.current?.complete) {
      setIsLoaded(true)
      return
    }

    // Preload the image
    const img = new Image()
    
    img.onload = () => {
      setCurrentSrc(src)
      setIsLoaded(true)
      onLoad?.()
    }
    
    img.onerror = () => {
      setHasError(true)
      onError?.()
    }

    if (srcSet) {
      img.srcset = srcSet
    }
    img.sizes = sizes || ''
    img.src = src

    return () => {
      img.onload = null
      img.onerror = null
    }
  }, [isInView, src, srcSet, sizes, currentSrc, hasError, onLoad, onError])

  const handleImageLoad = useCallback(() => {
    setIsLoaded(true)
    onLoad?.()
  }, [onLoad])

  const handleImageError = useCallback(() => {
    setHasError(true)
    onError?.()
  }, [onError])

  // Calculate padding for aspect ratio
  const paddingBottom = aspectRatio 
    ? `${(1 / aspectRatio) * 100}%` 
    : undefined

  // Placeholder style
  const placeholderStyle: React.CSSProperties = blurHash 
    ? { backgroundImage: blurHash, backgroundSize: 'cover' }
    : { background: generateBlurPlaceholder() }

  return (
    <div
      ref={containerRef}
      className={`relative overflow-hidden ${className}`}
      style={paddingBottom ? { paddingBottom } : undefined}
    >
      {/* Placeholder / Background */}
      {!isLoaded && (
        <div
          className="absolute inset-0 animate-pulse"
          style={placeholderStyle}
        />
      )}

      {/* Error State */}
      {hasError && (
        <div className="absolute inset-0 flex items-center justify-center bg-gray-100">
          <svg
            className="w-12 h-12 text-gray-400"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={1.5}
              d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"
            />
          </svg>
        </div>
      )}

      {/* Actual Image */}
      <img
        ref={imageRef}
        src={currentSrc}
        alt={alt}
        srcSet={srcSet}
        sizes={sizes}
        onLoad={handleImageLoad}
        onError={handleImageError}
        loading={lazy ? 'lazy' : 'eager'}
        decoding={priority === 'high' ? 'sync' : 'async'}
        className={`
          absolute inset-0 w-full h-full
          transition-opacity duration-500 ease-out
          ${isLoaded ? 'opacity-100' : 'opacity-0'}
          ${imgClassName}
        `}
        style={{ objectFit }}
      />
    </div>
  )
}

/**
 * LazyImageGrid - Grid of lazy-loaded images with staggered loading
 */
export interface LazyImageGridProps {
  images: Array<{
    src: string
    alt: string
    href?: string
  }>
  columns?: 2 | 3 | 4
  gap?: number
  aspectRatio?: number
  className?: string
}

export function LazyImageGrid({
  images,
  columns = 3,
  gap = 16,
  aspectRatio = 16 / 9,
  className = '',
}: LazyImageGridProps) {
  const gridCols = {
    2: 'grid-cols-2',
    3: 'grid-cols-2 md:grid-cols-3',
    4: 'grid-cols-2 md:grid-cols-4',
  }

  return (
    <div 
      className={`grid ${gridCols[columns]} ${className}`}
      style={{ gap: `${gap}px` }}
    >
      {images.map((image, index) => {
        const content = (
          <LazyImage
            src={image.src}
            alt={image.alt}
            aspectRatio={aspectRatio}
            className="rounded-lg"
            rootMargin="100px"
            lazy={index > 3} // Eager load first 4 images
          />
        )

        return image.href ? (
          <a
            key={index}
            href={image.href}
            target="_blank"
            rel="noopener noreferrer"
            className="block hover:opacity-90 transition-opacity"
          >
            {content}
          </a>
        ) : (
          <div key={index}>{content}</div>
        )
      })}
    </div>
  )
}

/**
 * Avatar component with lazy loading and fallback
 */
export interface LazyAvatarProps {
  src?: string | null
  alt: string
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl'
  className?: string
}

export function LazyAvatar({
  src,
  alt,
  size = 'md',
  className = '',
}: LazyAvatarProps) {
  const [error, setError] = useState(false)

  const sizeClasses = {
    xs: 'w-6 h-6 text-xs',
    sm: 'w-8 h-8 text-sm',
    md: 'w-12 h-12 text-base',
    lg: 'w-16 h-16 text-lg',
    xl: 'w-24 h-24 text-xl',
  }

  const initials = alt
    .split(' ')
    .map((n) => n[0])
    .join('')
    .toUpperCase()
    .slice(0, 2)

  if (error || !src) {
    return (
      <div
        className={`
          ${sizeClasses[size]}
          rounded-full bg-gradient-to-br from-primary-400 to-primary-600
          flex items-center justify-center text-white font-semibold
          ${className}
        `}
      >
        {initials}
      </div>
    )
  }

  return (
    <LazyImage
      src={src}
      alt={alt}
      className={`${sizeClasses[size]} rounded-full ${className}`}
      objectFit="cover"
      lazy={true}
      onError={() => setError(true)}
    />
  )
}

/**
 * Preload critical images
 */
export function preloadImage(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve()
    img.onerror = reject
    img.src = src
  })
}

/**
 * Preload multiple images
 */
export function preloadImages(srcs: string[]): Promise<void[]> {
  return Promise.all(srcs.map(preloadImage))
}

export default LazyImage
