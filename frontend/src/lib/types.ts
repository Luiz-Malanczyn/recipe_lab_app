export type HouseholdMember = {
  id: number
  name: string
  email: string
}

export type Household = {
  id: number
  name: string
  invite_code: string
  members: HouseholdMember[]
}

export type Category = {
  id: number
  name: string
  position: number
}

export const DIFFICULTIES = [
  { value: 'facil', label: 'Fácil' },
  { value: 'media', label: 'Média' },
  { value: 'dificil', label: 'Difícil' },
] as const

export type Difficulty = (typeof DIFFICULTIES)[number]['value']

export type Ingredient = {
  id: number
  position: number
  amount: string | null
  name: string
}

export type Step = {
  id: number
  position: number
  description: string
}

export type RecipeListItem = {
  id: number
  title: string
  category_id: number
  category_name: string
  difficulty: Difficulty
  prep_time_minutes: number | null
  servings: number | null
  created_by_id: number
  created_by_name: string
  created_at: string
  avg_rating: number | null
  ratings_count: number
  is_favorited: boolean
  source_url: string | null
}

export type RecipeDetail = RecipeListItem & {
  description: string | null
  my_rating: number | null
  ingredients: Ingredient[]
  steps: Step[]
}

export type RecipeInput = {
  title: string
  description?: string | null
  category_id: number
  difficulty: Difficulty
  prep_time_minutes?: number | null
  servings?: number | null
  ingredients: { amount?: string | null; name: string }[]
  steps: { description: string }[]
}

export type Comment = {
  id: number
  user_id: number
  user_name: string
  body: string
  created_at: string
}

export type HistoryEntry = {
  id: number
  recipe_id: number
  recipe_title: string
  used_at: string
}
