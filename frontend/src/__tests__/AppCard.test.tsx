import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import AppCard from '../components/AppCard'
import type { AppSummary } from '../types'

const mockApp: AppSummary = {
  id: '1',
  slug: 'kumpulan',
  name: 'Kumpulan',
  short_description: 'Group buying for enterprise procurement',
  category_name: 'Procurement',
  developer_name: 'SourceSage',
  logo_url: 'https://example.com/icon.png',
  average_rating: 4.5,
  review_count: 128,
  install_count: 1024,
  pricing_type: 'free'
}

const renderWithRouter = (component: React.ReactNode) => {
  return render(
    <BrowserRouter>
      {component}
    </BrowserRouter>
  )
}

describe('AppCard', () => {
  it('renders app name and description', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('Kumpulan')).toBeInTheDocument()
    expect(screen.getByText('Group buying for enterprise procurement')).toBeInTheDocument()
  })

  it('renders developer name', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('SourceSage')).toBeInTheDocument()
  })

  it('renders rating', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('4.5')).toBeInTheDocument()
  })

  it('renders install count', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('1.0K')).toBeInTheDocument()
  })

  it('links to app detail page', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    const link = screen.getByRole('link')
    expect(link).toHaveAttribute('href', '/apps/kumpulan')
  })

  it('renders placeholder when logo_url is null', () => {
    const appWithoutLogo = { ...mockApp, logo_url: null }
    renderWithRouter(<AppCard app={appWithoutLogo} />)
    
    expect(screen.getByAltText('Kumpulan')).toHaveAttribute('src', 'https://placehold.co/128x128')
  })
})
