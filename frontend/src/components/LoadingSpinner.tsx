import { Loader2 } from 'lucide-react'

interface Props {
  size?: 'sm' | 'md' | 'lg'
  text?: string
  fullPage?: boolean
}

const sizeClasses = {
  sm: 'w-4 h-4',
  md: 'w-8 h-8',
  lg: 'w-12 h-12'
}

export default function LoadingSpinner({ size = 'md', text, fullPage = false }: Props) {
  const spinner = (
    <div className={`flex flex-col items-center justify-center gap-3 ${fullPage ? 'min-h-[50vh]' : ''}`}>
      <Loader2 className={`${sizeClasses[size]} text-primary-600 animate-spin`} />
      {text && (
        <span className="text-sm text-gray-600">{text}</span>
      )}
    </div>
  )

  if (fullPage) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        {spinner}
      </div>
    )
  }

  return spinner
}
