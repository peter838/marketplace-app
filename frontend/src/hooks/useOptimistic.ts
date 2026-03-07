import { useState, useCallback, useRef } from 'react';

interface OptimisticState<T> {
  data: T;
  isPending: boolean;
  error: Error | null;
}

interface OptimisticOptions<T> {
  onError?: (error: Error, previousData: T) => void;
  onSuccess?: (data: T) => void;
}

/**
 * useOptimistic - A hook for optimistic UI updates.
 * 
 * Provides immediate UI feedback while operations are in progress,
 * with automatic rollback on error.
 * 
 * @example
 * ```tsx
 * const { data, update, isPending } = useOptimistic(todos, {
 *   onError: (err) => toast.error(err.message),
 * });
 * 
 * const handleAddTodo = async (todo) => {
 *   await update(
 *     [...data, todo], // Optimistic update
 *     async () => {
 *       await api.addTodo(todo); // Actual API call
 *       return [...data, todo];
 *     }
 *   );
 * };
 * ```
 */
export function useOptimistic<T>(
  initialData: T,
  options: OptimisticOptions<T> = {}
) {
  const [state, setState] = useState<OptimisticState<T>>({
    data: initialData,
    isPending: false,
    error: null,
  });

  const pendingRef = useRef<Promise<void> | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  /**
   * Perform an optimistic update.
   * 
   * @param optimisticData - The data to show immediately
   * @param mutation - Async function that performs the actual operation
   * @returns Promise that resolves when mutation completes
   */
  const update = useCallback(
    async (
      optimisticData: T,
      mutation: (abortSignal: AbortSignal) => Promise<T>
    ): Promise<void> => {
      // Cancel any pending operation
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }

      const abortController = new AbortController();
      abortControllerRef.current = abortController;

      const previousData = state.data;

      // Apply optimistic update
      setState({
        data: optimisticData,
        isPending: true,
        error: null,
      });

      try {
        // Perform actual mutation
        const result = await mutation(abortController.signal);

        // Only update if not aborted
        if (!abortController.signal.aborted) {
          setState({
            data: result,
            isPending: false,
            error: null,
          });
          options.onSuccess?.(result);
        }
      } catch (error) {
        // Only handle error if not aborted
        if (!abortController.signal.aborted) {
          const err = error instanceof Error ? error : new Error(String(error));
          
          // Rollback to previous data
          setState({
            data: previousData,
            isPending: false,
            error: err,
          });
          
          options.onError?.(err, previousData);
        }
      }
    },
    [state.data, options]
  );

  /**
   * Reset to initial data or provided data
   */
  const reset = useCallback((data?: T) => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    
    setState({
      data: data ?? initialData,
      isPending: false,
      error: null,
    });
  }, [initialData]);

  /**
   * Manually set error state
   */
  const setError = useCallback((error: Error | null) => {
    setState(prev => ({
      ...prev,
      error,
    }));
  }, []);

  return {
    data: state.data,
    isPending: state.isPending,
    error: state.error,
    update,
    reset,
    setError,
  };
}

/**
 * useOptimisticList - Specialized hook for optimistic list operations.
 */
export function useOptimisticList<T extends { id: string }>(
  initialItems: T[] = [],
  options: OptimisticOptions<T[]> = {}
) {
  const { data, isPending, error, update, reset, setError } = useOptimistic(
    initialItems,
    options
  );

  /**
   * Optimistically add an item
   */
  const addItem = useCallback(
    async (
      item: T,
      mutation: () => Promise<T>
    ): Promise<void> => {
      const optimisticItems = [...data, item];
      await update(optimisticItems, async () => {
        const result = await mutation();
        return [...data, result];
      });
    },
    [data, update]
  );

  /**
   * Optimistically update an item
   */
  const updateItem = useCallback(
    async (
      id: string,
      updates: Partial<T>,
      mutation: () => Promise<T>
    ): Promise<void> => {
      const optimisticItems = data.map(item =>
        item.id === id ? { ...item, ...updates } : item
      );
      await update(optimisticItems, async () => {
        const result = await mutation();
        return data.map(item => (item.id === id ? result : item));
      });
    },
    [data, update]
  );

  /**
   * Optimistically remove an item
   */
  const removeItem = useCallback(
    async (
      id: string,
      mutation: () => Promise<void>
    ): Promise<void> => {
      const optimisticItems = data.filter(item => item.id !== id);
      await update(optimisticItems, async () => {
        await mutation();
        return data.filter(item => item.id !== id);
      });
    },
    [data, update]
  );

  /**
   * Optimistically reorder items
   */
  const reorderItems = useCallback(
    async (
      newOrder: string[], // Array of IDs in new order
      mutation: () => Promise<T[]>
    ): Promise<void> => {
      const itemMap = new Map(data.map(item => [item.id, item]));
      const optimisticItems = newOrder
        .map(id => itemMap.get(id))
        .filter((item): item is T => item !== undefined);
      
      await update(optimisticItems, async () => {
        return await mutation();
      });
    },
    [data, update]
  );

  return {
    items: data,
    isPending,
    error,
    addItem,
    updateItem,
    removeItem,
    reorderItems,
    reset,
    setError,
  };
}

export default useOptimistic;
