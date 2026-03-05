import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import Hero from '../components/Hero'
import { MarketplaceProvider } from '../contexts/MarketplaceContext'

// Mock the context
vi.mock('../contexts/MarketplaceContext', () => ({
  useMarketplace: () => ({
    searchQuery: '',
    setSearchQuery: vi.fn(),
    fetchApps: vi.fn()
  }),
  MarketplaceProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>
}))

describe('Hero', () => {
  it('renders the hero title', () => {
    render(
      <MarketplaceProvider>
        <Hero />
      </MarketplaceProvider>
    )
    
    expect(screen.getByText('Discover Apps for SourceSage')).toBeInTheDocument()
  })

  it('renders the search input', () => {
    render(
      <MarketplaceProvider>
        <Hero />
      </MarketplaceProvider>
    )
    
    expect(screen.getByPlaceholderText('Search apps...')).toBeInTheDocument()
  })
})
