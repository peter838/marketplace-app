import { useEffect, useRef } from 'react'
import * as Sentry from '@sentry/react'

interface PerformanceMetrics {
  fcp?: number  // First Contentful Paint
  lcp?: number  // Largest Contentful Paint
  fid?: number  // First Input Delay
  cls?: number  // Cumulative Layout Shift
  ttfb?: number // Time to First Byte
}

export function usePerformanceMonitor() {
  const metricsRef = useRef<PerformanceMetrics>({})

  useEffect(() => {
    if (typeof window === 'undefined' || !('performance' in window)) {
      return
    }

    // Observe First Contentful Paint
    const observeFCP = () => {
      const observer = new PerformanceObserver((list) => {
        const entries = list.getEntries()
        const fcp = entries[entries.length - 1] as PerformancePaintTiming
        metricsRef.current.fcp = fcp.startTime
        
        // Report slow FCP to Sentry
        if (fcp.startTime > 1800) {
          Sentry.captureMessage('Slow First Contentful Paint', {
            level: 'warning',
            extra: { fcp: fcp.startTime },
          })
        }
      })
      observer.observe({ entryTypes: ['paint'] })
      return observer
    }

    // Observe Largest Contentful Paint
    const observeLCP = () => {
      const observer = new PerformanceObserver((list) => {
        const entries = list.getEntries()
        const lastEntry = entries[entries.length - 1] as any
        metricsRef.current.lcp = lastEntry.startTime
        
        // Report slow LCP to Sentry
        if (lastEntry.startTime > 2500) {
          Sentry.captureMessage('Slow Largest Contentful Paint', {
            level: 'warning',
            extra: { lcp: lastEntry.startTime },
          })
        }
      })
      observer.observe({ entryTypes: ['largest-contentful-paint'] })
      return observer
    }

    // Observe First Input Delay
    const observeFID = () => {
      const observer = new PerformanceObserver((list) => {
        const entries = list.getEntries()
        const firstEntry = entries[0] as any
        metricsRef.current.fid = firstEntry.processingStart - firstEntry.startTime
        
        // Report slow FID to Sentry
        if (metricsRef.current.fid > 100) {
          Sentry.captureMessage('Slow First Input Delay', {
            level: 'warning',
            extra: { fid: metricsRef.current.fid },
          })
        }
      })
      observer.observe({ entryTypes: ['first-input'] })
      return observer
    }

    // Observe Cumulative Layout Shift
    const observeCLS = () => {
      let clsValue = 0
      const observer = new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          const layoutShift = entry as any
          if (!layoutShift.hadRecentInput) {
            clsValue += layoutShift.value
          }
        }
        metricsRef.current.cls = clsValue
        
        // Report poor CLS to Sentry
        if (clsValue > 0.25) {
          Sentry.captureMessage('Poor Cumulative Layout Shift', {
            level: 'warning',
            extra: { cls: clsValue },
          })
        }
      })
      observer.observe({ entryTypes: ['layout-shift'] })
      return observer
    }

    // Time to First Byte
    const measureTTFB = () => {
      const navigation = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming
      if (navigation) {
        metricsRef.current.ttfb = navigation.responseStart - navigation.startTime
        
        // Report slow TTFB to Sentry
        if (metricsRef.current.ttfb > 600) {
          Sentry.captureMessage('Slow Time to First Byte', {
            level: 'warning',
            extra: { ttfb: metricsRef.current.ttfb },
          })
        }
      }
    }

    // Initialize observers
    const observers: PerformanceObserver[] = []
    
    try {
      observers.push(observeFCP())
    } catch (e) {
      // FCP not supported
    }
    
    try {
      observers.push(observeLCP())
    } catch (e) {
      // LCP not supported
    }
    
    try {
      observers.push(observeFID())
    } catch (e) {
      // FID not supported
    }
    
    try {
      observers.push(observeCLS())
    } catch (e) {
      // CLS not supported
    }

    // Measure TTFB after page load
    if (document.readyState === 'complete') {
      measureTTFB()
    } else {
      window.addEventListener('load', measureTTFB)
    }

    // Cleanup
    return () => {
      observers.forEach(observer => observer.disconnect())
      window.removeEventListener('load', measureTTFB)
    }
  }, [])

  return metricsRef
}

export function PerformanceMonitor() {
  usePerformanceMonitor()
  return null
}
