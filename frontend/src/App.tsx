import { Routes, Route, Navigate } from 'react-router-dom'
import { MarketplaceProvider } from './contexts/MarketplaceContext'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import Layout from './components/Layout'
import MarketplacePage from './pages/MarketplacePage'
import AppDetailPage from './pages/AppDetailPage'
import LoginPage from './pages/admin/LoginPage'
import AdminDashboard from './pages/admin/AdminDashboard'

function PrivateAdminRoute({ children }: { children: React.ReactNode }) {
  const { isAdmin } = useAuth()
  return isAdmin ? <>{children}</> : <Navigate to="/admin/login" replace />
}

function AppRoutes() {
  return (
    <Routes>
      <Route
        path="/"
        element={
          <MarketplaceProvider>
            <Layout>
              <MarketplacePage />
            </Layout>
          </MarketplaceProvider>
        }
      />
      <Route
        path="/apps/:slug"
        element={
          <MarketplaceProvider>
            <Layout>
              <AppDetailPage />
            </Layout>
          </MarketplaceProvider>
        }
      />
      <Route path="/admin/login" element={<LoginPage />} />
      <Route
        path="/admin"
        element={
          <PrivateAdminRoute>
            <AdminDashboard />
          </PrivateAdminRoute>
        }
      />
      <Route
        path="/admin/*"
        element={
          <PrivateAdminRoute>
            <AdminDashboard />
          </PrivateAdminRoute>
        }
      />
    </Routes>
  )
}

function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}

export default App
