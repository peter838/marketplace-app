import { Routes, Route } from 'react-router-dom'
import { MarketplaceProvider } from './contexts/MarketplaceContext'
import Layout from './components/Layout'
import MarketplacePage from './pages/MarketplacePage'
import AppDetailPage from './pages/AppDetailPage'

function App() {
  return (
    <MarketplaceProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<MarketplacePage />} />
          <Route path="/apps/:slug" element={<AppDetailPage />} />
        </Routes>
      </Layout>
    </MarketplaceProvider>
  )
}

export default App
