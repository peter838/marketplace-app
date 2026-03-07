import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { useDebounce, useDebouncedCallback } from '../hooks/useDebounce'
import { useLocalStorage } from '../hooks/useLocalStorage'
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

  it('should debounce value changes', () => {
    const { result, rerender } = renderHook(
      ({ value }) => useDebounce(value, 500),
      { initialProps: { value: 'initial' } }
    )

    rerender({ value: 'changed' })
    expect(result.current).toBe('initial') // Should still be initial

    act(() => {
      vi.advanceTimersByTime(500)
    })

    expect(result.current).toBe('changed')
  })

  it('should reset timer on rapid changes', () => {
    const { result, rerender } = renderHook(
      ({ value }) => useDebounce(value, 500),
      { initialProps: { value: 'initial' } }
    )

    rerender({ value: 'change1' })
    act(() => {
      vi.advanceTimersByTime(300)
    })

    rerender({ value: 'change2' })
    act(() => {
      vi.advanceTimersByTime(300)
    })

    // Should still be initial because timer was reset
    expect(result.current).toBe('initial')

    act(() => {
      vi.advanceTimersByTime(200)
    })

    expect(result.current).toBe('change2')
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

    result.current('arg1')
    result.current('arg2')
    result.current('arg3')

    expect(callback).not.toHaveBeenCalled()

    act(() => {
      vi.advanceTimersByTime(500)
    })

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
    localStorage.setItem('test-key', JSON.stringify('stored-value'))
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))
    expect(result.current[0]).toBe('stored-value')
  })

  it('should update localStorage when value changes', async () => {
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))

    act(() => {
      result.current[1]('new-value')
    })

    // Wait for state update
    await waitFor(() => {
      expect(result.current[0]).toBe('new-value')
    })
    
    // localStorage should be updated
    expect(localStorage.getItem('test-key')).toBe(JSON.stringify('new-value'))
  })

  it('should handle JSON parsing errors gracefully', () => {
    localStorage.setItem('test-key', 'invalid-json')
    const { result } = renderHook(() => useLocalStorage('test-key', 'default'))
    expect(result.current[0]).toBe('default')
  })

  it('should handle complex objects', async () => {
    interface TestValue {
      count: number
      items: string[]
    }
    const defaultValue: TestValue = { count: 0, items: [] }
    const { result } = renderHook(() => useLocalStorage<TestValue>('test-key', defaultValue))

    act(() => {
      result.current[1]({ count: 5, items: ['a', 'b'] })
    })

    await waitFor(() => {
      expect(result.current[0]).toEqual({ count: 5, items: ['a', 'b'] })
    })
  })
})

describe('useAsync', () => {
  it('should handle successful async operation', async () => {
    const asyncFn = vi.fn().mockResolvedValue('success')
    const { result } = renderHook(() => useAsync(asyncFn))

    expect(result.current.isLoading).toBe(false)
    expect(result.current.data).toBeNull()
    expect(result.current.error).toBeNull()

    act(() => {
      result.current.execute('arg')
    })

    expect(result.current.isLoading).toBe(true)

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.data).toBe('success')
    expect(result.current.error).toBeNull()
    expect(asyncFn).toHaveBeenCalledWith('arg')
  })

  it('should handle async errors', async () => {
    const error = new Error('Test error')
    const asyncFn = vi.fn().mockRejectedValue(error)
    const { result } = renderHook(() => useAsync(asyncFn))

    act(() => {
      result.current.execute()
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.error).toBe(error)
    expect(result.current.data).toBeNull()
  })

  it('should reset state', async () => {
    const asyncFn = vi.fn().mockResolvedValue('success')
    const { result } = renderHook(() => useAsync(asyncFn))

    act(() => {
      result.current.execute()
    })

    await waitFor(() => {
      expect(result.current.data).toBe('success')
    })

    act(() => {
      result.current.reset()
    })

    expect(result.current.data).toBeNull()
    expect(result.current.error).toBeNull()
    expect(result.current.isLoading).toBe(false)
  })
})
