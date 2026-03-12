/**
 * Performance Monitoring Utilities
 * 
 * Tracks Core Web Vitals, API response times, and user experience metrics.
 * Reports to analytics endpoint for monitoring.
 */

import { api } from './api'

// Types
export interface WebVitalsMetric {
  name: 'CLS' | 'FCP' | 'FID' | 'INP' | 'LCP' | 'TTFB'
  value: number
  rating: 'good' | 'needs-improvement' | 'poor'
  delta?: number
  id: string
}

export interface PerformanceEntry {
  name: string
  startTime: number
  duration: number
  entryType: string
}

// Thresholds for Core Web Vitals
const WEB_VITALS_THRESHOLDS: Record<string, { good: number; poor: number }> = {
  LCP: { good: 2500, poor: 4000 },
  FID: { good: 100, poor: 300 },
  CLS: { good: 0.1, poor: 0.25 },
  INP: { good: 200, poor: 500 },
  FCP: { good: 1800, poor: 3000 },
  TTFB: { good: 800, poor: 1800 },
}

/**
 * Get rating based on metric value and thresholds
 */
function getRating(name: string, value: number): 'good' | 'needs-improvement' | 'poor' {
  const thresholds = WEB_VITALS_THRESHOLDS[name]
  if (!thresholds) return 'good'
  
  if (value <= thresholds.good) return 'good'
  if (value <= thresholds.poor) return 'needs-improvement'
  return 'poor'
}

/**
 * Report Web Vital metric to analytics
 */
async function reportWebVital(metric: WebVitalsMetric): Promise<void> {
  try {
    // Send to analytics endpoint
    await api.post('/analytics/web-vitals', {
      name: metric.name,
      value: metric.value,
      rating: metric.rating,
      id: metric.id,
      timestamp: Date.now(),
    })
  } catch (error) {
    // Silently fail - don't break UX for analytics
    if (process.env.NODE_ENV === 'development') {
      console.warn('Failed to report web vital:', error)
    }
  }
}

/**
 * Initialize Core Web Vitals tracking
 */
export function initWebVitalsTracking(): void {
  if (typeof window === 'undefined') return
  
  // Check if PerformanceObserver is supported
  if (!('PerformanceObserver' in window)) {
    console.warn('PerformanceObserver not supported')
    return
  }
  
  // Largest Contentful Paint
  try {
    const lcpObserver = new PerformanceObserver((list) => {
      const entries = list.getEntries()
      const lastEntry = entries[entries.length - 1] as PerformanceEntry
      
      const metric: WebVitalsMetric = {
        name: 'LCP',
        value: lastEntry.startTime,
        rating: getRating('LCP', lastEntry.startTime),
        id: `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
      }
      
      reportWebVital(metric)
    })
    
    lcpObserver.observe({ entryTypes: ['largest-contentful-paint'] })
  } catch (e) {
    console.warn('LCP tracking not supported')
  }
  
  // First Input Delay
  try {
    const fidObserver = new PerformanceObserver((list) => {
      const entries = list.getEntries()
      
      entries.forEach((entry) => {
        const fidEntry = entry as unknown as PerformanceEntry & { processingStart: number }
        const value = fidEntry.processingStart - fidEntry.startTime
        
        const metric: WebVitalsMetric = {
          name: 'FID',
          value,
          rating: getRating('FID', value),
          id: `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
        }
        
        reportWebVital(metric)
      })
    })
    
    fidObserver.observe({ entryTypes: ['first-input'] })
  } catch (e) {
    console.warn('FID tracking not supported')
  }
  
  // Cumulative Layout Shift
  try {
    let clsValue = 0
    const clsEntries: PerformanceEntry[] = []
    
    const clsObserver = new PerformanceObserver((list) => {
      const entries = list.getEntries() as PerformanceEntry[]
      
      entries.forEach((entry) => {
        // Only count if not recently input
        const layoutShift = entry as PerformanceEntry & { hadRecentInput: boolean; value: number }
        if (!layoutShift.hadRecentInput) {
          clsValue += layoutShift.value
          clsEntries.push(entry)
        }
      })
      
      const metric: WebVitalsMetric = {
        name: 'CLS',
        value: clsValue,
        rating: getRating('CLS', clsValue),
        id: `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
      }
      
      reportWebVital(metric)
    })
    
    clsObserver.observe({ entryTypes: ['layout-shift'] })
  } catch (e) {
    console.warn('CLS tracking not supported')
  }
  
  // First Contentful Paint
  try {
    const fcpObserver = new PerformanceObserver((list) => {
      const entries = list.getEntries() as PerformanceEntry[]
      const fcpEntry = entries[entries.length - 1]
      
      if (fcpEntry) {
        const metric: WebVitalsMetric = {
          name: 'FCP',
          value: fcpEntry.startTime,
          rating: getRating('FCP', fcpEntry.startTime),
          id: `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
        }
        
        reportWebVital(metric)
      }
    })
    
    fcpObserver.observe({ entryTypes: ['paint'] })
  } catch (e) {
    console.warn('FCP tracking not supported')
  }
}

