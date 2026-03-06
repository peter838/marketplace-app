import { describe, it, expect } from 'vitest'
import {
  formatNumber,
  formatCompactNumber,
  formatRelativeTime,
  formatDate,
  formatRating,
  truncateText,
  formatFileSize,
  formatCurrency,
  markdownToPlainText,
} from '../utils/formatters'

describe('formatNumber', () => {
  it('formats number with commas', () => {
    expect(formatNumber(1000)).toBe('1,000')
    expect(formatNumber(1000000)).toBe('1,000,000')
    expect(formatNumber(1234567)).toBe('1,234,567')
  })

  it('handles small numbers', () => {
    expect(formatNumber(0)).toBe('0')
    expect(formatNumber(5)).toBe('5')
    expect(formatNumber(999)).toBe('999')
  })
})

describe('formatCompactNumber', () => {
  it('formats thousands', () => {
    expect(formatCompactNumber(1200)).toBe('1.2K')
    expect(formatCompactNumber(50000)).toBe('50K')
  })

  it('formats millions', () => {
    expect(formatCompactNumber(3500000)).toBe('3.5M')
    expect(formatCompactNumber(100000000)).toBe('100M')
  })
})

describe('formatRelativeTime', () => {
  it('formats recent times', () => {
    const now = new Date()
    const oneMinuteAgo = new Date(now.getTime() - 60000)
    const oneHourAgo = new Date(now.getTime() - 3600000)
    
    expect(formatRelativeTime(oneMinuteAgo)).toContain('minute')
    expect(formatRelativeTime(oneHourAgo)).toContain('hour')
  })
})

describe('formatDate', () => {
  it('formats date correctly', () => {
    const date = new Date('2024-03-15')
    const formatted = formatDate(date)
    expect(formatted).toContain('Mar')
    expect(formatted).toContain('2024')
  })
})

describe('formatRating', () => {
  it('formats full stars', () => {
    expect(formatRating(5)).toEqual({ full: 5, half: false, empty: 0 })
    expect(formatRating(3)).toEqual({ full: 3, half: false, empty: 2 })
  })

  it('formats half stars', () => {
    expect(formatRating(3.5)).toEqual({ full: 3, half: true, empty: 1 })
    expect(formatRating(4.7)).toEqual({ full: 4, half: true, empty: 0 })
  })
})

describe('truncateText', () => {
  it('truncates long text', () => {
    const longText = 'This is a very long text that needs to be truncated'
    expect(truncateText(longText, 20)).toBe('This is a very long...')
  })

  it('does not truncate short text', () => {
    expect(truncateText('Short', 20)).toBe('Short')
  })
})

describe('formatFileSize', () => {
  it('formats bytes', () => {
    expect(formatFileSize(500)).toBe('500.0 B')
  })

  it('formats kilobytes', () => {
    expect(formatFileSize(1024)).toBe('1.0 KB')
    expect(formatFileSize(1536)).toBe('1.5 KB')
  })

  it('formats megabytes', () => {
    expect(formatFileSize(1048576)).toBe('1.0 MB')
  })
})

describe('formatCurrency', () => {
  it('formats USD', () => {
    expect(formatCurrency(99.99)).toBe('$99.99')
    expect(formatCurrency(1000)).toBe('$1,000.00')
  })

  it('formats other currencies', () => {
    expect(formatCurrency(99.99, 'EUR')).toContain('99.99')
    expect(formatCurrency(99.99, 'GBP')).toContain('99.99')
  })
})

describe('markdownToPlainText', () => {
  it('removes headers', () => {
    expect(markdownToPlainText('# Header')).toBe('Header')
    expect(markdownToPlainText('## Subheader')).toBe('Subheader')
  })

  it('removes bold/italic', () => {
    expect(markdownToPlainText('**bold**')).toBe('bold')
    expect(markdownToPlainText('_italic_')).toBe('italic')
  })

  it('converts links to text', () => {
    expect(markdownToPlainText('[link text](http://example.com)')).toBe('link text')
  })
})
