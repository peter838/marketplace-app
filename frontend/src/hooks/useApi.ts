import { useState, useCallback, useRef, useEffect } from 'react'

interface UseApiOptions {
  onSuccess?: (data: any) => void
  onError?: (error: Error) => void
  retryCount?: number
  retryDelay?: number
}

interface UseApiState<T> {
  data: T | null
  loading: boolean
  error: Error | null
}

interface UseApiReturn<T> extends UseApiState<T> {
  execute: (...args: any[]) => Promise<T | null>
  reset: () => void
  refetch: () => Promise<T | null>
}

export function useApi<T = any>(
  apiFunction: (...args: any[]) => Promise<T>,
  options: UseApiOptions = {}
): UseApiReturn<T> {
  const { onSuccess, onError, retryCount = 0, retryDelay = 1000 } = options
  
  const [state, setState] = useState<UseApiState<T>>({
    data: null,
    loading: false,
    error: null
  })
  
  const lastArgsRef = useRef<any[]>([])
  const abortControllerRef = useRef<AbortController | null>(null)

  const execute = useCallback(async (...args: any[]): Promise<T | null> => {
    // Store args for potential retry
    lastArgsRef.current = args
    
    // Cancel previous request if exists
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
    }
    
    abortControllerRef.current = new AbortController()
    
    setState(prev => ({ ...prev, loading: true, error: null }))
    
    let attempts = 0
    const maxAttempts = retryCount + 1
    
    while (attempts < maxAttempts) {
      try {
        const result = await apiFunction(...args)
        
        setState({
          data: result,
          loading: false,
          error: null
        })
        
        onSuccess?.(result)
        return result
        
      } catch (error) {
        attempts++
        
        const isLastAttempt = attempts >= maxAttempts
        const isAborted = error instanceof Error && error.name === 'AbortError'
        
        if (isAborted) {
          return null
        }
        
        if (isLastAttempt) {
          const errorObj = error instanceof Error ? error : new Error(String(error))
          setState({
            data: null,
            loading: false,
            error: errorObj
          })
          onError?.(errorObj)
          return null
        }
        
        // Wait before retry
        await new Promise(resolve => setTimeout(resolve, retryDelay * attempts))
      }
    }
    
    return null
  }, [apiFunction, onSuccess, onError, retryCount, retryDelay])

  const reset = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
    }
    setState({
      data: null,
      loading: false,
      error: null
    })
  }, [])

  const refetch = useCallback(() => {
    return execute(...lastArgsRef.current)
  }, [execute])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort()
      }
    }
  }, [])

  return {
    ...state,
    execute,
    reset,
    refetch
  }
}

// Hook for paginated data
interface UsePaginatedApiOptions extends UseApiOptions {
  initialPage?: number
  perPage?: number
}

interface PaginatedData<T> {
  items: T[]
  total: number
  page: number
  per_page: number
  total_pages: number
  has_next: boolean
  has_prev: boolean
}

interface UsePaginatedApiReturn<T> extends UseApiReturn<PaginatedData<T>> {
  page: number
  setPage: (page: number) => void
  nextPage: () => void
  prevPage: () => void
  hasNext: boolean
  hasPrev: boolean
}

export function usePaginatedApi<T = any>(
  apiFunction: (page: number, perPage: number, ...args: any[]) => Promise<PaginatedData<T>>,
  options: UsePaginatedApiOptions = {}
): UsePaginatedApiReturn<T> {
  const { initialPage = 1, perPage = 20, ...apiOptions } = options
  
  const [page, setPage] = useState(initialPage)
  const [perPageState] = useState(perPage)
  
  const wrappedFunction = useCallback(
    (currentPage: number, currentPerPage: number, ...args: any[]) =>
      apiFunction(currentPage, currentPerPage, ...args),
    [apiFunction]
  )
  
  const { data, loading, error, execute, reset } = useApi<PaginatedData<T>>(
    wrappedFunction,
    apiOptions
  )

  const nextPage = useCallback(() => {
    if (data?.has_next) {
      setPage(p => p + 1)
    }
  }, [data?.has_next])

  const prevPage = useCallback(() => {
    if (data?.has_prev) {
      setPage(p => Math.max(1, p - 1))
    }
  }, [data?.has_prev])

  return {
    data,
    loading,
    error,
    execute,
    reset,
    refetch: () => execute(page, perPageState),
    page,
    setPage,
    nextPage,
    prevPage,
    hasNext: data?.has_next ?? false,
    hasPrev: data?.has_prev ?? false
  }
}
