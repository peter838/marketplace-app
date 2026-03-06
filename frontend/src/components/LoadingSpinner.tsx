/**
 * Loading Spinner Component
 * 
 * Accessible, animated loading indicator with multiple sizes.
 */
import { clsx } from 'clsx';

interface LoadingSpinnerProps {
  /** Spinner size variant */
  size?: 'sm' | 'md' | 'lg' | 'xl';
  /** Optional text label */
  label?: string;
  /** Custom class names */
  className?: string;
  /** Full screen overlay mode */
  fullScreen?: boolean;
}

const sizeClasses = {
  sm: 'w-4 h-4 border-2',
  md: 'w-6 h-6 border-2',
  lg: 'w-8 h-8 border-3',
  xl: 'w-12 h-12 border-4',
};

/**
 * Accessible loading spinner with animation
 */
export function LoadingSpinner({
  size = 'md',
  label,
  className,
  fullScreen = false,
}: LoadingSpinnerProps) {
  const spinner = (
    <div
      role="status"
      aria-label={label || 'Loading'}
      className={clsx(
        'inline-block rounded-full border-blue-600 border-t-transparent animate-spin',
        sizeClasses[size],
        className
      )}
    >
      <span className="sr-only">{label || 'Loading...'}</span>
    </div>
  );

  if (fullScreen) {
    return (
      <div className="fixed inset-0 bg-white/80 backdrop-blur-sm flex items-center justify-center z-50">
        <div className="text-center">
          {spinner}
          {label && (
            <p className="mt-4 text-gray-600 font-medium">{label}</p>
          )}
        </div>
      </div>
    );
  }

  if (label) {
    return (
      <div className="flex items-center gap-3">
        {spinner}
        <span className="text-gray-600">{label}</span>
      </div>
    );
  }

  return spinner;
}

/**
 * Skeleton loader for content placeholders
 */
export function Skeleton({
  className,
  count = 1,
}: {
  className?: string;
  count?: number;
}) {
  return (
    <>
      {Array.from({ length: count }).map((_, i) => (
        <div
          key={i}
          className={clsx(
            'animate-pulse bg-gray-200 rounded',
            className
          )}
        />
      ))}
    </>
  );
}

/**
 * Card skeleton for list loading states
 */
export function CardSkeleton({ count = 3 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
          <div className="flex items-start gap-4">
            <Skeleton className="w-16 h-16 rounded-lg flex-shrink-0" />
            <div className="flex-1 min-w-0">
              <Skeleton className="h-5 w-3/4 mb-2" />
              <Skeleton className="h-4 w-full mb-2" />
              <Skeleton className="h-4 w-2/3" />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between">
            <Skeleton className="h-4 w-20" />
            <Skeleton className="h-8 w-24 rounded-lg" />
          </div>
        </div>
      ))}
    </div>
  );
}
