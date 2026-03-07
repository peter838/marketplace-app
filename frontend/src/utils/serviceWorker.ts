/**
 * Service Worker Registration Utility
 * Handles PWA registration, updates, and offline capabilities
 */

interface SWConfig {
  onUpdate?: (registration: ServiceWorkerRegistration) => void
  onSuccess?: (registration: ServiceWorkerRegistration) => void
  onOffline?: () => void
  onOnline?: () => void
}

// Extend ServiceWorkerRegistration for background sync
declare global {
  interface ServiceWorkerRegistration {
    sync?: {
      register(tag: string): Promise<void>
    }
  }
  
  interface Window {
    SyncManager?: unknown
  }
}

/**
 * Register the service worker
 */
export function register(config?: SWConfig): void {
  if ('serviceWorker' in navigator) {
    const swUrl = `${import.meta.env.BASE_URL}sw.js`

    window.addEventListener('load', () => {
      navigator.serviceWorker
        .register(swUrl)
        .then((registration) => {
          console.log('[SW] Registered:', registration)

          registration.onupdatefound = () => {
            const installingWorker = registration.installing
            if (installingWorker == null) {
              return
            }

            installingWorker.onstatechange = () => {
              if (installingWorker.state === 'installed') {
                if (navigator.serviceWorker.controller) {
                  // New content is available
                  console.log('[SW] New content is available')
                  config?.onUpdate?.(registration)
                } else {
                  // Content is cached for offline use
                  console.log('[SW] Content is cached for offline use')
                  config?.onSuccess?.(registration)
                }
              }
            }
          }
        })
        .catch((error) => {
          console.error('[SW] Registration failed:', error)
        })
    })

    // Handle online/offline events
    window.addEventListener('online', () => {
      console.log('[SW] App is online')
      config?.onOnline?.()
    })

    window.addEventListener('offline', () => {
      console.log('[SW] App is offline')
      config?.onOffline?.()
    })
  }
}

/**
 * Unregister the service worker
 */
export function unregister(): void {
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.ready
      .then((registration) => {
        registration.unregister()
      })
      .catch((error) => {
        console.error('[SW] Unregistration failed:', error)
      })
  }
}

/**
 * Check if the app is running in standalone mode (installed PWA)
 */
export function isStandalone(): boolean {
  return (
    window.matchMedia('(display-mode: standalone)').matches ||
    // iOS Safari
    (window.navigator as unknown as { standalone?: boolean }).standalone === true
  )
}

/**
 * Check if the app is currently offline
 */
export function isOffline(): boolean {
  return !navigator.onLine
}

/**
 * Prompt user to install the PWA
 */
interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

let deferredPrompt: BeforeInstallPromptEvent | null = null

export function initInstallPrompt(): {
  canInstall: boolean
  promptInstall: () => Promise<boolean>
} {
  window.addEventListener('beforeinstallprompt', (e) => {
    // Prevent the mini-infobar from appearing on mobile
    e.preventDefault()
    // Store the event for later use
    deferredPrompt = e as BeforeInstallPromptEvent
  })

  return {
    canInstall: deferredPrompt !== null,
    promptInstall: async () => {
      if (!deferredPrompt) {
        return false
      }

      deferredPrompt.prompt()
      const { outcome } = await deferredPrompt.userChoice
      deferredPrompt = null
      return outcome === 'accepted'
    },
  }
}

/**
 * Request background sync permission
 */
export async function requestBackgroundSync(): Promise<boolean> {
  if (!('serviceWorker' in navigator) || !('SyncManager' in window)) {
    return false
  }

  try {
    const registration = await navigator.serviceWorker.ready
    if (registration.sync) {
      await registration.sync.register('sync-forms')
      return true
    }
    return false
  } catch (error) {
    console.error('[SW] Background sync registration failed:', error)
    return false
  }
}

/**
 * Send a message to the service worker
 */
export async function sendMessageToSW(message: unknown): Promise<unknown> {
  if (!('serviceWorker' in navigator)) {
    return Promise.reject(new Error('Service Worker not supported'))
  }

  const registration = await navigator.serviceWorker.ready
  return new Promise((resolve, reject) => {
    const channel = new MessageChannel()
    channel.port1.onmessage = (event) => {
      if (event.data.error) {
        reject(event.data.error)
      } else {
        resolve(event.data)
      }
    }
    
    if (registration.active) {
      registration.active.postMessage(message, [channel.port2])
    } else {
      reject(new Error('Service worker not active'))
    }
  })
}

/**
 * Skip waiting and activate the new service worker immediately
 */
export async function skipWaiting(): Promise<void> {
  if ('serviceWorker' in navigator) {
    const registration = await navigator.serviceWorker.ready
    if (registration.waiting) {
      registration.waiting.postMessage({ type: 'SKIP_WAITING' })
    }
  }
}

/**
 * Check for service worker updates
 */
export async function checkForUpdates(): Promise<boolean> {
  if ('serviceWorker' in navigator) {
    const registration = await navigator.serviceWorker.ready
    await registration.update()
    return registration.installing !== null || registration.waiting !== null
  }
  return false
}
