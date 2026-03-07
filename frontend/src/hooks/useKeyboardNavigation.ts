import { useState, useCallback, useEffect, useRef, RefObject } from 'react';

interface UseKeyboardNavigationOptions {
  itemCount: number;
  orientation?: 'horizontal' | 'vertical' | 'both';
  loop?: boolean;
  onSelect?: (index: number) => void;
  onEscape?: () => void;
  onEnter?: (index: number) => void;
  enabled?: boolean;
}

interface UseKeyboardNavigationResult {
  focusedIndex: number;
  setFocusedIndex: (index: number) => void;
  handleKeyDown: (event: React.KeyboardEvent) => void;
  getItemProps: (index: number) => {
    tabIndex: number;
    onKeyDown: (event: React.KeyboardEvent) => void;
    onFocus: () => void;
    onClick: () => void;
    ref: (el: HTMLElement | null) => void;
    role: string;
    'aria-selected': boolean;
  };
  containerProps: {
    role: string;
    'aria-orientation': string;
    tabIndex: number;
    onKeyDown: (event: React.KeyboardEvent) => void;
  };
}

/**
 * useKeyboardNavigation - A hook for keyboard navigation in lists and grids.
 * 
 * Implements WAI-ARIA keyboard navigation patterns for accessible lists,
 menus, and grids.
 * 
 * @example
 * ```tsx
 * const { getItemProps, containerProps, focusedIndex } = useKeyboardNavigation({
 *   itemCount: apps.length,
 *   orientation: 'vertical',
 *   onSelect: (index) => setSelectedApp(apps[index]),
 * });
 * 
 * return (
 *   <div {...containerProps}>
 *     {apps.map((app, index) => (
 *       <div key={app.id} {...getItemProps(index)}>
 *         {app.name}
 *       </div>
 *     ))}
 *   </div>
 * );
 * ```
 */
export function useKeyboardNavigation({
  itemCount,
  orientation = 'vertical',
  loop = true,
  onSelect,
  onEscape,
  onEnter,
  enabled = true,
}: UseKeyboardNavigationOptions): UseKeyboardNavigationResult {
  const [focusedIndex, setFocusedIndex] = useState(0);
  const itemRefs = useRef<Map<number, HTMLElement | null>>(new Map());

  // Focus the item when focusedIndex changes
  useEffect(() => {
    if (enabled) {
      const element = itemRefs.current.get(focusedIndex);
      element?.focus();
    }
  }, [focusedIndex, enabled]);

  const focusItem = useCallback((index: number) => {
    if (index >= 0 && index < itemCount) {
      setFocusedIndex(index);
      onSelect?.(index);
    }
  }, [itemCount, onSelect]);

  const handleKeyDown = useCallback((event: React.KeyboardEvent) => {
    if (!enabled) return;

    const isHorizontal = orientation === 'horizontal' || orientation === 'both';
    const isVertical = orientation === 'vertical' || orientation === 'both';

    switch (event.key) {
      case 'ArrowDown':
        if (isVertical) {
          event.preventDefault();
          if (focusedIndex < itemCount - 1) {
            focusItem(focusedIndex + 1);
          } else if (loop) {
            focusItem(0);
          }
        }
        break;

      case 'ArrowUp':
        if (isVertical) {
          event.preventDefault();
          if (focusedIndex > 0) {
            focusItem(focusedIndex - 1);
          } else if (loop) {
            focusItem(itemCount - 1);
          }
        }
        break;

      case 'ArrowRight':
        if (isHorizontal) {
          event.preventDefault();
          if (focusedIndex < itemCount - 1) {
            focusItem(focusedIndex + 1);
          } else if (loop) {
            focusItem(0);
          }
        }
        break;

      case 'ArrowLeft':
        if (isHorizontal) {
          event.preventDefault();
          if (focusedIndex > 0) {
            focusItem(focusedIndex - 1);
          } else if (loop) {
            focusItem(itemCount - 1);
          }
        }
        break;

      case 'Home':
        event.preventDefault();
        focusItem(0);
        break;

      case 'End':
        event.preventDefault();
        focusItem(itemCount - 1);
        break;

      case 'Enter':
      case ' ':
        event.preventDefault();
        onEnter?.(focusedIndex);
        onSelect?.(focusedIndex);
        break;

      case 'Escape':
        onEscape?.();
        break;

      case 'Tab':
        // Allow default tab behavior
        break;

      default:
        // Handle letter keys for type-ahead
        if (event.key.length === 1 && event.key.match(/[a-z]/i)) {
          // Could implement type-ahead search here
        }
        break;
    }
  }, [enabled, orientation, focusedIndex, itemCount, loop, focusItem, onEnter, onSelect, onEscape]);

  const getItemProps = useCallback((index: number) => {
    return {
      tabIndex: index === focusedIndex ? 0 : -1,
      onKeyDown: handleKeyDown,
      onFocus: () => setFocusedIndex(index),
      onClick: () => {
        setFocusedIndex(index);
        onSelect?.(index);
      },
      ref: (el: HTMLElement | null) => {
        itemRefs.current.set(index, el);
      },
      role: 'option',
      'aria-selected': index === focusedIndex,
    };
  }, [focusedIndex, handleKeyDown, onSelect]);

  const containerProps = {
    role: 'listbox',
    'aria-orientation': orientation === 'both' ? 'vertical' : orientation,
    tabIndex: -1,
    onKeyDown: handleKeyDown,
  };

  return {
    focusedIndex,
    setFocusedIndex,
    handleKeyDown,
    getItemProps,
    containerProps,
  };
}

/**
 * useFocusTrap - Trap focus within a container (for modals, dialogs).
 */
export function useFocusTrap(
  containerRef: RefObject<HTMLElement>,
  enabled: boolean = true
) {
  const previousFocusRef = useRef<Element | null>(null);

  useEffect(() => {
    if (!enabled) return;

    // Store previous focus
    previousFocusRef.current = document.activeElement;

    // Focus first focusable element
    const container = containerRef.current;
    if (container) {
      const focusableElements = container.querySelectorAll(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
      );
      const firstElement = focusableElements[0] as HTMLElement;
      firstElement?.focus();
    }

    return () => {
      // Restore previous focus
      (previousFocusRef.current as HTMLElement)?.focus();
    };
  }, [enabled, containerRef]);

  const handleKeyDown = useCallback((event: React.KeyboardEvent) => {
    if (event.key !== 'Tab' || !containerRef.current) return;

    const container = containerRef.current;
    const focusableElements = Array.from(
      container.querySelectorAll(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
      )
    ) as HTMLElement[];

    const firstElement = focusableElements[0];
    const lastElement = focusableElements[focusableElements.length - 1];

    if (event.shiftKey && document.activeElement === firstElement) {
      event.preventDefault();
      lastElement?.focus();
    } else if (!event.shiftKey && document.activeElement === lastElement) {
      event.preventDefault();
      firstElement?.focus();
    }
  }, [containerRef]);

  return { handleKeyDown };
}

/**
 * useFocusVisible - Track if focus should be visible (keyboard vs mouse).
 */
export function useFocusVisible() {
  const [isKeyboardUser, setIsKeyboardUser] = useState(false);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Tab') {
        setIsKeyboardUser(true);
      }
    };

    const handleMouseDown = () => {
      setIsKeyboardUser(false);
    };

    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('mousedown', handleMouseDown);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handleMouseDown);
    };
  }, []);

  return isKeyboardUser;
}

export default useKeyboardNavigation;
