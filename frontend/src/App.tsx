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
import { Layout } from './components/Layout';
import { LoadingSpinner } from './components/LoadingSpinner';
import { ErrorBoundary } from './components/ErrorBoundary';

// Lazy load page components for code splitting
const HomePage = lazy(() => import('./pages/HomePage').then(m => ({ default: m.HomePage })));
const AppDetailPage = lazy(() => import('./pages/AppDetailPage').then(m => ({ default: m.AppDetailPage })));
const AdminLoginPage = lazy(() => import('./pages/admin/LoginPage').then(m => ({ default: m.AdminLoginPage })));
const AdminDashboardPage = lazy(() => import('./pages/admin/DashboardPage').then(m => ({ default: m.DashboardPage })));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage').then(m => ({ default: m.NotFoundPage })));

// Preload critical routes after initial load
const preloadCriticalRoutes = () => {
  // Preload app detail page after initial render
  setTimeout(() => {
    const AppDetailPagePreload = import('./pages/AppDetailPage');
    console.debug('[App] Preloaded AppDetailPage');
  }, 2000);
};

// Initialize preloading
if (typeof window !== 'undefined') {
  window.addEventListener('load', preloadCriticalRoutes);
}

/**
 * Page loading fallback component
 */
const PageLoader = () => (
  <div className="min-h-[60vh] flex items-center justify-center">
    <LoadingSpinner size="lg" />
  </div>
);

/**
 * Main App component with routing and code splitting
 */
function App() {
  return (
    <Sentry.ErrorBoundary
      fallback={({ error, resetError }) => (
        <div className="min-h-screen flex items-center justify-center p-4">
          <div className="text-center max-w-md">
            <h1 className="text-2xl font-bold text-gray-900 mb-4">Something went wrong</h1>
            <p className="text-gray-600 mb-6">
              We apologize for the inconvenience. Please try refreshing the page.
            </p>
            <button
              onClick={resetError}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
            >
              Try Again
            </button>
          </div>
        </div>
      )}
    >
      <ErrorBoundary>
        <Router>
          <Layout>
            <Suspense fallback={<PageLoader />}>
              <Routes>
                <Route path="/" element={<HomePage />} />
                <Route path="/apps/:slug" element={<AppDetailPage />} />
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
