/**
 * Web Vitals Monitoring
 * 
 * Tracks Core Web Vitals and sends to analytics endpoint:
 * - CLS (Cumulative Layout Shift)
 * - FID (First Input Delay)
 * - FCP (First Contentful Paint)
 * - LCP (Largest Contentful Paint)
 * - TTFB (Time to First Byte)
 * - INP (Interaction to Next Paint) - modern replacement for FID
 */

import { getCLS, getFID, getFCP, getLCP, getTTFB, getINP, Metric } from 'web-vitals';

// Analytics endpoint
const ANALYTICS_ENDPOINT = '/api/analytics/web-vitals';

// Queue for offline support
let vitalsQueue: WebVitalsMetric[] = [];

interface WebVitalsMetric {
  name: string;
  value: number;
  rating: 'good' | 'needs-improvement' | 'poor';
  delta?: number;
  id: string;
  navigationType?: string;
  timestamp: number;
  url: string;
  userAgent: string;
}

/**
 * Send metrics to analytics endpoint
 */
async function sendToAnalytics(metric: WebVitalsMetric): Promise<void> {
  // Add to queue
  vitalsQueue.push(metric);
  
  // Try to send immediately if online
  if (navigator.onLine) {
    await flushQueue();
  }
}

/**
 * Flush queued metrics
 */
async function flushQueue(): Promise<void> {
  if (vitalsQueue.length === 0) return;
  
  const batch = [...vitalsQueue];
  vitalsQueue = [];
  
  try {
    const response = await fetch(ANALYTICS_ENDPOINT, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ metrics: batch }),
      keepalive: true, // Allow sending even when page is unloading
    });
    
    if (!response.ok) {
      // Re-queue on failure
      vitalsQueue = [...batch, ...vitalsQueue];
    }
  } catch (error) {
    // Re-queue on network error
    vitalsQueue = [...batch, ...vitalsQueue];
  }
}

/**
 * Transform web-vitals metric to our format
 */
function transformMetric(metric: Metric): WebVitalsMetric {
  // Determine rating based on thresholds
  let rating: 'good' | 'needs-improvement' | 'poor' = 'good';
  
  switch (metric.name) {
    case 'CLS':
      rating = metric.value <= 0.1 ? 'good' : metric.value <= 0.25 ? 'needs-improvement' : 'poor';
      break;
    case 'FID':
    case 'INP':
      rating = metric.value <= 100 ? 'good' : metric.value <= 300 ? 'needs-improvement' : 'poor';
      break;
    case 'FCP':
      rating = metric.value <= 1800 ? 'good' : metric.value <= 3000 ? 'needs-improvement' : 'poor';
      break;
    case 'LCP':
      rating = metric.value <= 2500 ? 'good' : metric.value <= 4000 ? 'needs-improvement' : 'poor';
      break;
    case 'TTFB':
      rating = metric.value <= 800 ? 'good' : metric.value <= 1800 ? 'needs-improvement' : 'poor';
      break;
  }
  
  return {
    name: metric.name,
    value: Math.round(metric.value * 1000) / 1000, // Round to 3 decimal places
    rating,
    delta: metric.delta,
    id: metric.id,
    navigationType: metric.navigationType,
    timestamp: Date.now(),
    url: window.location.href,
    userAgent: navigator.userAgent,
  };
}

/**
 * Report metric to console in development
 */
function logMetric(metric: WebVitalsMetric): void {
  if (process.env.NODE_ENV === 'development') {
    const styles: Record<string, string> = {
      good: 'color: green; font-weight: bold',
      'needs-improvement': 'color: orange; font-weight: bold',
      poor: 'color: red; font-weight: bold',
    };
    
    console.log(
      `%c[Web Vitals] ${metric.name}: ${metric.value} (${metric.rating})`,
      styles[metric.rating]
    );
  }
}

/**
 * Initialize web vitals tracking
 */
export function initWebVitals(): void {
  // Core Web Vitals
  getCLS((metric) => {
    const transformed = transformMetric(metric);
    logMetric(transformed);
    sendToAnalytics(transformed);
  });
  
  getFID((metric) => {
    const transformed = transformMetric(metric);
    logMetric(transformed);
    sendToAnalytics(transformed);
  });
  
  getFCP((metric) => {
    const transformed = transformMetric(metric);
    logMetric(transformed);
    sendToAnalytics(transformed);
  });
  
  getLCP((metric) => {
    const transformed = transformMetric(metric);
    logMetric(transformed);
    sendToAnalytics(transformed);
  });
  
  getTTFB((metric) => {
    const transformed = transformMetric(metric);
    logMetric(transformed);
    sendToAnalytics(transformed);
  });
  
  // Modern Interaction to Next Paint (replaces FID)
  getINP((metric) => {
    const transformed = transformMetric(metric);
    logMetric(transformed);
    sendToAnalytics(transformed);
  });
  
  // Flush queue when going online
  window.addEventListener('online', flushQueue);
  
  // Flush on page hide (user leaving)
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') {
      flushQueue();
    }
  });
  
  // Flush before unload
  window.addEventListener('beforeunload', () => {
    flushQueue();
  });
}

/**
 * Get current web vitals summary
 */
export function getWebVitalsSummary(): Record<string, { value: number; rating: string }> {
  // This would be populated if we stored metrics locally
  // For now, returns empty object
  return {};
}

/**
 * Manually report a custom metric
 */
export function reportCustomMetric(
  name: string,
  value: number,
  rating: 'good' | 'needs-improvement' | 'poor' = 'good'
): void {
  const metric: WebVitalsMetric = {
    name,
    value,
    rating,
    id: `${name}-${Date.now()}`,
    timestamp: Date.now(),
    url: window.location.href,
    userAgent: navigator.userAgent,
  };
  
  logMetric(metric);
  sendToAnalytics(metric);
}

export default initWebVitals;
