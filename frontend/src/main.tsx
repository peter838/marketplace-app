import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './index.css'
import { initSentry } from './utils/sentry'
import { register } from './utils/serviceWorker'

// Initialize Sentry for error tracking
initSentry()

// Register service worker for PWA support
register({
  onSuccess: (registration) => {
    console.log('[SW] App is ready for offline use:', registration)
  },
  onUpdate: (registration) => {
    console.log('[SW] New version available:', registration)
    // Optionally show update notification to user
    if (confirm('A new version is available. Reload to update?')) {
      window.location.reload()
    }
  },
  onOffline: () => {
    console.log('[SW] App is now offline')
  },
  onOnline: () => {
    console.log('[SW] App is back online')
  },
})

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
)
