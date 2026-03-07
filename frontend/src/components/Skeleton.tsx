import React from 'react';

interface SkeletonProps {
  className?: string;
  variant?: 'text' | 'circular' | 'rectangular' | 'rounded';
  width?: string | number;
  height?: string | number;
  animation?: 'pulse' | 'wave' | 'none';
}

/**
 * Skeleton - Loading placeholder component.
 * 
 * Provides visual feedback while content is loading.
 * Supports multiple variants and animations.
 * 
 * @example
 * ```tsx
 * // Text skeleton
 * <Skeleton variant="text" width={200} />
 * 
 * // Circular avatar skeleton
 * <Skeleton variant="circular" width={40} height={40} />
 * 
 * // Card skeleton
 * <Skeleton variant="rounded" width="100%" height={120} />
 * ```
 */
export const Skeleton: React.FC<SkeletonProps> = ({
  className = '',
  variant = 'text',
  width,
  height,
  animation = 'pulse',
}) => {
  const baseClasses = 'bg-gray-200 dark:bg-gray-700';
  
  const variantClasses = {
    text: 'rounded',
    circular: 'rounded-full',
    rectangular: 'rounded-none',
    rounded: 'rounded-lg',
  };

  const animationClasses = {
    pulse: 'animate-pulse',
    wave: 'animate-shimmer',
    none: '',
  };

  const style: React.CSSProperties = {
    width: typeof width === 'number' ? `${width}px` : width,
    height: typeof height === 'number' ? `${height}px` : height,
  };

  // Default heights for text variant
  if (variant === 'text' && !height) {
    style.height = '1em';
  }

  return (
    <div
      className={`${baseClasses} ${variantClasses[variant]} ${animationClasses[animation]} ${className}`}
      style={style}
      aria-hidden="true"
    />
  );
};

/**
 * AppCardSkeleton - Skeleton for app card loading state.
 */
export const AppCardSkeleton: React.FC = () => {
  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg shadow-md overflow-hidden animate-pulse">
      {/* Image placeholder */}
      <div className="h-32 bg-gray-200 dark:bg-gray-700" />
      
      <div className="p-4 space-y-3">
        {/* Title */}
        <Skeleton variant="text" width="70%" />
        
        {/* Description lines */}
        <Skeleton variant="text" width="100%" />
        <Skeleton variant="text" width="80%" />
        
        {/* Footer */}
        <div className="flex items-center justify-between pt-2">
          <Skeleton variant="text" width={60} />
          <Skeleton variant="rounded" width={80} height={32} />
        </div>
      </div>
    </div>
  );
};

/**
 * AppDetailSkeleton - Skeleton for app detail page.
 */
export const AppDetailSkeleton: React.FC = () => {
  return (
    <div className="space-y-6 animate-pulse">
      {/* Hero section */}
      <div className="bg-gray-200 dark:bg-gray-700 h-64 rounded-lg" />
      
      {/* Header */}
      <div className="flex items-start gap-4">
        <Skeleton variant="circular" width={80} height={80} />
        <div className="flex-1 space-y-2">
          <Skeleton variant="text" width={300} height={32} />
          <Skeleton variant="text" width={200} />
        </div>
      </div>
      
      {/* Content */}
      <div className="space-y-2">
        <Skeleton variant="text" width="100%" />
        <Skeleton variant="text" width="100%" />
        <Skeleton variant="text" width="90%" />
        <Skeleton variant="text" width="95%" />
      </div>
      
      {/* Screenshots */}
      <div className="grid grid-cols-3 gap-4">
        <Skeleton variant="rounded" height={150} />
        <Skeleton variant="rounded" height={150} />
        <Skeleton variant="rounded" height={150} />
      </div>
    </div>
  );
};

/**
 * CategorySkeleton - Skeleton for category list.
 */
export const CategorySkeleton: React.FC = () => {
  return (
    <div className="flex flex-wrap gap-2 animate-pulse">
      {Array.from({ length: 6 }).map((_, i) => (
        <Skeleton
          key={i}
          variant="rounded"
          width={100 + Math.random() * 50}
          height={32}
        />
      ))}
    </div>
  );
};

/**
 * SearchSkeleton - Skeleton for search results.
 */
export const SearchSkeleton: React.FC<{ count?: number }> = ({ count = 6 }) => {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {Array.from({ length: count }).map((_, i) => (
        <AppCardSkeleton key={i} />
      ))}
    </div>
  );
};

/**
 * TableSkeleton - Skeleton for data tables.
 */
export const TableSkeleton: React.FC<{ rows?: number; columns?: number }> = ({
  rows = 5,
  columns = 4,
}) => {
  return (
    <div className="w-full animate-pulse">
      {/* Header */}
      <div className="flex gap-4 pb-4 border-b border-gray-200 dark:border-gray-700">
        {Array.from({ length: columns }).map((_, i) => (
          <Skeleton
            key={i}
            variant="text"
            className="flex-1"
            height={24}
          />
        ))}
      </div>
      
      {/* Rows */}
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <div
          key={rowIndex}
          className="flex gap-4 py-4 border-b border-gray-100 dark:border-gray-800"
        >
          {Array.from({ length: columns }).map((_, colIndex) => (
            <Skeleton
              key={colIndex}
              variant="text"
              className="flex-1"
            />
          ))}
        </div>
      ))}
    </div>
  );
};

/**
 * PageSkeleton - Full page skeleton with header and content.
 */
export const PageSkeleton: React.FC = () => {
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 animate-pulse">
      {/* Header */}
      <div className="bg-white dark:bg-gray-800 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <Skeleton variant="text" width={150} height={32} />
          <div className="flex gap-4">
            <Skeleton variant="circular" width={40} height={40} />
          </div>
        </div>
      </div>
      
      {/* Content */}
      <div className="max-w-7xl mx-auto px-4 py-8">
        <SearchSkeleton count={9} />
      </div>
    </div>
  );
};

export default Skeleton;
