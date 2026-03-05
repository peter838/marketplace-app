import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import AppCard from '../components/AppCard'
import type { App } from '../types'

const mockApp: App = {
  id: '1',
  slug: 'kumpulan',
  name: 'Kumpulan',
  tagline: 'Group buying for enterprise procurement',
  category: 'Procurement',
  developer: 'SourceSage',
  icon_url: 'https://example.com/icon.png',
  rating_avg: 4.5,
  rating_count: 128,
  install_count: 1024,
  is_published: true,
  created_at: '2024-01-01T00:00:00Z',
  updated_at: '2024-01-01T00:00:00Z'
}

const renderWithRouter = (component: React.ReactNode) => {
  return render(
    <BrowserRouter>
      {component}
    </BrowserRouter>
  )
}

describe('AppCard', () => {
  it('renders app name and tagline', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('Kumpulan')).toBeInTheDocument()
    expect(screen.getByText('Group buying for enterprise procurement')).toBeInTheDocument()
  })

  it('renders category badge', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('Procurement')).toBeInTheDocument()
  })

  it('renders rating with star icon', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('4.5')).toBeInTheDocument()
  })

  it('renders install count', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    expect(screen.getByText('1,024 installs')).toBeInTheDocument()
  })

  it('links to app detail page', () => {
    renderWithRouter(<AppCard app={mockApp} />)
    
    const link = screen.getByRole('link')
    expect(link).toHaveAttribute('href', '/apps/kumpulan')
  })

  it('renders placeholder when icon_url is missing', () => {
    const appWithoutIcon = { ...mockApp, icon_url: undefined }
    renderWithRouter(<AppCard app={appWithoutIcon} />)
    
    expect(screen.getByText('K')).toBeInTheDocument()
  })
})
