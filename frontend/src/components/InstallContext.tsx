import { createContext, useContext, useState, useEffect, ReactNode } from 'react'
import { api } from '../utils/api'
import type { InstallStatusResponse, MyInstallsResponse, InstallResponseUnion, InstallApiSuccess } from '../types'

/**
 * Install context state
 */
interface InstallContextType {
  /** Whether the app is installed for the current user */
  isInstalled: boolean
  /** Installation timestamp if installed */
  installedAt: string | undefined
  /** Loading state for install status */
  loading: boolean
  /** Refresh install status */
  refreshStatus: () => Promise<void>
  /** Install app */
  installApp: (appSlug: string) => Promise<InstallResponseUnion>
  /** Uninstall app */
  uninstallApp: (appSlug: string) => Promise<InstallResponseUnion>
  /** Get user's installed apps */
  getMyInstalls: () => Promise<MyInstallsResponse>
}

/**
 * Install context value (initial state)
 */
const initialInstallContext: InstallContextType = {
  isInstalled: false,
  installedAt: undefined,
  loading: true,
  refreshStatus: async () => {},
  installApp: async () => ({ success: false, error: 'Not implemented' }),
  uninstallApp: async () => ({ success: false, error: 'Not implemented' }),
  getMyInstalls: async () => ({ success: true, apps: [] }),
}

/**
 * Install context
 */
const InstallContext = createContext<InstallContextType>(initialInstallContext)

/**
 * Install context provider props
 */
interface InstallProviderProps {
  /** App slug to track */
  appSlug?: string
  /** Children components */
  children: ReactNode
}

/**
 * Install context provider
 */
export function InstallProvider({ appSlug, children }: InstallProviderProps) {
  const [isInstalled, setIsInstalled] = useState(false)
  const [installedAt, setInstalledAt] = useState<string | undefined>(undefined)
  const [loading, setLoading] = useState(true)

  /**
   * Check install status for specific app
   */
  const refreshStatus = async () => {
    if (!appSlug) {
      setLoading(false)
      return
    }

    setLoading(true)
    try {
      const response = await api.get<InstallStatusResponse>(`/marketplace/apps/${appSlug}/install-status`)
      setIsInstalled(response.is_installed)
      setInstalledAt(response.installed_at)
    } catch (error) {
      console.error('Failed to check install status:', error)
      setIsInstalled(false)
      setInstalledAt(undefined)
    } finally {
      setLoading(false)
    }
  }

  /**
   * Install app
   */
  const installApp = async (slug: string): Promise<InstallResponseUnion> => {
    try {
      const response = await api.post<InstallResponseUnion>(`/marketplace/apps/${slug}/install`)
      if (response.success) {
        setIsInstalled(true)
        setInstalledAt((response as InstallStatusResponse).installed_at || new Date().toISOString())
      }
      return response
    } catch (error) {
      console.error('Failed to install app:', error)
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to install app',
      }
    }
  }

  /**
   * Uninstall app
   */
  const uninstallApp = async (slug: string): Promise<InstallResponseUnion> => {
    try {
      const response = await api.delete<InstallResponseUnion>(`/marketplace/apps/${slug}/install`)
      if (response.success) {
        setIsInstalled(false)
        setInstalledAt(undefined)
      }
      return response
    } catch (error) {
      console.error('Failed to uninstall app:', error)
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Failed to uninstall app',
      }
    }
  }

  /**
   * Get user's installed apps
   */
  const getMyInstalls = async (): Promise<MyInstallsResponse> => {
    try {
      const response = await api.get<MyInstallsResponse>('/marketplace/my-installs')
      return response
    } catch (error) {
      console.error('Failed to get installed apps:', error)
      return { success: true, apps: [] }
    }
  }

  /**
   * Load install status on mount
   */
  useEffect(() => {
    refreshStatus()
  }, [appSlug])

  return (
    <InstallContext.Provider
      value={{
        isInstalled,
        installedAt,
        loading,
        refreshStatus,
        installApp,
        uninstallApp,
        getMyInstalls,
      }}
    >
      {children}
    </InstallContext.Provider>
  )
}

/**
 * Install context hook
 */
export function useInstall() {
  const context = useContext(InstallContext)
  if (context === undefined) {
    throw new Error('useInstall must be used within an InstallProvider')
  }
  return context
}

/**
 * Install button component
 */
export function InstallButton({ appSlug }: { appSlug: string }) {
  const { isInstalled, loading, installApp, uninstallApp } = useInstall()

  if (loading) {
    return (
      <button
        disabled
        className="inline-flex items-center gap-2 px-6 py-3 bg-gray-200 text-gray-500 font-medium rounded-xl cursor-not-allowed"
      >
        <span className="w-4 h-4 border-2 border-gray-400 border-t-transparent rounded-full animate-spin" />
        Loading...
      </button>
    )
  }

  return (
    <button
      onClick={() => isInstalled ? uninstallApp(appSlug) : installApp(appSlug)}
      className={`inline-flex items-center gap-2 px-6 py-3 font-medium rounded-xl transition-colors ${
        isInstalled
          ? 'bg-red-50 text-red-600 hover:bg-red-100'
          : 'bg-primary-600 text-white hover:bg-primary-700'
      }`}
    >
      {isInstalled ? (
        <>
          Uninstall
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </>
      ) : (
        <>
          Install
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
          </svg>
        </>
      )}
    </button>
  )
}
