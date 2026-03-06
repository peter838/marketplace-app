import { useState, useCallback, useRef, useEffect } from 'react'

interface UseAsyncState<T> {
  data: T | null
  error: Error | null
  isLoading: boolean
}

interface UseAsyncReturn<T> extends UseAsyncState<T> {
  execute: (...args: unknown[]) => Promise<T | null>
  reset: () => void
}

/**
 * Custom hook for handling async operations with loading and error states
 * Automatically handles cleanup on unmount
 * 
 * @param asyncFunction - The async function to execute
 * @param immediate - Whether to execute immediately (default: false)
 * @returns Object with data, error, isLoading, execute, and reset
 * 
 * @example
 * const { data, error, isLoading, execute } = useAsync(fetchUser)
 * 
 * // Later...
 * await execute(userId)
 */
export function useAsync<T>(
  asyncFunction: (...args: unknown[]) => Promise<T>,
  immediate: boolean = false
): UseAsyncReturn<T> {
  const [state, setState] = useState<UseAsyncState<T>>({
    data: null,
    error: null,
    isLoading: false,
  })

  const isMounted = useRef(true)
  const asyncFunctionRef = useRef(asyncFunction)

  // Update ref when function changes
  useEffect(() => {
    asyncFunctionRef.current = asyncFunction
  }, [asyncFunction])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      isMounted.current = false
    }
  }, [])

  const execute = useCallback(
    async (...args: unknown[]): Promise<T | null> => {
      setState({ data: null, error: null, isLoading: true })

      try {
        const data = await asyncFunctionRef.current(...args)
        
        if (isMounted.current) {
          setState({ data, error: null, isLoading: false })
        }
        
        return data
      } catch (error) {
        if (isMounted.current) {
          setState({
            data: null,
            error: error instanceof Error ? error : new Error(String(error)),
            isLoading: false,
          })
        }
        return null
      }
    },
    []
  )

  const reset = useCallback(() => {
    setState({ data: null, error: null, isLoading: false })
  }, [])

  // Execute immediately if requested
  useEffect(() => {
    if (immediate) {
      execute()
    }
  }, [immediate, execute])

  return {
    ...state,
    execute,
    reset,
  }
}

/**
 * Hook for optimistic updates
 * Updates UI immediately, then reverts on error
 * 
 * @param asyncFunction - The async function to execute
 * @param options - Configuration options
 * @returns Object with execute and state
 */
interface UseOptimisticOptions<T> {
  onSuccess?: (data: T) => void
  onError?: (error: Error, rollback: () => void) => void
  rollbackOnError?: boolean
}

export function useOptimistic<T, O = T>(
  asyncFunction: (optimisticData: O) => Promise<T>,
  options: UseOptimisticOptions<T> = {}
) {
  const { onSuccess, onError, rollbackOnError = true } = options
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<Error | null>(null)

  const execute = useCallback(
    async (optimisticData: O, rollback: () => void): Promise<T | null> => {
      setIsLoading(true)
      setError(null)

      try {
        const result = await asyncFunction(optimisticData)
        onSuccess?.(result)
        return result
      } catch (err) {
        const error = err instanceof Error ? err : new Error(String(err))
        setError(error)
        
        if (rollbackOnError) {
          rollback()
        }
        
        onError?.(error, rollback)
        return null
      } finally {
        setIsLoading(false)
      }
    },
    [asyncFunction, onSuccess, onError, rollbackOnError]
  )

  return {
    execute,
    isLoading,
    error,
    reset: () => setError(null),
  }
}
