import * as Sentry from '@sentry/react'

const SENTRY_DSN = (import.meta as any).env.VITE_SENTRY_DSN
const ENVIRONMENT = (import.meta as any).env.VITE_ENVIRONMENT || 'development'

export function initSentry() {
  if (SENTRY_DSN) {
    Sentry.init({
      dsn: SENTRY_DSN,
      environment: ENVIRONMENT,
      integrations: [
        Sentry.browserTracingIntegration(),
        Sentry.replayIntegration({
          maskAllText: false,
          blockAllMedia: false,
        }),
      ],
      // Performance Monitoring
      tracesSampleRate: 1.0,
      // Session Replay
      replaysSessionSampleRate: 0.1,
      replaysOnErrorSampleRate: 1.0,
    })
  }
}

export { Sentry }
