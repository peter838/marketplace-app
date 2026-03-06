/**
 * Service Worker for App Marketplace
 * 
 * Features:
 * - Cache strategies for static assets
 * - Offline support
 * - Background sync for form submissions
 * - Push notification support (future)
 */

const CACHE_NAME = 'app-marketplace-v1';
const STATIC_CACHE = 'static-v1';
const IMAGE_CACHE = 'images-v1';
const API_CACHE = 'api-v1';

// Static assets to cache on install
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/offline.html',
  '/assets/index.css',
  '/assets/index.js',
  '/manifest.json',
  '/favicon.ico',
  '/icon-192x192.png',
  '/icon-512x512.png'
];

// Install event - cache static assets
self.addEventListener('install', (event) => {
  console.log('[SW] Installing...');
  
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then((cache) => {
        console.log('[SW] Caching static assets');
        return cache.addAll(STATIC_ASSETS);
      })
      .catch((err) => {
        console.error('[SW] Failed to cache static assets:', err);
      })
  );
  
  // Skip waiting to activate immediately
  self.skipWaiting();
});

// Activate event - clean up old caches
self.addEventListener('activate', (event) => {
  console.log('[SW] Activating...');
  
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          if (![STATIC_CACHE, IMAGE_CACHE, API_CACHE].includes(cacheName)) {
            console.log('[SW] Deleting old cache:', cacheName);
            return caches.delete(cacheName);
          }
        })
      );
    })
  );
  
  // Claim clients immediately
  self.clients.claim();
});

// Fetch event - implement cache strategies
self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  
  // Skip non-GET requests for caching (except for background sync)
  if (request.method !== 'GET') {
    // Handle background sync for POST/PUT/DELETE
    if (request.method === 'POST' || request.method === 'PUT' || request.method === 'DELETE') {
      event.respondWith(handleBackgroundSync(request));
    }
    return;
  }
  
  // Strategy for API calls
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(apiCacheStrategy(request));
    return;
  }
  
  // Strategy for images
  if (request.destination === 'image') {
    event.respondWith(imageCacheStrategy(request));
    return;
  }
  
  // Strategy for static assets
  event.respondWith(staticCacheStrategy(request));
});

// Cache strategies
async function staticCacheStrategy(request) {
  const cache = await caches.open(STATIC_CACHE);
  
  // Try cache first
  const cached = await cache.match(request);
  if (cached) {
    return cached;
  }
  
  // Fetch from network
  try {
    const response = await fetch(request);
    
    // Cache successful responses
    if (response.status === 200) {
      cache.put(request, response.clone());
    }
    
    return response;
  } catch (error) {
    // Return offline page for navigation requests
    if (request.mode === 'navigate') {
      return cache.match('/offline.html');
    }
    
    throw error;
  }
}

async function imageCacheStrategy(request) {
  const cache = await caches.open(IMAGE_CACHE);
  
  // Try cache first
  const cached = await cache.match(request);
  if (cached) {
    return cached;
  }
  
  // Fetch from network
  try {
    const response = await fetch(request);
    
    // Cache successful image responses
    if (response.status === 200) {
      cache.put(request, response.clone());
    }
    
    return response;
  } catch (error) {
    // Return placeholder for images
    return new Response(
      '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300"><rect fill="#f0f0f0" width="400" height="300"/><text fill="#999" x="50%" y="50%" text-anchor="middle">Image unavailable</text></svg>',
      {
        headers: { 'Content-Type': 'image/svg+xml' }
      }
    );
  }
}

async function apiCacheStrategy(request) {
  // Try network first for API calls
  try {
    const networkResponse = await fetch(request);
    
    // Cache successful GET responses
    if (networkResponse.status === 200) {
      const cache = await caches.open(API_CACHE);
      cache.put(request, networkResponse.clone());
    }
    
    return networkResponse;
  } catch (error) {
    // Fallback to cache
    const cache = await caches.open(API_CACHE);
    const cached = await cache.match(request);
    
    if (cached) {
      return cached;
    }
    
    // Return offline error for API
    return new Response(
      JSON.stringify({ error: 'You are offline. Please check your connection.' }),
      {
        status: 503,
        headers: { 'Content-Type': 'application/json' }
      }
    );
  }
}

// Background sync for form submissions
async function handleBackgroundSync(request) {
  try {
    // Try to send immediately
    const response = await fetch(request);
    return response;
  } catch (error) {
    // Queue for background sync
    const queue = await getSyncQueue();
    queue.push({
      url: request.url,
      method: request.method,
      headers: Array.from(request.headers.entries()),
      body: await request.clone().text(),
      timestamp: Date.now()
    });
    await saveSyncQueue(queue);
    
    // Register for background sync
    if ('sync' in self.registration) {
      await self.registration.sync.register('form-submission');
    }
    
    return new Response(
      JSON.stringify({ message: 'Request queued for sync' }),
      {
        status: 202,
        headers: { 'Content-Type': 'application/json' }
      }
    );
  }
}

// Sync event handler
self.addEventListener('sync', (event) => {
  if (event.tag === 'form-submission') {
    event.waitUntil(processSyncQueue());
  }
});

// Process queued requests
async function processSyncQueue() {
  const queue = await getSyncQueue();
  
  for (const item of queue) {
    try {
      await fetch(item.url, {
        method: item.method,
        headers: new Headers(item.headers),
        body: item.body
      });
      
      // Remove from queue on success
      const index = queue.indexOf(item);
      queue.splice(index, 1);
    } catch (error) {
      console.error('[SW] Failed to sync request:', error);
    }
  }
  
  await saveSyncQueue(queue);
}

// Queue management (using IndexedDB)
const DB_NAME = 'sw-sync-queue';
const STORE_NAME = 'requests';

async function getSyncQueue() {
  return new Promise((resolve) => {
    const request = indexedDB.open(DB_NAME, 1);
    
    request.onupgradeneeded = (event) => {
      const db = event.target.result;
      db.createObjectStore(STORE_NAME, { keyPath: 'id', autoIncrement: true });
    };
    
    request.onsuccess = (event) => {
      const db = event.target.result;
      const transaction = db.transaction(STORE_NAME, 'readonly');
      const store = transaction.objectStore(STORE_NAME);
      const getAll = store.getAll();
      
      getAll.onsuccess = () => {
        resolve(getAll.result);
      };
    };
    
    request.onerror = () => {
      resolve([]);
    };
  });
}

async function saveSyncQueue(queue) {
  return new Promise((resolve) => {
    const request = indexedDB.open(DB_NAME, 1);
    
    request.onsuccess = (event) => {
      const db = event.target.result;
      const transaction = db.transaction(STORE_NAME, 'readwrite');
      const store = transaction.objectStore(STORE_NAME);
      
      // Clear and repopulate
      store.clear();
      queue.forEach((item) => store.add(item));
      
      transaction.oncomplete = () => {
        resolve();
      };
    };
    
    request.onerror = () => {
      resolve();
    };
  });
}

// Message handling from main thread
self.addEventListener('message', (event) => {
  if (event.data === 'skipWaiting') {
    self.skipWaiting();
  }
});
