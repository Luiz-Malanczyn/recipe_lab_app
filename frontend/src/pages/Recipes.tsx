import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import RecipeCard from '../components/RecipeCard'
import { categoriesApi, recipesApi } from '../lib/resources'
import type { Category, RecipeListItem } from '../lib/types'

export default function Recipes() {
  const [categories, setCategories] = useState<Category[]>([])
  const [categoryId, setCategoryId] = useState<number | null>(null)
  const [search, setSearch] = useState('')
  const [recipes, setRecipes] = useState<RecipeListItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    categoriesApi.list().then(setCategories)
  }, [])

  useEffect(() => {
    setLoading(true)
    const handle = setTimeout(() => {
      recipesApi
        .list({ category_id: categoryId ?? undefined, q: search || undefined })
        .then(setRecipes)
        .finally(() => setLoading(false))
    }, 250)
    return () => clearTimeout(handle)
  }, [categoryId, search])

  async function toggleFavorite(recipe: RecipeListItem) {
    if (recipe.is_favorited) {
      await recipesApi.unfavorite(recipe.id)
    } else {
      await recipesApi.favorite(recipe.id)
    }
    setRecipes((prev) => prev.map((r) => (r.id === recipe.id ? { ...r, is_favorited: !r.is_favorited } : r)))
  }

  return (
    <div>
      <div className="page-header">
        <h1>Receitas</h1>
        <Link className="btn" to="/receitas/nova">
          Nova receita
        </Link>
      </div>

      <div className="filter-bar">
        <input
          type="search"
          placeholder="Buscar por título..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <div className="category-pills">
        <button
          type="button"
          className={'category-pill' + (categoryId === null ? ' active' : '')}
          onClick={() => setCategoryId(null)}
        >
          Todas
        </button>
        {categories.map((category) => (
          <button
            key={category.id}
            type="button"
            className={'category-pill' + (categoryId === category.id ? ' active' : '')}
            onClick={() => setCategoryId(category.id)}
          >
            {category.name}
          </button>
        ))}
      </div>

      {!loading && recipes.length === 0 && (
        <p className="empty-hint">Nenhuma receita encontrada. Que tal cadastrar a primeira?</p>
      )}

      <div className="recipe-grid">
        {recipes.map((recipe) => (
          <RecipeCard key={recipe.id} recipe={recipe} onToggleFavorite={toggleFavorite} />
        ))}
      </div>
    </div>
  )
}
