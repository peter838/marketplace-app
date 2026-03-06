import { describe, it, expect } from 'vitest'
import {
  validateEmail,
  validatePassword,
  validateUrl,
  validateRequired,
  validateMinLength,
  validateMaxLength,
  validateSlug,
} from '../utils/validation'

describe('validateEmail', () => {
  it('validates correct emails', () => {
    expect(validateEmail('test@example.com').valid).toBe(true)
    expect(validateEmail('user.name@domain.co.uk').valid).toBe(true)
  })

  it('rejects invalid emails', () => {
    expect(validateEmail('').valid).toBe(false)
    expect(validateEmail('invalid').valid).toBe(false)
    expect(validateEmail('@example.com').valid).toBe(false)
    expect(validateEmail('test@').valid).toBe(false)
  })
})

describe('validatePassword', () => {
  it('validates strong passwords', () => {
    expect(validatePassword('StrongPass123').valid).toBe(true)
    expect(validatePassword('MyP@ssw0rd').valid).toBe(true)
  })

  it('rejects weak passwords', () => {
    expect(validatePassword('').valid).toBe(false)
    expect(validatePassword('short').valid).toBe(false)
    expect(validatePassword('nouppercase123').valid).toBe(false)
    expect(validatePassword('NOLOWERCASE123').valid).toBe(false)
    expect(validatePassword('NoNumbers!').valid).toBe(false)
  })
})

describe('validateUrl', () => {
  it('validates correct URLs', () => {
    expect(validateUrl('https://example.com').valid).toBe(true)
    expect(validateUrl('http://localhost:3000').valid).toBe(true)
  })

  it('rejects invalid URLs', () => {
    expect(validateUrl('').valid).toBe(false)
    expect(validateUrl('not-a-url').valid).toBe(false)
  })
})

describe('validateRequired', () => {
  it('validates non-empty values', () => {
    expect(validateRequired('hello').valid).toBe(true)
    expect(validateRequired('  hello  ').valid).toBe(true)
  })

  it('rejects empty values', () => {
    expect(validateRequired('').valid).toBe(false)
    expect(validateRequired('   ').valid).toBe(false)
  })
})

describe('validateMinLength', () => {
  it('validates minimum length', () => {
    expect(validateMinLength('hello', 3).valid).toBe(true)
    expect(validateMinLength('hi', 5).valid).toBe(false)
  })
})

describe('validateMaxLength', () => {
  it('validates maximum length', () => {
    expect(validateMaxLength('hi', 5).valid).toBe(true)
    expect(validateMaxLength('hello world', 5).valid).toBe(false)
  })
})

describe('validateSlug', () => {
  it('validates correct slugs', () => {
    expect(validateSlug('my-app').valid).toBe(true)
    expect(validateSlug('app123').valid).toBe(true)
    expect(validateSlug('my-cool-app').valid).toBe(true)
  })

  it('rejects invalid slugs', () => {
    expect(validateSlug('').valid).toBe(false)
    expect(validateSlug('My App').valid).toBe(false)
    expect(validateSlug('app_name').valid).toBe(false)
    expect(validateSlug('-app').valid).toBe(false)
    expect(validateSlug('app-').valid).toBe(false)
  })
})
