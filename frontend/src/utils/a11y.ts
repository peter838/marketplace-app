/**
 * Accessibility utilities for the Marketplace app.
 * 
 * Provides helpers for:
 * - ARIA attributes
 * - Focus management
 * - Screen reader announcements
 * - Keyboard navigation
 * - Color contrast
 */

/**
 * Generate unique IDs for ARIA attributes.
 */
export function generateId(prefix: string = 'a11y'): string {
  return `${prefix}-${Math.random().toString(36).substr(2, 9)}`;
}

/**
 * Create ARIA relationship attributes (aria-labelledby, aria-describedby).
 */
export function createAriaRelationship(
  type: 'labelledby' | 'describedby',
  ids: string[]
): Record<string, string> {
  return {
    [`aria-${type}`]: ids.join(' '),
  };
}

/**
 * Announce message to screen readers.
 */
export function announce(
  message: string,
  priority: 'polite' | 'assertive' = 'polite'
): void {
  // Find or create live region
  let liveRegion = document.getElementById(`a11y-live-${priority}`);
  
  if (!liveRegion) {
    liveRegion = document.createElement('div');
    liveRegion.id = `a11y-live-${priority}`;
    liveRegion.setAttribute('aria-live', priority);
    liveRegion.setAttribute('aria-atomic', 'true');
    liveRegion.className = 'sr-only';
    document.body.appendChild(liveRegion);
  }
  
  // Clear and set message
  liveRegion.textContent = '';
  setTimeout(() => {
    liveRegion!.textContent = message;
  }, 100);
}

/**
 * Trap focus within an element (for modals, dialogs).
 */
export function trapFocus(
  container: HTMLElement,
  options: {
    initialFocus?: HTMLElement;
    returnFocus?: HTMLElement;
    escapeDeactivates?: boolean;
  } = {}
): () => void {
  const {
    initialFocus,
    returnFocus = document.activeElement as HTMLElement,
    escapeDeactivates = true,
  } = options;

  const focusableSelectors = [
    'button:not([disabled])',
    '[href]',
    'input:not([disabled])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    '[tabindex]:not([tabindex="-1"])',
    '[contenteditable]',
  ].join(', ');

  function getFocusableElements(): HTMLElement[] {
    return Array.from(container.querySelectorAll(focusableSelectors));
  }

  function handleKeyDown(event: KeyboardEvent): void {
    if (event.key !== 'Tab') {
      if (event.key === 'Escape' && escapeDeactivates) {
        deactivate();
      }
      return;
    }

    const focusableElements = getFocusableElements();
    const firstElement = focusableElements[0];
    const lastElement = focusableElements[focusableElements.length - 1];

    if (event.shiftKey) {
      if (document.activeElement === firstElement) {
        event.preventDefault();
        lastElement?.focus();
      }
    } else {
      if (document.activeElement === lastElement) {
        event.preventDefault();
        firstElement?.focus();
      }
    }
  }

  function deactivate(): void {
    container.removeEventListener('keydown', handleKeyDown);
    returnFocus?.focus();
  }

  // Set up
  container.addEventListener('keydown', handleKeyDown);
  (initialFocus || getFocusableElements()[0])?.focus();

  return deactivate;
}

/**
 * Skip link utility for keyboard navigation.
 */
export function setupSkipLinks(): void {
  // Ensure skip link exists
  if (!document.getElementById('skip-link')) {
    const skipLink = document.createElement('a');
    skipLink.id = 'skip-link';
    skipLink.href = '#main-content';
    skipLink.className = `
      sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4
      focus:z-50 focus:px-4 focus:py-2 focus:bg-blue-600 focus:text-white
      focus:rounded focus:outline-none
    `;
    skipLink.textContent = 'Skip to main content';
    document.body.insertBefore(skipLink, document.body.firstChild);
  }

  // Ensure main content has id
  const main = document.querySelector('main');
  if (main && !main.id) {
    main.id = 'main-content';
    main.tabIndex = -1;
  }
}

/**
 * Calculate color contrast ratio between two colors.
 * Returns ratio (1-21) where 4.5 is minimum for AA, 7 for AAA.
 */
export function getContrastRatio(color1: string, color2: string): number {
  const lum1 = getLuminance(color1);
  const lum2 = getLuminance(color2);
  const brightest = Math.max(lum1, lum2);
  const darkest = Math.min(lum1, lum2);
  return (brightest + 0.05) / (darkest + 0.05);
}

