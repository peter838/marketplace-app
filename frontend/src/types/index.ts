export interface AppSummary {
  id: string
  name: string
  slug: string
  short_description: string
  developer_name: string
  category_name: string
  logo_url: string | null
  average_rating: number
  review_count: number
  install_count: number
  pricing_type: string
}

export interface AppDetail extends AppSummary {
  description: string | null
  website_url: string | null
  key_features: string[]
  screenshots: string[]
  demo_video_url: string | null
  pricing_details: Record<string, unknown> | null
  support_email: string | null
  documentation_url: string | null
  created_at: string
  updated_at: string
}

export interface AppListResponse {
  items: AppSummary[]
  total: number
  page: number
  per_page: number
  pages: number
}

export interface Category {
  id: string
  slug: string
  name: string
  description: string | null
  icon_url: string | null
  app_count: number
}

export interface CategoryList {
  items: Category[]
}

export type SortOption = 'newest' | 'top_rated' | 'most_installed'
