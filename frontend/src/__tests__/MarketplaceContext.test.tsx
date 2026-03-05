import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MarketplaceProvider, useMarketplace } from '../contexts/MarketplaceContext'
import type { AppSummary } from '../types'

// Mock fetch
const mockFetch = vi.fn()
vi.stubGlobal('fetch', mockFetch)

const TestComponent = () => {
  const { apps, loading, error, fetchApps } = useMarketplace()
  
  if (loading) return <div>Loading...</div>
  if (error) return <div>Error: {error}</div>
  return (
    <div>
      <div>Apps: {apps.length}</div>
      <button onClick={() => fetchApps()}>Fetch</button>
    </div>
  )
}

describe('MarketplaceContext', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('provides marketplace context to children', async () => {
    const mockApps: AppSummary[] = [
      {
        id: '1',
        slug: 'kumpulan',
        name: 'Kumpulan',
        short_description: 'Test app',
        developer_name: 'SourceSage',
        category_name: 'Procurement',
        logo_url: null,
        average_rating: 4.5,
        review_count: 10,
        install_count: 100,
        pricing_type: 'free'
      }
    ]

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        items: mockApps,
        total: 1,
        page: 1,
        per_page: 12,
        pages: 1
      })
    })

    render(
      <MarketplaceProvider>
        <TestComponent />
      </MarketplaceProvider>
    )

    // Initially no apps
    expect(screen.getByText('Apps: 0')).toBeInTheDocument()
  })
})
