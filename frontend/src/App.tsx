import { Suspense, lazy } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { MarketplaceProvider } from './contexts/MarketplaceContext'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import Layout from './components/Layout'
import { ErrorBoundary } from './components/ErrorBoundary'
import { PerformanceMonitor } from './components/PerformanceMonitor'

// Lazy load pages for code splitting
const MarketplacePage = lazy(() => import('./pages/MarketplacePage'))
const AppDetailPage = lazy(() => import('./pages/AppDetailPage'))
const LoginPage = lazy(() => import('./pages/admin/LoginPage'))
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'))
const AppForm = lazy(() => import('./pages/admin/AppForm'))

// Loading fallback
function PageLoader() {
  return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="animate-pulse flex flex-col items-center">
        <div className="w-12 h-12 bg-primary-200 rounded-full mb-4" />
        <div className="w-32 h-4 bg-gray-200 rounded" />
      </div>
    </div>
  )
}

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
              <Suspense fallback={<PageLoader />}>
                <MarketplacePage />
              </Suspense>
            </Layout>
          </MarketplaceProvider>
        }
      />
      <Route
        path="/apps/:slug"
        element={
          <MarketplaceProvider>
            <Layout>
              <Suspense fallback={<PageLoader />}>
                <AppDetailPage />
              </Suspense>
            </Layout>
          </MarketplaceProvider>
        }
      />
      <Route 
        path="/admin/login" 
        element={
          <Suspense fallback={<PageLoader />}>
            <LoginPage />
          </Suspense>
        } 
      />
      <Route
        path="/admin"
        element={
          <PrivateAdminRoute>
            <Suspense fallback={<PageLoader />}>
              <AdminDashboard />
            </Suspense>
          </PrivateAdminRoute>
        }
      />
      <Route
        path="/admin/apps/new"
        element={
          <PrivateAdminRoute>
            <Suspense fallback={<PageLoader />}>
              <AppForm />
            </Suspense>
          </PrivateAdminRoute>
        }
      />
      <Route
        path="/admin/apps/:slug/edit"
        element={
          <PrivateAdminRoute>
            <Suspense fallback={<PageLoader />}>
              <AppForm />
            </Suspense>
          </PrivateAdminRoute>
        }
      />
      {/* 404 fallback */}
      <Route
        path="*"
        element={
          <div className="min-h-screen flex items-center justify-center">
            <div className="text-center">
              <h1 className="text-4xl font-bold text-gray-900 mb-4">404</h1>
              <p className="text-gray-600 mb-6">Page not found</p>
              <a href="/" className="text-primary-600 hover:underline">
                Go back home
              </a>
            </div>
          </div>
        }
      />
    </Routes>
  )
}

function App() {
  return (
    <ErrorBoundary>
      <PerformanceMonitor />
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </ErrorBoundary>
  )
}

export default App
