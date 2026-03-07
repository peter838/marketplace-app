/**
 * App Marketplace - Main Application Component
 * 
 * Features:
 * - Code splitting with React.lazy for optimal loading
 * - Error boundaries for graceful error handling
 * - Route-based code splitting
 */
import { Suspense, lazy } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import * as Sentry from '@sentry/react';

// Eagerly load critical components
import Layout from './components/Layout';
import { LoadingSpinner } from './components/LoadingSpinner';
import { ErrorBoundary } from './components/ErrorBoundary';

// Lazy load page components for code splitting
const HomePage = lazy(() => import('./pages/MarketplacePage'));
const AppDetailPage = lazy(() => import('./pages/AppDetailPage'));
const AdminLoginPage = lazy(() => import('./pages/admin/LoginPage'));
const AdminDashboardPage = lazy(() => import('./pages/admin/AdminDashboard'));

// Simple 404 page
const NotFoundPage = () => (
  <div className="flex flex-col items-center justify-center py-20">
    <h1 className="text-4xl font-bold text-gray-900 mb-4">404</h1>
    <p className="text-gray-600 mb-6">Page not found</p>
    <a href="/" className="text-primary-600 hover:text-primary-700 font-medium">
      Go back home
    </a>
  </div>
);

/**
 * Page loading fallback component
 */
function PageLoader() {
  return (
    <div className="flex items-center justify-center py-20">
      <LoadingSpinner size="lg" />
    </div>
  );
}

/**
 * Main application component with routing
 */
function App() {
  return (
    <Sentry.ErrorBoundary
      fallback={({ error, resetError }) => (
        <div className="flex flex-col items-center justify-center min-h-screen p-4">
          <h1 className="text-2xl font-bold text-red-600 mb-4">Something went wrong</h1>
          <p className="text-gray-600 mb-6">{(error as Error)?.message || 'An unexpected error occurred'}</p>
          <button
            onClick={resetError}
            className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            Try again
          </button>
        </div>
      )}
    >
      <ErrorBoundary>
        <Router>
          <Layout>
            <Suspense fallback={<PageLoader />}>
              <Routes>
                <Route path="/" element={<HomePage />} />
                <Route path="/app/:slug" element={<AppDetailPage />} />
                <Route path="/admin/login" element={<AdminLoginPage />} />
                <Route path="/admin/*" element={<AdminDashboardPage />} />
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </Suspense>
          </Layout>
        </Router>
      </ErrorBoundary>
    </Sentry.ErrorBoundary>
  );
}

export default App;
