/**
 * Service Worker Registration and Utilities
 * Provides offline support, background sync, and push notifications
 */

export async function registerServiceWorker(): Promise<ServiceWorkerRegistration | null> {
  if (!('serviceWorker' in navigator)) {
    console.log('Service Worker not supported')
    return null
  }

  try {
    const registration = await navigator.serviceWorker.register('/service-worker.js', {
      scope: '/',
    })

    console.log('Service Worker registered:', registration.scope)

    registration.addEventListener('updatefound', () => {
      const newWorker = registration.installing
      if (!newWorker) return

      newWorker.addEventListener('statechange', () => {
        if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
          console.log('New version available')
          showUpdateNotification(newWorker)
        }
      })
    })

    return registration
  } catch (error) {
    console.error('Service Worker registration failed:', error)
    return null
  }
}

export async function unregisterServiceWorker(): Promise<boolean> {
  if (!('serviceWorker' in navigator)) return false

  try {
    const registration = await navigator.serviceWorker.ready
    const result = await registration.unregister()
    console.log('Service Worker unregistered:', result)
    return result
  } catch (error) {
    console.error('Service Worker unregistration failed:', error)
    return false
  }
}

export async function checkForUpdates(): Promise<boolean> {
  if (!('serviceWorker' in navigator)) return false

  try {
    const registration = await navigator.serviceWorker.ready
    await registration.update()
    return true
  } catch (error) {
    console.error('Update check failed:', error)
    return false
  }
}

export function skipWaitingAndReload(): void {
  if (!('serviceWorker' in navigator)) return

  navigator.serviceWorker.ready.then((registration) => {
    registration.waiting?.postMessage({ type: 'SKIP_WAITING' })
  })

  setTimeout(() => {
    window.location.reload()
  }, 1000)
}

export async function clearAllCaches(): Promise<boolean> {
  if (!('caches' in window)) return false

  try {
    const cacheNames = await caches.keys()
    await Promise.all(cacheNames.map((name) => caches.delete(name)))
    console.log('All caches cleared')
    return true
  } catch (error) {
    console.error('Cache clearing failed:', error)
    return false
  }
}

function showUpdateNotification(worker: ServiceWorker): void {
  if (window.confirm('A new version is available. Reload to update?')) {
    worker.postMessage({ type: 'SKIP_WAITING' })
    window.location.reload()
  }
}

type SyncServiceWorkerRegistration = ServiceWorkerRegistration & {
  sync?: { register: (tag: string) => Promise<void> }
}

export async function sync(tag: string): Promise<boolean> {
  if (!('serviceWorker' in navigator)) {
    return false
  }

  try {
    const registration = (await navigator.serviceWorker.ready) as SyncServiceWorkerRegistration
    if (!registration.sync) return false
    await registration.sync.register(tag)
    return true
  } catch (error) {
    console.error('Background sync registration failed:', error)
    return false
  }
}

export function isOnline(): boolean {
  return navigator.onLine
}

export function addNetworkStatusListener(
  callback: (online: boolean) => void
): () => void {
  const handleOnline = () => callback(true)
  const handleOffline = () => callback(false)

  window.addEventListener('online', handleOnline)
  window.addEventListener('offline', handleOffline)

  return () => {
    window.removeEventListener('online', handleOnline)
    window.removeEventListener('offline', handleOffline)
  }
}

export async function getCacheSize(): Promise<number> {
  if (!('caches' in window)) return 0

  let totalSize = 0
  try {
    const cacheNames = await caches.keys()
    for (const name of cacheNames) {
      const cache = await caches.open(name)
      const requests = await cache.keys()
      for (const request of requests) {
        const response = await cache.match(request)
        if (response) {
          const blob = await response.blob()
          totalSize += blob.size
        }
      }
    }
  } catch (error) {
    console.error('Cache size calculation failed:', error)
  }
  return totalSize
}

export function formatCacheSize(bytes: number): string {
  const units = ['B', 'KB', 'MB', 'GB']
  let size = bytes
  let unitIndex = 0

  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024
    unitIndex++
  }

  return `${size.toFixed(2)} ${units[unitIndex]}`
}

export async function requestPersistentStorage(): Promise<boolean> {
  if (!navigator.storage || !navigator.storage.persist) return false

  try {
    const isPersistent = await navigator.storage.persist()
    console.log('Persistent storage:', isPersistent ? 'granted' : 'denied')
    return isPersistent
  } catch (error) {
    console.error('Persistent storage request failed:', error)
    return false
  }
}

export async function getStorageUsage(): Promise<{
  usage: number
  quota: number
  percentage: number
} | null> {
  if (!navigator.storage || !navigator.storage.estimate) return null

  try {
    const estimate = await navigator.storage.estimate()
    const usage = estimate.usage || 0
    const quota = estimate.quota || 0
    const percentage = quota > 0 ? (usage / quota) * 100 : 0

    return { usage, quota, percentage }
  } catch (error) {
    console.error('Storage estimate failed:', error)
    return null
  }
}

export async function preloadAssets(urls: string[]): Promise<void> {
  if (!('serviceWorker' in navigator)) return

  try {
    const cache = await caches.open('preload-cache')
    await cache.addAll(urls)
  } catch (error) {
    console.error('Asset preload failed:', error)
  }
}
