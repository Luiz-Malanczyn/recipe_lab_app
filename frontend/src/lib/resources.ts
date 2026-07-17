import { api } from './api'
import type {
  Category,
  Comment,
  Household,
  HistoryEntry,
  RecipeDetail,
  RecipeInput,
  RecipeListItem,
} from './types'

export const householdApi = {
  me: () => api.get<Household>('/household/me').then((r) => r.data),
  rename: (name: string) => api.patch<Household>('/household/me', { name }).then((r) => r.data),
  regenerateInvite: () => api.post<Household>('/household/me/regenerate-invite').then((r) => r.data),
  join: (inviteCode: string) => api.post<Household>('/household/join', { invite_code: inviteCode }).then((r) => r.data),
}

export const categoriesApi = {
  list: () => api.get<Category[]>('/categories').then((r) => r.data),
}

export const recipesApi = {
  list: (params?: { category_id?: number; q?: string; favorited?: boolean; mine?: boolean }) =>
    api.get<RecipeListItem[]>('/recipes', { params }).then((r) => r.data),
  get: (id: number) => api.get<RecipeDetail>(`/recipes/${id}`).then((r) => r.data),
  create: (payload: RecipeInput) => api.post<RecipeDetail>('/recipes', payload).then((r) => r.data),
  update: (id: number, payload: RecipeInput) => api.put<RecipeDetail>(`/recipes/${id}`, payload).then((r) => r.data),
  remove: (id: number) => api.delete(`/recipes/${id}`),
  rate: (id: number, score: number) =>
    api.post<{ score: number; avg_rating: number; ratings_count: number }>(`/recipes/${id}/rate`, { score }).then((r) => r.data),
  favorite: (id: number) => api.post(`/recipes/${id}/favorite`),
  unfavorite: (id: number) => api.delete(`/recipes/${id}/favorite`),
  markCooked: (id: number) => api.post(`/recipes/${id}/cook`),
  comments: (id: number) => api.get<Comment[]>(`/recipes/${id}/comments`).then((r) => r.data),
  addComment: (id: number, body: string) => api.post<Comment>(`/recipes/${id}/comments`, { body }).then((r) => r.data),
  removeComment: (recipeId: number, commentId: number) => api.delete(`/recipes/${recipeId}/comments/${commentId}`),
}

export const meApi = {
  favorites: () => api.get<RecipeListItem[]>('/me/favorites').then((r) => r.data),
  history: () => api.get<HistoryEntry[]>('/me/history').then((r) => r.data),
}
