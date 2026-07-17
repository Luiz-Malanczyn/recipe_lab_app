import { Link } from 'react-router-dom'
import type { RecipeListItem } from '../lib/types'
import { DIFFICULTIES } from '../lib/types'

type Props = {
  recipe: RecipeListItem
  onToggleFavorite: (recipe: RecipeListItem) => void
}

export default function RecipeCard({ recipe, onToggleFavorite }: Props) {
  const difficultyLabel = DIFFICULTIES.find((d) => d.value === recipe.difficulty)?.label ?? recipe.difficulty

  return (
    <div className="recipe-card" style={{ position: 'relative' }}>
      <button
        type="button"
        className={'recipe-card-fav' + (recipe.is_favorited ? ' active' : '')}
        onClick={(e) => {
          e.preventDefault()
          onToggleFavorite(recipe)
        }}
        aria-label={recipe.is_favorited ? 'Remover dos favoritos' : 'Adicionar aos favoritos'}
      >
        {recipe.is_favorited ? '♥' : '♡'}
      </button>
      <Link to={`/receitas/${recipe.id}`} style={{ textDecoration: 'none', color: 'inherit' }}>
        <h3 className="recipe-card-title">{recipe.title}</h3>
        <div className="recipe-card-meta">
          <span className={`badge-difficulty ${recipe.difficulty}`}>{difficultyLabel}</span>
          <span>{recipe.category_name}</span>
          {recipe.prep_time_minutes != null && <span>{recipe.prep_time_minutes} min</span>}
          {recipe.avg_rating != null && (
            <span className="rating-summary">★ {recipe.avg_rating} ({recipe.ratings_count})</span>
          )}
        </div>
      </Link>
    </div>
  )
}
