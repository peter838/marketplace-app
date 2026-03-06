import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { useDebounce, useDebouncedCallback } from '../hooks/useDebounce'
import { useLocalStorage, useSessionStorage } from '../hooks/useLocalStorage'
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
    act(() => vi.advanceTimersByTime(500))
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

  it('should return a debounced function', () => {
    const callback = vi.fn()
    const { result } = renderHook(() => useDebouncedCallback(callback, 500))

    // Should return a function
    expect(typeof result.current).toBe('function')
  })

  it('should delay callback execution', () => {
    const callback = vi.fn()
    const { result } = renderHook(() => useDebouncedCallback(callback, 500))

    // Call the debounced function
    act(() => {
      result.current('test-arg')
    })

    // Should not be called immediately
    expect(callback).not.toHaveBeenCalled()

    // Fast forward
    act(() => {
      vi.advanceTimersByTime(500)
    })

    // Now should be called
    expect(callback).toHaveBeenCalledTimes(1)
    expect(callback).toHaveBeenCalledWith('test-arg')
  })
})

describe('useLocalStorage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should initialize with default value', () => {
    vi.mocked(localStorage.getItem).mockReturnValue(null)
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))
    expect(result.current[0]).toBe('default')
  })

  it('should read existing value from localStorage', () => {
    vi.mocked(localStorage.getItem).mockReturnValue(JSON.stringify('stored-value'))
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))
    expect(result.current[0]).toBe('stored-value')
  })

  it('should update localStorage when value changes', () => {
    vi.mocked(localStorage.getItem).mockReturnValue(null)
    const { result } = renderHook(() => useLocalStorage('test-key', 'initial'))

    act(() => {
      result.current[1]('updated')
    })

    expect(result.current[0]).toBe('updated')
    expect(localStorage.setItem).toHaveBeenCalledWith('test-key', JSON.stringify('updated'))
  })

  it('should handle JSON parsing errors gracefully', () => {
    vi.mocked(localStorage.getItem).mockReturnValue('invalid-json')
    const { result } = renderHook(() => useLocalStorage('test-key', 'fallback'))
    expect(result.current[0]).toBe('fallback')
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

    act(() => {
      result.current.execute()
    })

    await waitFor(() => {
      expect(result.current.data).toBe('data')
    })

    act(() => {
      result.current.reset()
    })

    expect(result.current.data).toBeNull()
    expect(result.current.error).toBeNull()
    expect(result.current.isLoading).toBe(false)
  })
})
