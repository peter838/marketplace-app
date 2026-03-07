import React, { useState, useEffect } from 'react';
import { Wifi, WifiOff, RefreshCw } from 'lucide-react';
import { useNetworkStatus, useNetworkTransition } from '../hooks/useNetworkStatus';

interface NetworkStatusProps {
  showWhenOnline?: boolean;
}

/**
 * Network status indicator component
 * Shows offline banner and handles reconnection
 */
export const NetworkStatus: React.FC<NetworkStatusProps> = ({ 
  showWhenOnline = false 
}) => {
  const { online, effectiveType } = useNetworkStatus();
  const [showReconnected, setShowReconnected] = useState(false);

  useNetworkTransition(
    () => {
      setShowReconnected(true);
      setTimeout(() => setShowReconnected(false), 3000);
    },
    undefined
  );

  if (!showWhenOnline && online && !showReconnected) {
    return null;
  }

  return (
    <div
      className={`fixed bottom-4 left-1/2 transform -translate-x-1/2 z-50 px-4 py-2 rounded-full shadow-lg transition-all duration-300 ${
        online
          ? showReconnected
            ? 'bg-green-500 text-white'
            : 'bg-gray-100 text-gray-600'
          : 'bg-red-500 text-white'
      }`}
    >
      <div className="flex items-center gap-2">
        {online ? (
          <>
            <Wifi className="w-4 h-4" />
            <span className="text-sm font-medium">
              {showReconnected 
                ? 'Back online' 
                : effectiveType 
                  ? `Connected (${effectiveType})` 
                  : 'Connected'
              }
            </span>
          </>
        ) : (
          <>
            <WifiOff className="w-4 h-4" />
            <span className="text-sm font-medium">No internet connection</span>
          </>
        )}
      </div>
    </div>
  );
};

/**
 * Offline fallback component for error boundaries
 */
export const OfflineFallback: React.FC = () => {
  const [retrying, setRetrying] = useState(false);

  const handleRetry = () => {
    setRetrying(true);
    window.location.reload();
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <div className="bg-white rounded-xl shadow-lg p-8 max-w-md w-full text-center">
        <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
          <WifiOff className="w-8 h-8 text-red-500" />
        </div>
        <h2 className="text-xl font-bold text-gray-900 mb-2">
          You're Offline
        </h2>
        <p className="text-gray-600 mb-6">
          Please check your internet connection and try again.
        </p>
        <button
          onClick={handleRetry}
          disabled={retrying}
          className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
        >
          <RefreshCw className={`w-4 h-4 ${retrying ? 'animate-spin' : ''}`} />
          {retrying ? 'Retrying...' : 'Try Again'}
        </button>
      </div>
    </div>
  );
};

/**
 * Smart image component that handles offline state
 */
interface SmartImageProps extends React.ImgHTMLAttributes<HTMLImageElement> {
  fallbackSrc?: string;
  placeholder?: React.ReactNode;
}

export const SmartImage: React.FC<SmartImageProps> = ({
  src,
  fallbackSrc,
  placeholder,
  alt,
  ...props
}) => {
  const { online } = useNetworkStatus();
  const [error, setError] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    setError(false);
    setLoaded(false);
  }, [src]);

  const handleError = () => {
    if (!online && fallbackSrc) {
      setError(true);
    }
  };

  const imageSrc = error && fallbackSrc ? fallbackSrc : src;

  return (
    <div className="relative">
      {!loaded && placeholder && (
        <div className="absolute inset-0">{placeholder}</div>
      )}
      <img
        {...props}
        src={imageSrc}
        alt={alt}
        onLoad={() => setLoaded(true)}
        onError={handleError}
        style={{
          ...props.style,
          opacity: loaded ? 1 : 0,
          transition: 'opacity 0.3s',
        }}
      />
    </div>
  );
};
