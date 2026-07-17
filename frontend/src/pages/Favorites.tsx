import { useEffect, useState } from 'react'
import RecipeCard from '../components/RecipeCard'
import { meApi, recipesApi } from '../lib/resources'
import type { RecipeListItem } from '../lib/types'

export default function Favorites() {
  const [recipes, setRecipes] = useState<RecipeListItem[]>([])

  useEffect(() => {
    meApi.favorites().then(setRecipes)
  }, [])

  async function toggleFavorite(recipe: RecipeListItem) {
    await recipesApi.unfavorite(recipe.id)
    setRecipes((prev) => prev.filter((r) => r.id !== recipe.id))
  }

  return (
    <div>
      <div className="page-header">
        <h1>Favoritas</h1>
      </div>

      {recipes.length === 0 && <p className="empty-hint">Você ainda não favoritou nenhuma receita.</p>}

      <div className="recipe-grid">
        {recipes.map((recipe) => (
          <RecipeCard key={recipe.id} recipe={recipe} onToggleFavorite={toggleFavorite} />
        ))}
      </div>
    </div>
  )
}
