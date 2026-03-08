import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { visualizer } from 'rollup-plugin-visualizer'
import { VitePWA } from 'vite-plugin-pwa'

/**
 * Extended Vite configuration for bundle analysis.
 * 
 * Usage:
 *   npm run analyze        - Generate bundle report
 *   npm run analyze:json   - Generate JSON report for CI
 * 
 * This config provides:
 * - Detailed bundle visualization
 * - Size budgets and warnings
 * - Duplicate detection
 * - Tree-shaking analysis
 */
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      strategies: 'generateSW',
      manifest: {
        name: 'SourceSage Marketplace',
        short_name: 'Marketplace',
        theme_color: '#0ea5e9',
      },
    }),
    // Bundle visualizer with multiple outputs
    visualizer({
      open: true,
      gzipSize: true,
      brotliSize: true,
      filename: 'dist/stats.html',
      template: 'treemap', // treemap, sunburst, network
      sourcemap: true,
    }),
    // JSON output for CI/CD
    process.env.ANALYZE_JSON === 'true' && visualizer({
      filename: 'dist/stats.json',
      template: 'raw-data',
      gzipSize: true,
      brotliSize: true,
    }),
  ].filter(Boolean),
  build: {
    sourcemap: true,
    rollupOptions: {
      output: {
        // Manual chunk splitting strategy
        manualChunks: {
          // Core React - rarely changes
          'vendor-react': ['react', 'react-dom', 'react-router-dom'],
          
          // UI components - changes occasionally
          'vendor-ui': ['lucide-react', 'clsx', 'tailwind-merge'],
          
          // Data fetching - changes occasionally
          'vendor-query': ['@tanstack/react-query'],
          
          // Error tracking - changes rarely
          'vendor-sentry': ['@sentry/react'],
        },
        // Entry chunk naming
        entryFileNames: 'assets/[name]-[hash].js',
        chunkFileNames: 'assets/[name]-[hash].js',
        // Asset naming with content hash
        assetFileNames: (assetInfo) => {
          const info = assetInfo.name?.split('.') || []
          const ext = info[info.length - 1] || ''
          
          // Images
          if (/png|jpe?g|svg|gif|tiff|bmp|ico|webp|avif/i.test(ext)) {
            return 'assets/images/[name]-[hash][extname]'
          }
          
          // Fonts
          if (/woff2?|ttf|otf|eot/i.test(ext)) {
            return 'assets/fonts/[name]-[hash][extname]'
          }
          
          // CSS
          if (ext === 'css') {
            return 'assets/css/[name]-[hash][extname]'
          }
          
          // Everything else
          return 'assets/[name]-[hash][extname]'
        },
      },
    },
    // Size warnings
    chunkSizeWarningLimit: 500, // KB
    // Terser options for better minification
    minify: 'terser',
    terserOptions: {
      compress: {
        drop_console: true,
        drop_debugger: true,
        pure_funcs: ['console.log', 'console.info', 'console.debug'],
        passes: 2,
      },
      mangle: {
        safari10: true,
      },
      format: {
        comments: false,
      },
    },
    // CSS optimization
    cssMinify: true,
    // Report compressed sizes
    reportCompressedSize: true,
  },
  // Optimize dependencies
  optimizeDeps: {
    include: [
      'react',
      'react-dom',
      'react-router-dom',
      'lucide-react',
      '@tanstack/react-query',
    ],
    exclude: ['@sentry/react'],
    force: true,
  },
})
