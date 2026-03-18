/**
 * Marketplace App Types
 */

/**
 * App category
 */
export interface AppCategory {
  id: string
  name: string
  slug: string
  icon_url?: string
  description?: string
}

/**
 * Basic app information
 */
export interface App {
  id: string
  name: string
  slug: string
  logo_url: string
  developer_name: string
  website_url?: string
  description?: string
  key_features?: string[]
  screenshots?: string[]
}

/**
 * Detailed app information with metrics
 */
export interface AppDetail extends App {
  average_rating: number
  review_count: number
  install_count: number
  category: AppCategory
}

/**
 * Paginated app list response
 */
export interface AppListResponse {
  items: App[]
  total: number
  page: number
  per_page: number
  total_pages: number
}

/**
 * Category list response
 */
export interface CategoryList {
  items: AppCategory[]
  total: number
}

/**
 * Install response after successful installation
 */
export interface InstallResponse {
  success: true
  app_slug: string
  install_id: string
  installed_at: string
  message: string
}

/**
 * Uninstall response after successful uninstallation
 */
export interface UninstallResponse {
  success: true
  app_slug: string
  uninstalled_at: string
  message: string
}

/**
 * User's installed apps list
 */
export interface MyInstallsResponse {
  success: true
  apps: {
    slug: string
    app_name: string
    installed_at: string
  }[]
}

/**
 * Install status check response
 */
export interface InstallStatusResponse {
  success: true
  app_slug: string
  is_installed: boolean
  installed_at?: string
}

/**
 * Install error response
 */
export interface InstallError {
  success: false
  error: string
  code?: string
}

/**
 * Install API response (union of success/error)
 */
export type InstallResponseUnion = InstallResponse | UninstallResponse | InstallError

/**
 * Install API endpoint responses
 */
export type InstallApiSuccess = InstallResponse | UninstallResponse | MyInstallsResponse | InstallStatusResponse
