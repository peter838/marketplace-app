import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import Hero from '../components/Hero'

describe('Hero', () => {
  const defaultProps = {
    searchQuery: '',
    onSearchChange: vi.fn(),
    onCategorySelect: vi.fn(),
    selectedCategory: null
  }

  it('renders hero title', () => {
    render(<Hero {...defaultProps} />)
    
    expect(screen.getByText('SourceSage App Marketplace')).toBeInTheDocument()
  })

  it('renders search input', () => {
    render(<Hero {...defaultProps} />)
    
    expect(screen.getByPlaceholderText(/search apps/i)).toBeInTheDocument()
  })

  it('calls onSearchChange when typing', () => {
    const onSearchChange = vi.fn()
    render(<Hero {...defaultProps} onSearchChange={onSearchChange} />)
    
    const input = screen.getByPlaceholderText(/search apps/i)
    fireEvent.change(input, { target: { value: 'kumpulan' } })
    
    expect(onSearchChange).toHaveBeenCalledWith('kumpulan')
  })

  it('displays current search query', () => {
    render(<Hero {...defaultProps} searchQuery="test query" />)
    
    const input = screen.getByDisplayValue('test query')
    expect(input).toBeInTheDocument()
  })
})
