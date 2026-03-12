import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './index.css'
import { initSentry } from './utils/sentry'
import { addNetworkStatusListener, registerServiceWorker } from './utils/serviceWorker'

initSentry()

registerServiceWorker().then((registration) => {
  if (registration) {
    console.log('[SW] App is ready for offline use:', registration)
  }
})

addNetworkStatusListener((online) => {
  console.log(online ? '[SW] App is back online' : '[SW] App is now offline')
})

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
)