function getLuminance(color: string): number {
  const rgb = parseColor(color);
  const [r, g, b] = rgb.map((c) => {
    c = c / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function parseColor(color: string): [number, number, number] {
  // Handle hex colors
  if (color.startsWith('#')) {
    const hex = color.slice(1);
    if (hex.length === 3) {
      return [
        parseInt(hex[0] + hex[0], 16),
        parseInt(hex[1] + hex[1], 16),
        parseInt(hex[2] + hex[2], 16),
      ];
    }
    return [
      parseInt(hex.slice(0, 2), 16),
      parseInt(hex.slice(2, 4), 16),
      parseInt(hex.slice(4, 6), 16),
    ];
  }

  // Handle rgb/rgba
  const match = color.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
  if (match) {
    return [parseInt(match[1]), parseInt(match[2]), parseInt(match[3])];
  }

  return [0, 0, 0];
}

/**
 * Check if color combination meets WCAG contrast requirements.
 */
export function meetsContrastRequirements(
  foreground: string,
  background: string,
  level: 'AA' | 'AAA' = 'AA',
  largeText: boolean = false
): boolean {
  const ratio = getContrastRatio(foreground, background);
  const threshold = level === 'AAA' ? 7 : largeText ? 3 : 4.5;
  return ratio >= threshold;
}

/**
 * ARIA label builders for common patterns.
 */
export const aria = {
  /**
   * Button with loading state.
   */
  button: (label: string, loading?: boolean, disabled?: boolean) => ({
    'aria-label': loading ? `${label} (loading)` : label,
    'aria-disabled': disabled || loading,
    'aria-busy': loading,
  }),

  /**
   * Navigation landmark.
   */
  navigation: (label: string) => ({
    role: 'navigation',
    'aria-label': label,
  }),

  /**
   * Search landmark.
   */
  search: () => ({
    role: 'search',
  }),

  /**
   * Alert/notification.
   */
  alert: (type: 'info' | 'success' | 'warning' | 'error' = 'info') => ({
    role: 'alert',
    'aria-live': type === 'error' ? 'assertive' : 'polite',
  }),

  /**
   * Progress indicator.
   */
  progress: (value: number, max: number, label?: string) => ({
    role: 'progressbar',
    'aria-valuenow': value,
    'aria-valuemin': 0,
    'aria-valuemax': max,
    'aria-label': label || 'Progress',
  }),

  /**
   * Expanded/collapsed state.
   */
  expandable: (expanded: boolean, controlsId: string) => ({
    'aria-expanded': expanded,
    'aria-controls': controlsId,
  }),

  /**
   * Current page in navigation.
   */
  currentPage: (isCurrent: boolean) => ({
    'aria-current': isCurrent ? 'page' : undefined,
  }),

  /**
   * Required form field.
   */
  required: () => ({
    'aria-required': true,
  }),

  /**
   * Invalid form field.
   */
  invalid: (message?: string) => ({
    'aria-invalid': true,
    'aria-errormessage': message,
  }),
};

/**
 * Focus management utilities.
 */
export const focus = {
  /**
   * Focus element by selector.
   */
  bySelector: (selector: string): boolean => {
    const element = document.querySelector(selector) as HTMLElement | null;
    element?.focus();
    return !!element;
  },

  /**
   * Focus first focusable element in container.
   */
  firstInContainer: (container: HTMLElement): boolean => {
    const element = container.querySelector(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    ) as HTMLElement | null;
    element?.focus();
    return !!element;
  },

  /**
   * Save and restore focus.
   */
  saveAndRestore: (callback: () => void | Promise<void>): Promise<void> => {
    const savedElement = document.activeElement as HTMLElement | null;
    
    return Promise.resolve(callback()).then(() => {
      savedElement?.focus();
    });
  },
};

/**
 * Keyboard shortcut handler.
 */
export function useKeyboardShortcut(
  shortcuts: Record<string, (event: KeyboardEvent) => void>
): void {
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      const key = [
        event.ctrlKey && 'Ctrl',
        event.metaKey && 'Meta',
        event.altKey && 'Alt',
        event.shiftKey && 'Shift',
        event.key,
      ]
        .filter(Boolean)
        .join('+');

      const callback = shortcuts[key];
      if (callback) {
        event.preventDefault();
        callback(event);
      }
    };

    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, [shortcuts]);
}

// Import useEffect for the keyboard shortcut hook
import { useEffect } from 'react';

export default {
  generateId,
  createAriaRelationship,
  announce,
  trapFocus,
  setupSkipLinks,
  getContrastRatio,
  meetsContrastRequirements,
  aria,
  focus,
  useKeyboardShortcut,
};
