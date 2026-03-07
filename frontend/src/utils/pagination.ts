/**
 * Pagination utilities for API responses
 */

export interface PaginationParams {
  page: number
  per_page: number
}

export interface PageMetadata {
  page: number
  per_page: number
  total: number
  total_pages: number
  has_next: boolean
  has_prev: boolean
}

export interface PaginatedResponse<T> {
  items: T[]
  metadata: PageMetadata
}

/**
 * Calculate pagination metadata
 */
export function calculatePagination(
  total: number,
  page: number,
  perPage: number
): PageMetadata {
  const totalPages = Math.ceil(total / perPage)
  
  return {
    page,
    per_page: perPage,
    total,
    total_pages: totalPages,
    has_next: page < totalPages,
    has_prev: page > 1,
  }
}

/**
 * Paginate an array in memory
 */
export function paginateArray<T>(
  items: T[],
  page: number,
  perPage: number
): PaginatedResponse<T> {
  const total = items.length
  const startIndex = (page - 1) * perPage
  const endIndex = startIndex + perPage
  const paginatedItems = items.slice(startIndex, endIndex)
  
  return {
    items: paginatedItems,
    metadata: calculatePagination(total, page, perPage),
  }
}

/**
 * Get valid page number from query param
 */
export function parsePageParam(param: string | null, defaultPage = 1): number {
  if (!param) return defaultPage
  const page = parseInt(param, 10)
  return isNaN(page) || page < 1 ? defaultPage : page
}

/**
 * Get valid per_page number from query param
 */
export function parsePerPageParam(param: string | null, defaultPerPage = 12): number {
  if (!param) return defaultPerPage
  const perPage = parseInt(param, 10)
  return isNaN(perPage) || perPage < 1 || perPage > 100 ? defaultPerPage : perPage
}
