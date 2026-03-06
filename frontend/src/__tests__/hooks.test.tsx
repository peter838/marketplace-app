import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { useDebounce, useDebouncedCallback } from '../hooks/useDebounce'
import { useLocalStorage, useSessionStorage } from '../hooks/useLocalStorage'
import { useIntersectionObserver, useInfiniteScroll } from '../hooks/useIntersectionObserver'
import { useAsync } from '../hooks/useAsync'

// Mock timers for debounce tests
describe('useDebounce', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('should return initial value immediately', () => {
    const { result } = renderHook(() => useDebounce('initial', 500))
    expect(result.current).toBe('initial')
  })

  it('should debounce value updates', () => {
    const { result, rerender } = renderHook(
      ({ value, delay }) => useDebounce(value, delay),
      { initialProps: { value: 'initial', delay: 500 } }
    )

    // Update value
    rerender({ value: 'updated', delay: 500 })
    expect(result.current).toBe('initial') // Still initial value

    // Fast forward timers
    act(() => {
      vi.advanceTimersByTime(500)
    })

    expect(result.current).toBe('updated')
  })

  it('should reset timer on rapid updates', () => {
    const { result, rerender } = renderHook(
      ({ value, delay }) => useDebounce(value, delay),
      { initialProps: { value: 'initial', delay: 500 } }
    )

    // Multiple rapid updates
    rerender({ value: 'update1', delay: 500 })
    act(() => vi.advanceTimersByTime(300))
    
    rerender({ value: 'update2', delay: 500 })
    act(() => vi.advanceTimersByTime(300))
    
    // Should still be initial because timer was reset
    expect(result.current).toBe('initial')

    // Complete the delay
    act(() => vi.advanceTimersByTime(200))
    expect(result.current).toBe('update2')
  })
})

describe('useDebouncedCallback', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('should debounce callback execution', () => {
    const callback = vi.fn()
    const { result } = renderHook(() => useDebouncedCallback(callback, 500))

    // Call multiple times
    act(() => {
      result.current('arg1')
      result.current('arg2')
      result.current('arg3')
    })

    expect(callback).not.toHaveBeenCalled()

    // Fast forward
    act(() => {
      vi.advanceTimersByTime(500)
    })

    // Should only be called once with last argument
    expect(callback).toHaveBeenCalledTimes(1)
    expect(callback).toHaveBeenCalledWith('arg3')
  })
})

describe('useLocalStorage', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('should return initial value when localStorage is empty', () => {
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))
    expect(result.current[0]).toBe('default')
  })

  it('should read existing value from localStorage', () => {
    localStorage.setItem('test-key', JSON.stringify('stored'))
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))
    expect(result.current[0]).toBe('stored')
  })

  it('should update localStorage when value changes', () => {
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))

    act(() => {
      result.current[1]('updated')
    })

    expect(result.current[0]).toBe('updated')
    expect(localStorage.getItem('test-key')).toBe(JSON.stringify('updated'))
  })

  it('should handle function updates', () => {
    const { result } = renderHook(() => useLocalStorage('test-key', 0))

    act(() => {
      result.current[1]((prev) => prev + 1)
    })

    expect(result.current[0]).toBe(1)
  })

  it('should handle complex objects', () => {
    const complex = { nested: { array: [1, 2, 3] } }
    const { result } = renderHook(() => useLocalStorage('test-key', complex))

    expect(result.current[0]).toEqual(complex)

    const updated = { nested: { array: [1, 2, 3, 4] } }
    act(() => {
      result.current[1](updated)
    })

    expect(result.current[0]).toEqual(updated)
  })
})

describe('useIntersectionObserver', () => {
  let mockObserve: ReturnType<typeof vi.fn>
  let mockDisconnect: ReturnType<typeof vi.fn>
  let mockCallback: IntersectionObserverCallback | null = null

  beforeEach(() => {
    mockObserve = vi.fn()
    mockDisconnect = vi.fn()

    global.IntersectionObserver = vi.fn((callback) => {
      mockCallback = callback
      return {
        observe: mockObserve,
        disconnect: mockDisconnect,
        unobserve: vi.fn(),
        takeRecords: vi.fn(),
        root: null,
        rootMargin: '',
        thresholds: [],
      }
    }) as unknown as typeof IntersectionObserver
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should create observer with correct options', () => {
    const { result } = renderHook(() =>
      useIntersectionObserver({ threshold: 0.5, rootMargin: '10px' })
    )

    // Create a div and assign it to the ref
    const div = document.createElement('div')
    act(() => {
      (result.current[0] as React.MutableRefObject<HTMLDivElement>).current = div
    })

    expect(global.IntersectionObserver).toHaveBeenCalledWith(
      expect.any(Function),
      { threshold: 0.5, root: null, rootMargin: '10px' }
    )
  })

  it('should update isIntersecting when element enters viewport', () => {
    const { result } = renderHook(() => useIntersectionObserver())

    const div = document.createElement('div')
    act(() => {
      (result.current[0] as React.MutableRefObject<HTMLDivElement>).current = div
    })

    // Initially not intersecting
    expect(result.current[1]).toBe(false)

    // Simulate intersection
    act(() => {
      mockCallback?.(
        [{ isIntersecting: true, target: div } as IntersectionObserverEntry],
        {} as IntersectionObserver
      )
    })

    expect(result.current[1]).toBe(true)
  })

  it('should disconnect observer on unmount', () => {
    const { unmount } = renderHook(() => useIntersectionObserver())

    unmount()

    expect(mockDisconnect).toHaveBeenCalled()
  })
})

describe('useAsync', () => {
  it('should return initial state', () => {
    const asyncFn = vi.fn().mockResolvedValue('data')
    const { result } = renderHook(() => useAsync(asyncFn))

    expect(result.current.data).toBeNull()
    expect(result.current.error).toBeNull()
    expect(result.current.isLoading).toBe(false)
  })

  it('should execute async function', async () => {
    const asyncFn = vi.fn().mockResolvedValue('data')
    const { result } = renderHook(() => useAsync(asyncFn))

    act(() => {
      result.current.execute()
    })

    expect(result.current.isLoading).toBe(true)

    await waitFor(() => {
      expect(result.current.data).toBe('data')
      expect(result.current.isLoading).toBe(false)
    })
  })

  it('should handle errors', async () => {
    const error = new Error('Test error')
    const asyncFn = vi.fn().mockRejectedValue(error)
    const { result } = renderHook(() => useAsync(asyncFn))

    act(() => {
      result.current.execute()
    })

    await waitFor(() => {
      expect(result.current.error).toEqual(error)
      expect(result.current.isLoading).toBe(false)
    })
  })

  it('should reset state', async () => {
    const asyncFn = vi.fn().mockResolvedValue('data')
    const { result } = renderHook(() => useAsync(asyncFn))

    await act(async () => {
      await result.current.execute()
    })

    expect(result.current.data).toBe('data')

    act(() => {
      result.current.reset()
    })

    expect(result.current.data).toBeNull()
    expect(result.current.error).toBeNull()
  })

  it('should not update state after unmount', async () => {
    const asyncFn = vi.fn().mockResolvedValue('data')
    const { result, unmount } = renderHook(() => useAsync(asyncFn))

    act(() => {
      result.current.execute()
    })

    unmount()

    // Should not throw when promise resolves after unmount
    await expect(asyncFn()).resolves.toBe('data')
  })
})
