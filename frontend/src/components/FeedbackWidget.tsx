/**
 * Feedback Widget Component
 * 
 * A floating feedback button that opens a modal for users to submit feedback.
 * Supports bug reports, feature requests, and general feedback with optional rating.
 */

import { useState, useCallback } from 'react'
import { MessageSquare, X, Send, Bug, Lightbulb, MessageCircle, Star, CheckCircle } from 'lucide-react'
import { api } from '../utils/api'

type FeedbackType = 'bug' | 'feature' | 'general'

interface FeedbackWidgetProps {
  /** Position of the floating button */
  position?: 'bottom-right' | 'bottom-left'
  /** Optional page identifier for context */
  pageUrl?: string
}

interface FeedbackFormData {
  type: FeedbackType
  content: string
  rating: number | null
}

const FEEDBACK_TYPES: { type: FeedbackType; label: string; icon: typeof Bug; color: string }[] = [
  { type: 'bug', label: 'Bug Report', icon: Bug, color: 'text-red-500' },
  { type: 'feature', label: 'Feature Request', icon: Lightbulb, color: 'text-amber-500' },
  { type: 'general', label: 'General Feedback', icon: MessageCircle, color: 'text-blue-500' },
]

/**
 * Feedback Widget - Floating button with feedback modal
 */
