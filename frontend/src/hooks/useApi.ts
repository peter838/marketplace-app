/**
 * Custom hooks for API data fetching with caching and error handling
 */
import { useState, useEffect, useCallback, useRef } from 'react';
import * as Sentry from '@sentry/react';

interface UseApiOptions<T> {
  /** Initial data value */
  initialData?: T;
  /** Whether to fetch on mount */
  immediate?: boolean;
  /** Cache time in milliseconds */
  cacheTime?: number;
  /** Retry count on failure */
  retryCount?: number;
  /** Retry delay in milliseconds */
  retryDelay?: number;
}

interface UseApiState<T> {
  data: T | undefined;
  loading: boolean;
  error: Error | null;
}

interface UseApiReturn<T> extends UseApiState<T> {
  /** Refetch data manually */
  refetch: () => Promise<void>;
  /** Reset state to initial */
  reset: () => void;
  /** Whether data is stale */
  isStale: boolean;
}

// Simple in-memory cache
const cache = new Map<string, { data: unknown; timestamp: number }>();

/**
 * Generic API fetch hook with caching
 */
export function useApi<T>(
  fetchFn: () => Promise<T>,
  key: string,
  options: UseApiOptions<T> = {}
): UseApiReturn<T> {
  const {
    initialData,
    immediate = true,
    cacheTime = 5 * 60 * 1000, // 5 minutes
    retryCount = 3,
    retryDelay = 1000,
  } = options;

  const [state, setState] = useState<UseApiState<T>>({
    data: initialData,
    loading: immediate,
    error: null,
  });

  const [isStale, setIsStale] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  const isMountedRef = useRef(true);

  const execute = useCallback(async (isRetry = false): Promise<void> => {
    // Check cache first
    const cached = cache.get(key);
    if (cached && Date.now() - cached.timestamp < cacheTime && !isRetry) {
      setState({
        data: cached.data as T,
        loading: false,
        error: null,
      });
      setIsStale(false);
      return;
    }

    // Cancel previous request
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();

    setState(prev => ({ ...prev, loading: true, error: null }));
    setIsStale(false);

    let lastError: Error | null = null;

    for (let attempt = 0; attempt < retryCount; attempt++) {
      try {
        const data = await fetchFn();

        if (!isMountedRef.current) return;

        // Update cache
        cache.set(key, { data, timestamp: Date.now() });

        setState({
          data,
          loading: false,
          error: null,
        });
        return;
      } catch (error) {
        lastError = error instanceof Error ? error : new Error(String(error));
        
        if (!isMountedRef.current) return;

        // Don't retry on client errors (4xx)
        if (lastError.message.includes('4')) {
          break;
        }

        if (attempt < retryCount - 1) {
          await new Promise(resolve => setTimeout(resolve, retryDelay * (attempt + 1)));
        }
      }
    }

    // All retries failed
    if (isMountedRef.current) {
      setState({
        data: undefined,
        loading: false,
        error: lastError,
      });

      // Report to Sentry
      if (lastError) {
        Sentry.captureException(lastError, {
          extra: { apiKey: key, retryCount },
        });
      }
    }
  }, [fetchFn, key, cacheTime, retryCount, retryDelay]);

  const refetch = useCallback(async () => {
    await execute(true);
  }, [execute]);

  const reset = useCallback(() => {
    setState({
      data: initialData,
      loading: false,
      error: null,
    });
    setIsStale(false);
  }, [initialData]);

  useEffect(() => {
    isMountedRef.current = true;

    if (immediate) {
      execute();
    }

    // Mark as stale when cache expires
    const staleTimer = setTimeout(() => {
      setIsStale(true);
    }, cacheTime);

    return () => {
      isMountedRef.current = false;
      clearTimeout(staleTimer);
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, [execute, immediate, cacheTime]);

  return {
    ...state,
    refetch,
    reset,
    isStale,
  };
}

/**
 * Hook for paginated data fetching
 */
interface UsePaginatedApiOptions<T> extends Omit<UseApiOptions<T[]>, 'initialData'> {
  page?: number;
  perPage?: number;
}

interface PaginatedData<T> {
  items: T[];
  total: number;
  hasMore: boolean;
}

export function usePaginatedApi<T>(
  fetchFn: (page: number, perPage: number) => Promise<PaginatedData<T>>,
  key: string,
  options: UsePaginatedApiOptions<T> = {}
): UseApiReturn<PaginatedData<T>> & {
  loadMore: () => Promise<void>;
  hasMore: boolean;
} {
  const { page: initialPage = 1, perPage = 12, ...restOptions } = options;
  
  const [page, setPage] = useState(initialPage);
  const [allItems, setAllItems] = useState<T[]>([]);
  const [total, setTotal] = useState(0);

  const wrappedFetchFn = useCallback(async () => {
    const result = await fetchFn(page, perPage);
    
    if (page === 1) {
      setAllItems(result.items);
    } else {
      setAllItems(prev => [...prev, ...result.items]);
    }
    setTotal(result.total);
    
    return result;
  }, [fetchFn, page, perPage]);

  const { data, loading, error, refetch, reset, isStale } = useApi(
    wrappedFetchFn,
    `${key}-page-${page}`,
    { ...restOptions, immediate: true }
  );

  const loadMore = useCallback(async () => {
    if (!loading && allItems.length < total) {
      setPage(p => p + 1);
    }
  }, [loading, allItems.length, total]);

  const hasMore = allItems.length < total;

  return {
    data: data ? { ...data, items: allItems } : undefined,
    loading,
    error,
    refetch,
    reset: () => {
      setPage(1);
      setAllItems([]);
      reset();
    },
    isStale,
    loadMore,
    hasMore,
  };
}

/**
 * Hook for debounced value (useful for search inputs)
 */
export function useDebounce<T>(value: T, delay: number = 300): T {
  const [debouncedValue, setDebouncedValue] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedValue(value);
    }, delay);

    return () => {
      clearTimeout(timer);
    };
  }, [value, delay]);

  return debouncedValue;
}

/**
 * Hook for intersection observer (infinite scroll)
 */
export function useIntersectionObserver(
  callback: () => void,
  options: IntersectionObserverInit = {}
): (node: Element | null) => void {
  const observerRef = useRef<IntersectionObserver | null>(null);

  return useCallback((node: Element | null) => {
    if (observerRef.current) {
      observerRef.current.disconnect();
    }

    if (node) {
      observerRef.current = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting) {
          callback();
        }
      }, options);

      observerRef.current.observe(node);
    }
  }, [callback, options]);
}
