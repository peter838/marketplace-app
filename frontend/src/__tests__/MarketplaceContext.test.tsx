import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, act } from '@testing-library/react'
import { MarketplaceProvider, useMarketplace } from '../contexts/MarketplaceContext'
import type { App } from '../types'

// Mock fetch
const mockFetch = vi.fn()
global.fetch = mockFetch

const TestComponent = () => {
  const { apps, loading, error, searchQuery, setSearchQuery } = useMarketplace()
  
  return (
    <div>
      <div data-testid="loading">{loading ? 'Loading' : 'Not Loading'}</div>
      <div data-testid="error">{error || 'No Error'}</div>
      <div data-testid="app-count">{apps.length} apps</div>
      <div data-testid="search">{searchQuery}</div>
      <button onClick={() => setSearchQuery('test')} data-testid="search-btn">
        Search
      </button>
    </div>
  )
}

const renderWithProvider = () => {
  return render(
    <MarketplaceProvider>
      <TestComponent />
    </MarketplaceProvider>
  )
}

describe('MarketplaceContext', () => {
  beforeEach(() => {
    mockFetch.mockClear()
  })

  it('shows loading initially', () => {
    mockFetch.mockImplementation(() => new Promise(() => {})) // Never resolves
    
    renderWithProvider()
    
    expect(screen.getByTestId('loading')).toHaveTextContent('Loading')
  })

  it('fetches apps on mount', async () => {
    const mockApps: App[] = [
      {
        id: '1',
        slug: 'kumpulan',
        name: 'Kumpulan',
        tagline: 'Test',
        category: 'Procurement',
        developer: 'SourceSage',
        rating_avg: 4.5,
        rating_count: 10,
        install_count: 100,
        is_published: true,
        created_at: '2024-01-01T00:00:00Z',
        updated_at: '2024-01-01T00:00:00Z'
      }
    ]
    
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockApps
    })
    
    renderWithProvider()
    
    await waitFor(() => {
      expect(screen.getByTestId('app-count')).toHaveTextContent('1 apps')
    })
  })

  it('handles fetch error', async () => {
    mockFetch.mockRejectedValueOnce(new Error('Network error'))
    
    renderWithProvider()
    
    await waitFor(() => {
      expect(screen.getByTestId('error')).toHaveTextContent('Network error')
    })
  })

  it('updates search query', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => []
    })
    
    renderWithProvider()
    
    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('Not Loading')
    })
    
    act(() => {
      screen.getByTestId('search-btn').click()
    })
    
    await waitFor(() => {
      expect(screen.getByTestId('search')).toHaveTextContent('test')
    })
  })
})