export function FeedbackWidget({ 
  position = 'bottom-right',
  pageUrl = typeof window !== 'undefined' ? window.location.href : '',
}: FeedbackWidgetProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isSubmitted, setIsSubmitted] = useState(false)
  const [formData, setFormData] = useState<FeedbackFormData>({
    type: 'general',
    content: '',
    rating: null,
  })
  const [error, setError] = useState<string | null>(null)

  const positionClasses = position === 'bottom-right' 
    ? 'right-4 md:right-6' 
    : 'left-4 md:left-6'

  const handleOpen = useCallback(() => {
    setIsOpen(true)
    setIsSubmitted(false)
    setError(null)
  }, [])

  const handleClose = useCallback(() => {
    setIsOpen(false)
    // Reset form after animation
    setTimeout(() => {
      setFormData({ type: 'general', content: '', rating: null })
      setIsSubmitted(false)
      setError(null)
    }, 300)
  }, [])

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault()
    
    if (!formData.content.trim() || formData.content.length < 10) {
      setError('Please provide at least 10 characters of feedback.')
      return
    }

    setIsSubmitting(true)
    setError(null)

    try {
      await api.post('/analytics/feedback', {
        feedback_type: formData.type,
        content: formData.content.trim(),
        rating: formData.rating,
        page_url: pageUrl,
      })

      setIsSubmitted(true)
      
      // Auto-close after success
      setTimeout(() => {
        handleClose()
      }, 3000)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit feedback. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }, [formData, pageUrl, handleClose])

  const handleRatingClick = useCallback((rating: number) => {
    setFormData(prev => ({ ...prev, rating }))
  }, [])

  return (
    <>
      {/* Floating Button */}
      <button
        onClick={handleOpen}
        className={`fixed bottom-4 md:bottom-6 ${positionClasses} z-40 
          w-14 h-14 rounded-full bg-primary-600 text-white 
          shadow-lg hover:bg-primary-700 hover:shadow-xl
          transition-all duration-300 ease-out
          flex items-center justify-center
          hover:scale-110 active:scale-95
          focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-2`}
        aria-label="Give feedback"
      >
        <MessageSquare className="w-6 h-6" />
      </button>

      {/* Modal Overlay */}
      {isOpen && (
        <div 
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          onClick={(e) => e.target === e.currentTarget && handleClose()}
        >
          {/* Backdrop */}
          <div className="absolute inset-0 bg-black/50 backdrop-blur-sm animate-fade-in" />

          {/* Modal */}
          <div className="relative w-full max-w-md bg-white rounded-2xl shadow-2xl 
            animate-slide-up overflow-hidden"
          >
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
              <h3 className="text-lg font-semibold text-gray-900">
                Send Feedback
              </h3>
              <button
                onClick={handleClose}
                className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 
                  rounded-lg transition-colors"
                aria-label="Close"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Content */}
            <div className="p-6">
              {isSubmitted ? (
                /* Success State */
                <div className="text-center py-8 animate-fade-in">
                  <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-green-100 
                    flex items-center justify-center">
                    <CheckCircle className="w-8 h-8 text-green-600" />
                  </div>
                  <h4 className="text-xl font-semibold text-gray-900 mb-2">
                    Thank You!
                  </h4>
                  <p className="text-gray-600">
                    Your feedback helps us improve the marketplace.
                  </p>
                </div>
              ) : (
                /* Form */
                <form onSubmit={handleSubmit} className="space-y-5">
                  {/* Feedback Type */}
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-gray-700">
                      Feedback Type
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      {FEEDBACK_TYPES.map(({ type, label, icon: Icon, color }) => (
                        <button
                          key={type}
                          type="button"
                          onClick={() => setFormData(prev => ({ ...prev, type }))}
                          className={`flex flex-col items-center gap-2 p-3 rounded-xl 
                            border-2 transition-all duration-200
                            ${formData.type === type 
                              ? 'border-primary-500 bg-primary-50' 
                              : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'
                            }`}
                        >
                          <Icon className={`w-5 h-5 ${color}`} />
                          <span className="text-xs font-medium text-gray-700">
                            {label}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Rating */}
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-gray-700">
                      How would you rate your experience? (Optional)
                    </label>
                    <div className="flex items-center gap-1">
                      {[1, 2, 3, 4, 5].map((star) => (
                        <button
                          key={star}
                          type="button"
                          onClick={() => handleRatingClick(star)}
                          className="p-1 transition-transform hover:scale-110"
                        >
                          <Star
                            className={`w-7 h-7 transition-colors ${
                              formData.rating && star <= formData.rating
                                ? 'text-yellow-400 fill-yellow-400'
                                : 'text-gray-300 hover:text-gray-400'
                            }`}
                          />
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Content */}
                  <div className="space-y-2">
                    <label htmlFor="feedback-content" className="text-sm font-medium text-gray-700">
                      Your Feedback
                    </label>
                    <textarea
                      id="feedback-content"
                      value={formData.content}
                      onChange={(e) => setFormData(prev => ({ 
                        ...prev, 
                        content: e.target.value 
                      }))}
                      placeholder="Tell us what you think..."
                      rows={4}
                      className="w-full px-4 py-3 rounded-xl border border-gray-200 
                        focus:border-primary-500 focus:ring-2 focus:ring-primary-200
                        resize-none transition-all"
                      maxLength={5000}
                    />
                    <div className="flex justify-between text-xs text-gray-500">
                      <span>{formData.content.length} / 5000</span>
                      <span>Minimum 10 characters</span>
                    </div>
                  </div>

                  {/* Error */}
                  {error && (
                    <div className="p-3 rounded-lg bg-red-50 text-red-700 text-sm">
                      {error}
                    </div>
                  )}

                  {/* Submit Button */}
                  <button
                    type="submit"
                    disabled={isSubmitting || formData.content.length < 10}
                    className="w-full flex items-center justify-center gap-2 
                      px-6 py-3 bg-primary-600 text-white font-medium rounded-xl
                      hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed
                      transition-all active:scale-[0.98]"
                  >
                    {isSubmitting ? (
                      <>
                        <div className="w-5 h-5 border-2 border-white/30 border-t-white 
                          rounded-full animate-spin" />
                        <span>Sending...</span>
                      </>
                    ) : (
                      <>
                        <Send className="w-5 h-5" />
                        <span>Send Feedback</span>
                      </>
                    )}
                  </button>
                </form>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  )
}

/**
 * Inline Feedback Component - For embedding in pages
 */
export function InlineFeedback({ 
  pageUrl,
  className = '',
}: { 
  pageUrl?: string
  className?: string 
}) {
  const [isSubmitted, setIsSubmitted] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [content, setContent] = useState('')
  const [rating, setRating] = useState<number | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!content.trim() || content.length < 10) return

    setIsSubmitting(true)
    try {
      await api.post('/analytics/feedback', {
        feedback_type: 'general',
        content: content.trim(),
        rating,
        page_url: pageUrl,
      })
      setIsSubmitted(true)
    } catch (error) {
      console.error('Failed to submit feedback:', error)
    } finally {
      setIsSubmitting(false)
    }
  }

  if (isSubmitted) {
    return (
      <div className={`p-6 bg-green-50 rounded-xl text-center ${className}`}>
        <CheckCircle className="w-10 h-10 mx-auto mb-2 text-green-600" />
        <p className="text-green-800 font-medium">Thank you for your feedback!</p>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className={`space-y-4 ${className}`}>
      <h4 className="font-semibold text-gray-900">Was this helpful?</h4>
      
      <div className="flex items-center gap-1">
        {[1, 2, 3, 4, 5].map((star) => (
          <button
            key={star}
            type="button"
            onClick={() => setRating(star)}
            className="p-1"
          >
            <Star
              className={`w-6 h-6 transition-colors ${
                rating && star <= rating
                  ? 'text-yellow-400 fill-yellow-400'
                  : 'text-gray-300'
              }`}
            />
          </button>
        ))}
      </div>

      <textarea
        value={content}
        onChange={(e) => setContent(e.target.value)}
        placeholder="Tell us more (optional)..."
        rows={3}
        className="w-full px-4 py-3 rounded-lg border border-gray-200 
          focus:border-primary-500 focus:ring-2 focus:ring-primary-200
          resize-none"
        maxLength={1000}
      />

      <button
        type="submit"
        disabled={isSubmitting || content.length < 10}
        className="px-6 py-2 bg-primary-600 text-white font-medium rounded-lg
          hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed
          transition-colors"
      >
        {isSubmitting ? 'Sending...' : 'Send Feedback'}
      </button>
    </form>
  )
}

export default FeedbackWidget
