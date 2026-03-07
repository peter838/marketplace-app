import React, { useRef, useEffect, useState, useCallback, useMemo } from 'react';

interface VirtualListProps<T> {
  items: T[];
  renderItem: (item: T, index: number) => React.ReactNode;
  itemHeight: number;
  containerHeight: number;
  overscan?: number;
  className?: string;
  onEndReached?: () => void;
  endReachedThreshold?: number;
}

interface VirtualItem<T> {
  item: T;
  index: number;
  style: React.CSSProperties;
}

/**
 * VirtualList - A high-performance virtual scrolling list component.
 * 
 * Only renders visible items + overscan, dramatically improving performance
 * for large lists (1000+ items).
 * 
 * @example
 * ```tsx
 * <VirtualList
 *   items={apps}
 *   itemHeight={200}
 *   containerHeight={600}
 *   renderItem={(app) => <AppCard app={app} />}
 *   onEndReached={() => loadMoreApps()}
 * />
 * ```
 */
export function VirtualList<T>({
  items,
  renderItem,
  itemHeight,
  containerHeight,
  overscan = 5,
  className = '',
  onEndReached,
  endReachedThreshold = 200,
}: VirtualListProps<T>) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [isScrolling, setIsScrolling] = useState(false);
  const scrollTimeoutRef = useRef<NodeJS.Timeout>();

  // Calculate total height
  const totalHeight = useMemo(() => items.length * itemHeight, [items.length, itemHeight]);

  // Calculate visible range
  const { startIndex, endIndex, virtualItems } = useMemo(() => {
    const start = Math.max(0, Math.floor(scrollTop / itemHeight) - overscan);
    const end = Math.min(
      items.length,
      Math.ceil((scrollTop + containerHeight) / itemHeight) + overscan
    );

    const virtualItems: VirtualItem<T>[] = [];
    for (let i = start; i < end; i++) {
      virtualItems.push({
        item: items[i],
        index: i,
        style: {
          position: 'absolute',
          top: i * itemHeight,
          left: 0,
          right: 0,
          height: itemHeight,
        },
      });
    }

    return { startIndex: start, endIndex: end, virtualItems };
  }, [scrollTop, items, itemHeight, containerHeight, overscan]);

  // Handle scroll with RAF for smooth performance
  const handleScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    const newScrollTop = e.currentTarget.scrollTop;
    setScrollTop(newScrollTop);
    setIsScrolling(true);

    // Clear existing timeout
    if (scrollTimeoutRef.current) {
      clearTimeout(scrollTimeoutRef.current);
    }

    // Set scrolling to false after scroll ends
    scrollTimeoutRef.current = setTimeout(() => {
      setIsScrolling(false);
    }, 150);

    // Check if end is reached
    if (onEndReached) {
      const distanceToEnd = totalHeight - (newScrollTop + containerHeight);
      if (distanceToEnd < endReachedThreshold) {
        onEndReached();
      }
    }
  }, [totalHeight, containerHeight, endReachedThreshold, onEndReached]);

  // Cleanup timeout on unmount
  useEffect(() => {
    return () => {
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
    };
  }, []);

  return (
    <div
      ref={containerRef}
      className={`overflow-auto ${className}`}
      style={{ height: containerHeight }}
      onScroll={handleScroll}
      role="list"
      aria-label="Virtual list"
    >
      <div style={{ height: totalHeight, position: 'relative' }}>
        {virtualItems.map(({ item, index, style }) => (
          <div
            key={index}
            style={style}
            role="listitem"
            className={isScrolling ? 'pointer-events-none' : ''}
          >
            {renderItem(item, index)}
          </div>
        ))}
      </div>
    </div>
  );
}

// Hook for using virtual list with dynamic item heights
interface UseVirtualListOptions {
  itemCount: number;
  estimateItemHeight: (index: number) => number;
  containerHeight: number;
  overscan?: number;
}

interface UseVirtualListResult {
  virtualItems: { index: number; style: React.CSSProperties }[];
  totalHeight: number;
  containerRef: React.RefObject<HTMLDivElement>;
  scrollToIndex: (index: number) => void;
}

export function useVirtualList({
  itemCount,
  estimateItemHeight,
  containerHeight,
  overscan = 5,
}: UseVirtualListOptions): UseVirtualListResult {
  const containerRef = useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [measuredHeights, setMeasuredHeights] = useState<Map<number, number>>(new Map());

  // Calculate cumulative heights
  const { totalHeight, itemPositions } = useMemo(() => {
    let total = 0;
    const positions: number[] = [];
    
    for (let i = 0; i < itemCount; i++) {
      positions.push(total);
      const height = measuredHeights.get(i) ?? estimateItemHeight(i);
      total += height;
    }
    
    return { totalHeight: total, itemPositions: positions };
  }, [itemCount, estimateItemHeight, measuredHeights]);

  // Calculate visible range
  const virtualItems = useMemo(() => {
    const start = Math.max(0, 
      itemPositions.findIndex(pos => pos >= scrollTop) - overscan
    );
    const end = Math.min(
      itemCount,
      itemPositions.findIndex(pos => pos > scrollTop + containerHeight) + overscan
    );

    return Array.from({ length: end - start }, (_, i) => ({
      index: start + i,
      style: {
        position: 'absolute',
        top: itemPositions[start + i],
        left: 0,
        right: 0,
      },
    }));
  }, [scrollTop, itemPositions, containerHeight, overscan, itemCount]);

  // Scroll to specific index
  const scrollToIndex = useCallback((index: number) => {
    if (containerRef.current && itemPositions[index] !== undefined) {
      containerRef.current.scrollTop = itemPositions[index];
    }
  }, [itemPositions]);

  // Handle scroll
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const handleScroll = () => {
      setScrollTop(container.scrollTop);
    };

    container.addEventListener('scroll', handleScroll);
    return () => container.removeEventListener('scroll', handleScroll);
  }, []);

  return {
    virtualItems,
    totalHeight,
    containerRef,
    scrollToIndex,
  };
}

export default VirtualList;
