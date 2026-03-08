/**
 * React Query / TanStack Query Integration for App Marketplace
 */
import {
  useQuery,
  useMutation,
  useQueryClient,
  UseQueryOptions,
  UseMutationOptions,
  QueryKey,
  useInfiniteQuery,
} from '@tanstack/react-query'
import { useCallback } from 'react'

import { api } from '../utils/api'
import type { AppDetail, AppListResponse, CategoryList } from '../types'

export const queryKeys = {
  apps: {
    all: ['apps'] as const,
    lists: () => [...queryKeys.apps.all, 'list'] as const,
    list: (filters: AppListFilters) => [...queryKeys.apps.lists(), filters] as const,
    details: () => [...queryKeys.apps.all, 'detail'] as const,
    detail: (slug: string) => [...queryKeys.apps.details(), slug] as const,
    stats: (slug: string) => [...queryKeys.apps.all, 'stats', slug] as const,
  },
  categories: {
    all: ['categories'] as const,
    list: () => [...queryKeys.categories.all, 'list'] as const,
  },
  admin: {
    all: ['admin'] as const,
    apps: () => [...queryKeys.admin.all, 'apps'] as const,
    dashboard: () => [...queryKeys.admin.all, 'dashboard'] as const,
  },
  health: {
    all: ['health'] as const,
    status: () => [...queryKeys.health.all, 'status'] as const,
  },
} as const

interface AppListFilters {
  page?: number
  per_page?: number
  category?: string
  search?: string
  sort_by?: string
}

interface CreateAppInput {
  name: string
  slug: string
  description: string
  short_description?: string
  category: string
  icon_url?: string
  screenshots?: string[]
  website_url?: string
  documentation_url?: string
  support_url?: string
  privacy_policy_url?: string
  terms_url?: string
  version: string
  author_name: string
  author_email: string
  tags?: string[]
  config_schema?: Record<string, unknown>
}

interface UpdateAppInput extends Partial<CreateAppInput> {}

interface AppsPage {
  items: AppListResponse['items']
  nextPage: number | undefined
}

export function useApps(
  filters: AppListFilters = {},
  options?: Omit<UseQueryOptions<AppListResponse, Error, AppListResponse, QueryKey>, 'queryKey' | 'queryFn'>
) {
  return useQuery({
    queryKey: queryKeys.apps.list(filters),
    queryFn: () => api.marketplace.listApps(filters),
    staleTime: 1000 * 60,
    gcTime: 1000 * 60 * 5,
    refetchOnWindowFocus: false,
    ...options,
  })
}

export function useApp(
  slug: string,
  options?: Omit<UseQueryOptions<AppDetail, Error, AppDetail, QueryKey>, 'queryKey' | 'queryFn'>
) {
  return useQuery({
    queryKey: queryKeys.apps.detail(slug),
    queryFn: () => api.marketplace.getApp(slug),
    staleTime: 1000 * 60 * 2,
    gcTime: 1000 * 60 * 10,
    enabled: !!slug,
    ...options,
  })
}

export function useAppStats(
  slug: string,
  options?: Omit<UseQueryOptions<{ views: number; installs: number; rating: number }, Error, { views: number; installs: number; rating: number }, QueryKey>, 'queryKey' | 'queryFn'>
) {
  return useQuery({
    queryKey: queryKeys.apps.stats(slug),
    queryFn: () => api.marketplace.getAppStats(slug),
    staleTime: 1000 * 30,
    enabled: !!slug,
    ...options,
  })
}

export function useCategories(
  options?: Omit<UseQueryOptions<CategoryList, Error, CategoryList, QueryKey>, 'queryKey' | 'queryFn'>
) {
  return useQuery({
    queryKey: queryKeys.categories.list(),
    queryFn: () => api.marketplace.listCategories(),
    staleTime: 1000 * 60 * 60,
    gcTime: 1000 * 60 * 60 * 24,
    ...options,
  })
}

export function useAdminApps(
  options?: Omit<UseQueryOptions<AppListResponse, Error, AppListResponse, QueryKey>, 'queryKey' | 'queryFn'>
) {
  return useQuery({
    queryKey: queryKeys.admin.apps(),
    queryFn: () => api.admin.listApps(),
    staleTime: 0,
    ...options,
  })
}

