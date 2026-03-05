import { useState, useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Save, Loader2 } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import type { AppDetail } from '../../types'

interface AppFormData {
  name: string
  slug: string
  short_description: string
  description: string
  category_name: string
  developer_name: string
  logo_url: string
  screenshots: string[]
  documentation_url: string
  is_published: boolean
}

const initialFormData: AppFormData = {
  name: '',
  slug: '',
  short_description: '',
  description: '',
  category_name: 'Procurement',
  developer_name: 'SourceSage',
  logo_url: '',
  screenshots: [''],
  documentation_url: '',
  is_published: true
}

export default function AppForm() {
  const { slug } = useParams<{ slug?: string }>()
  const navigate = useNavigate()
  const { token } = useAuth()
  const isEditing = !!slug

  const [formData, setFormData] = useState<AppFormData>(initialFormData)
  const [loading, setLoading] = useState(isEditing)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (isEditing && slug) {
      fetchApp(slug)
    }
  }, [isEditing, slug])

  const fetchApp = async (appSlug: string) => {
    try {
      const response = await fetch(`/marketplace/apps/${appSlug}`)
      if (!response.ok) throw new Error('Failed to fetch app')
      const data: AppDetail = await response.json()
      setFormData({
        name: data.name,
        slug: data.slug,
        short_description: data.short_description || '',
        description: data.description || '',
        category_name: data.category_name,
        developer_name: data.developer_name,
        logo_url: data.logo_url || '',
        screenshots: data.screenshots?.length ? data.screenshots : [''],
        documentation_url: data.documentation_url || '',
        is_published: true  // Default since AppDetail doesn't have this field
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch app')
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError('')

    try {
      const url = isEditing ? `/admin/apps/${slug}` : '/admin/apps'
      const method = isEditing ? 'PUT' : 'POST'

      const response = await fetch(url, {
        method,
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          ...formData,
          screenshots: formData.screenshots.filter(s => s.trim() !== '')
        })
      })

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}))
        throw new Error(errorData.detail || `Failed to ${isEditing ? 'update' : 'create'} app`)
      }

      navigate('/admin')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred')
    } finally {
      setSaving(false)
    }
  }

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value, type } = e.target
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? (e.target as HTMLInputElement).checked : value
    }))
  }

  const handleScreenshotChange = (index: number, value: string) => {
    setFormData(prev => {
      const newScreenshots = [...prev.screenshots]
      newScreenshots[index] = value
      return { ...prev, screenshots: newScreenshots }
    })
  }

  const addScreenshot = () => {
    setFormData(prev => ({
      ...prev,
      screenshots: [...prev.screenshots, '']
    }))
  }

  const removeScreenshot = (index: number) => {
    setFormData(prev => ({
      ...prev,
      screenshots: prev.screenshots.filter((_, i) => i !== index)
    }))
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto">
      <div className="mb-6">
        <button
          onClick={() => navigate('/admin')}
          className="flex items-center text-gray-600 hover:text-gray-900"
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Dashboard
        </button>
      </div>

      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h1 className="text-2xl font-bold text-gray-900">
            {isEditing ? 'Edit App' : 'Create New App'}
          </h1>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-6">
          {error && (
            <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-red-700">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                App Name *
              </label>
              <input
                type="text"
                name="name"
                value={formData.name}
                onChange={handleChange}
                required
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                placeholder="e.g., Kumpulan"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Slug *
              </label>
              <input
                type="text"
                name="slug"
                value={formData.slug}
                onChange={handleChange}
                required
                pattern="[a-z0-9-]+"
                disabled={isEditing}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 disabled:bg-gray-100"
                placeholder="e.g., kumpulan"
              />
              <p className="mt-1 text-sm text-gray-500">
                URL-friendly identifier (lowercase letters, numbers, hyphens only)
              </p>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Short Description *
            </label>
            <input
              type="text"
              name="short_description"
              value={formData.short_description}
              onChange={handleChange}
              required
              maxLength={200}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              placeholder="Brief description for app cards (max 200 chars)"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Full Description
            </label>
            <textarea
              name="description"
              value={formData.description}
              onChange={handleChange}
              rows={6}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              placeholder="Detailed description (supports Markdown)"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Category *
              </label>
              <select
                name="category_name"
                value={formData.category_name}
                onChange={handleChange}
                required
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="Procurement">Procurement</option>
                <option value="Analytics">Analytics</option>
                <option value="Finance">Finance</option>
                <option value="Logistics">Logistics</option>
                <option value="Productivity">Productivity</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Developer Name *
              </label>
              <input
                type="text"
                name="developer_name"
                value={formData.developer_name}
                onChange={handleChange}
                required
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                placeholder="e.g., SourceSage"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Logo URL
            </label>
            <input
              type="url"
              name="logo_url"
              value={formData.logo_url}
              onChange={handleChange}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              placeholder="https://example.com/logo.png"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Screenshots
            </label>
            <div className="space-y-3">
              {formData.screenshots.map((screenshot, index) => (
                <div key={index} className="flex gap-2">
                  <input
                    type="url"
                    value={screenshot}
                    onChange={(e) => handleScreenshotChange(index, e.target.value)}
                    className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="https://example.com/screenshot.png"
                  />
                  {formData.screenshots.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeScreenshot(index)}
                      className="px-3 py-2 text-red-600 hover:bg-red-50 rounded-lg"
                    >
                      Remove
                    </button>
                  )}
                </div>
              ))}
              <button
                type="button"
                onClick={addScreenshot}
                className="text-sm text-blue-600 hover:text-blue-700"
              >
                + Add Screenshot
              </button>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Documentation URL
            </label>
            <input
              type="url"
              name="documentation_url"
              value={formData.documentation_url}
              onChange={handleChange}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              placeholder="https://docs.example.com"
            />
          </div>

          <div className="flex items-center">
            <input
              type="checkbox"
              name="is_published"
              id="is_published"
              checked={formData.is_published}
              onChange={(e) => setFormData(prev => ({ ...prev, is_published: e.target.checked }))}
              className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
            />
            <label htmlFor="is_published" className="ml-2 text-sm font-medium text-gray-700">
              Published (visible in marketplace)
            </label>
          </div>

          <div className="flex justify-end gap-4 pt-4 border-t border-gray-200">
            <button
              type="button"
              onClick={() => navigate('/admin')}
              className="px-6 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex items-center px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              <Save className="w-4 h-4 mr-2" />
              {isEditing ? 'Update App' : 'Create App'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
