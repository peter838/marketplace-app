import { useState, useEffect, useRef, RefObject } from 'react'

interface UseIntersectionObserverOptions {
  threshold?: number | number[]
  root?: Element | null
  rootMargin?: string
  triggerOnce?: boolean
}

/**
 * Custom hook for Intersection Observer API
 * Useful for lazy loading, infinite scroll, and animations
 * 
 * @param options - IntersectionObserver options
 * @returns [ref, isIntersecting, entry] tuple
 * 
 * @example
 * const [ref, isVisible] = useIntersectionObserver({ threshold: 0.5 })
 * 
 * return (
 *   <div ref={ref}>
 *     {isVisible && <ExpensiveComponent />}
 *   </div>
 * )
 */
export function useIntersectionObserver<T extends Element = HTMLDivElement>(
  options: UseIntersectionObserverOptions = {}
): [RefObject<T>, boolean, IntersectionObserverEntry | null] {
  const { threshold = 0, root = null, rootMargin = '0px', triggerOnce = false } = options
  
  const ref = useRef<T>(null)
  const [isIntersecting, setIsIntersecting] = useState(false)
  const [entry, setEntry] = useState<IntersectionObserverEntry | null>(null)

  useEffect(() => {
    const element = ref.current
    if (!element) return

    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsIntersecting(entry.isIntersecting)
        setEntry(entry)
        
        if (entry.isIntersecting && triggerOnce) {
          observer.unobserve(element)
        }
      },
      { threshold, root, rootMargin }
    )

    observer.observe(element)

    return () => {
      observer.disconnect()
    }
  }, [threshold, root, rootMargin, triggerOnce])

  return [ref, isIntersecting, entry]
}

/**
 * Hook for infinite scroll functionality
 * 
 * @param callback - Function to call when bottom is reached
 * @param options - Additional options
 * @returns ref to attach to the trigger element
 * 
 * @example
 * const loadMoreRef = useInfiniteScroll(() => {
 *   fetchNextPage()
 * })
 * 
 * return (
 *   <>
 *     {items.map(item => <Item key={item.id} {...item} />)}
 *     <div ref={loadMoreRef} />
 *   </>
 * )
 */
export function useInfiniteScroll<T extends Element = HTMLDivElement>(
  callback: () => void,
  options: { hasMore?: boolean; isLoading?: boolean; rootMargin?: string } = {}
): RefObject<T> {
  const { hasMore = true, isLoading = false, rootMargin = '100px' } = options
  const [ref, isIntersecting] = useIntersectionObserver<T>({
    rootMargin,
    threshold: 0,
  })

  useEffect(() => {
    if (isIntersecting && hasMore && !isLoading) {
      callback()
    }
  }, [isIntersecting, hasMore, isLoading, callback])

  return ref
}