export function useHealthCheck(
  options?: Omit<UseQueryOptions<{ status: string; timestamp: string }, Error, { status: string; timestamp: string }, QueryKey>, 'queryKey' | 'queryFn'>
) {
  return useQuery({
    queryKey: queryKeys.health.status(),
    queryFn: () => api.health.check(),
    staleTime: 1000 * 10,
    refetchInterval: 1000 * 30,
    retry: 3,
    ...options,
  })
}

export function useCreateApp(
  options?: Omit<UseMutationOptions<AppDetail, Error, CreateAppInput, unknown>, 'mutationFn'>
) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data) => api.admin.createApp(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.apps.all })
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.apps() })
    },
    ...options,
  })
}

export function useUpdateApp(
  options?: Omit<UseMutationOptions<AppDetail, Error, { slug: string; data: UpdateAppInput }, { previousApp: AppDetail | undefined }>, 'mutationFn'>
) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ slug, data }) => api.admin.updateApp(slug, data),
    onMutate: async ({ slug, data }) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.apps.detail(slug) })
      const previousApp = queryClient.getQueryData<AppDetail>(queryKeys.apps.detail(slug))
      if (previousApp) {
        queryClient.setQueryData(queryKeys.apps.detail(slug), { ...previousApp, ...data })
      }
      return { previousApp }
    },
    onError: (_err, { slug }, context) => {
      if (context?.previousApp) {
        queryClient.setQueryData(queryKeys.apps.detail(slug), context.previousApp)
      }
    },
    onSettled: (_, __, { slug }) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.apps.detail(slug) })
      queryClient.invalidateQueries({ queryKey: queryKeys.apps.all })
    },
    ...options,
  })
}

export function useDeleteApp(
  options?: Omit<UseMutationOptions<void, Error, string, unknown>, 'mutationFn'>
) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (slug) => api.admin.deleteApp(slug),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.apps.all })
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.apps() })
    },
    ...options,
  })
}

export function usePrefetchApp() {
  const queryClient = useQueryClient()
  return useCallback(
    (slug: string) => {
      queryClient.prefetchQuery({
        queryKey: queryKeys.apps.detail(slug),
        queryFn: () => api.marketplace.getApp(slug),
        staleTime: 1000 * 60 * 2,
      })
    },
    [queryClient]
  )
}

export function usePrefetchNextAppsPage(filters: AppListFilters = {}) {
  const queryClient = useQueryClient()
  const { data } = useApps(filters)
  return useCallback(
    () => {
      if (data && data.page < data.pages) {
        const nextPage = (filters.page || 1) + 1
        queryClient.prefetchQuery({
          queryKey: queryKeys.apps.list({ ...filters, page: nextPage }),
          queryFn: () => api.marketplace.listApps({ ...filters, page: nextPage }),
          staleTime: 1000 * 60,
        })
      }
    },
    [queryClient, data, filters]
  )
}

export function useInfiniteApps(
  baseFilters: Omit<AppListFilters, 'page'> = {},
  perPage: number = 20
) {
  return useInfiniteQuery({
    queryKey: [...queryKeys.apps.lists(), 'infinite', baseFilters],
    queryFn: async ({ pageParam = 1 }): Promise<AppsPage> => {
      const response = await api.marketplace.listApps({ ...baseFilters, page: pageParam, per_page: perPage })
      return { items: response.items, nextPage: response.page < response.pages ? pageParam + 1 : undefined }
    },
    getNextPageParam: (lastPage) => lastPage.nextPage,
    initialPageParam: 1,
    staleTime: 1000 * 60,
  })
}

export function useInvalidateQueries() {
  const queryClient = useQueryClient()
  const invalidateApps = useCallback(() => queryClient.invalidateQueries({ queryKey: queryKeys.apps.all }), [queryClient])
  const invalidateApp = useCallback((slug: string) => queryClient.invalidateQueries({ queryKey: queryKeys.apps.detail(slug) }), [queryClient])
  const invalidateCategories = useCallback(() => queryClient.invalidateQueries({ queryKey: queryKeys.categories.all }), [queryClient])
  const invalidateAll = useCallback(() => queryClient.invalidateQueries(), [queryClient])
  return { invalidateApps, invalidateApp, invalidateCategories, invalidateAll }
}