/**
 * Track API call performance
 */
export async function trackApiCall<T>(
  endpoint: string,
  fn: () => Promise<T>
): Promise<T> {
  const start = performance.now()
  
  try {
    const result = await fn()
    const duration = performance.now() - start
    
    // Report to analytics
    try {
      await api.post('/analytics/api-performance', {
        endpoint,
        duration_ms: Math.round(duration),
        success: true,
        timestamp: Date.now(),
      })
    } catch {
      // Silently fail
    }
    
    return result
  } catch (error) {
    const duration = performance.now() - start
    
    try {
      await api.post('/analytics/api-performance', {
        endpoint,
        duration_ms: Math.round(duration),
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
        timestamp: Date.now(),
      })
    } catch {
      // Silently fail
    }
    
    throw error
  }
}

/**
 * Measure and report component render time
 */
export function measureRenderTime(componentName: string): () => void {
  const start = performance.now()
  
  return () => {
    const duration = performance.now() - start
    
    // Report in development
    if (process.env.NODE_ENV === 'development') {
      console.log(`[Render] ${componentName}: ${duration.toFixed(2)}ms`)
    }
    
    // Report to analytics if slow
    if (duration > 100) {
      api.post('/analytics/render-time', {
        component: componentName,
        duration_ms: Math.round(duration),
        timestamp: Date.now(),
      }).catch(() => {
        // Silently fail
      })
    }
  }
}

/**
 * Get navigation timing metrics
 */
export function getNavigationTiming(): Record<string, number> | null {
  if (typeof window === 'undefined') return null
  
  const navEntry = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming
  
  if (!navEntry) return null
  
  return {
    dnsLookup: navEntry.domainLookupEnd - navEntry.domainLookupStart,
    tcpConnection: navEntry.connectEnd - navEntry.connectStart,
    serverResponse: navEntry.responseEnd - navEntry.requestStart,
    domProcessing: navEntry.domComplete - navEntry.responseEnd,
    loadComplete: navEntry.loadEventEnd - navEntry.startTime,
  }
}

/**
 * Initialize all performance tracking
 */
export function initPerformanceTracking(): void {
  if (typeof window === 'undefined') return
  
  // Initialize Web Vitals
  initWebVitalsTracking()
  
  // Report navigation timing on load
  window.addEventListener('load', () => {
    setTimeout(() => {
      const timing = getNavigationTiming()
      if (timing) {
        api.post('/analytics/navigation-timing', timing).catch(() => {
          // Silently fail
        })
      }
    }, 0)
  })
}

export default {
  initWebVitalsTracking,
  initPerformanceTracking,
  trackApiCall,
  measureRenderTime,
  getNavigationTiming,
}
