import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import StarRating from '../components/StarRating'
import { useAuth } from '../context/AuthContext'
import { recipesApi } from '../lib/resources'
import { DIFFICULTIES, type Comment, type RecipeDetail as RecipeDetailType } from '../lib/types'

export default function RecipeDetail() {
  const { id } = useParams()
  const recipeId = Number(id)
  const navigate = useNavigate()
  const { user } = useAuth()

  const [recipe, setRecipe] = useState<RecipeDetailType | null>(null)
  const [comments, setComments] = useState<Comment[]>([])
  const [commentBody, setCommentBody] = useState('')
  const [cookedMessage, setCookedMessage] = useState<string | null>(null)

  function reload() {
    recipesApi.get(recipeId).then(setRecipe)
    recipesApi.comments(recipeId).then(setComments)
  }

  useEffect(reload, [recipeId])

  async function handleRate(score: number) {
    const summary = await recipesApi.rate(recipeId, score)
    setRecipe((prev) => (prev ? { ...prev, my_rating: score, avg_rating: summary.avg_rating, ratings_count: summary.ratings_count } : prev))
  }

  async function handleToggleFavorite() {
    if (!recipe) return
    if (recipe.is_favorited) {
      await recipesApi.unfavorite(recipe.id)
    } else {
      await recipesApi.favorite(recipe.id)
    }
    setRecipe((prev) => (prev ? { ...prev, is_favorited: !prev.is_favorited } : prev))
  }

  async function handleMarkCooked() {
    await recipesApi.markCooked(recipeId)
    setCookedMessage('Registrado no seu histórico!')
    setTimeout(() => setCookedMessage(null), 2500)
  }

  async function handleDelete() {
    if (!confirm('Excluir esta receita? Essa ação não pode ser desfeita.')) return
    await recipesApi.remove(recipeId)
    navigate('/')
  }

  async function handleAddComment(event: FormEvent) {
    event.preventDefault()
    if (!commentBody.trim()) return
    const comment = await recipesApi.addComment(recipeId, commentBody.trim())
    setComments((prev) => [...prev, comment])
    setCommentBody('')
  }

  async function handleRemoveComment(commentId: number) {
    await recipesApi.removeComment(recipeId, commentId)
    setComments((prev) => prev.filter((c) => c.id !== commentId))
  }

  if (!recipe) return null

  const difficultyLabel = DIFFICULTIES.find((d) => d.value === recipe.difficulty)?.label ?? recipe.difficulty
  const isOwner = user?.id === recipe.created_by_id

  return (
    <div>
      <div className="recipe-detail-header">
        <h1>{recipe.title}</h1>
        <div className="recipe-detail-meta">
          <span className={`badge-difficulty ${recipe.difficulty}`}>{difficultyLabel}</span>
          <span>{recipe.category_name}</span>
          {recipe.prep_time_minutes != null && <span>{recipe.prep_time_minutes} min</span>}
          {recipe.servings != null && <span>{recipe.servings} porções</span>}
          <span>por {recipe.created_by_name}</span>
        </div>
        {recipe.description && <p className="recipe-detail-description">{recipe.description}</p>}
        {recipe.source_url && (
          <p className="empty-hint">
            Importada de{' '}
            <a href={recipe.source_url} target="_blank" rel="noreferrer">
              {new URL(recipe.source_url).hostname}
            </a>
          </p>
        )}

        <div className="recipe-detail-actions">
          <button className="btn" type="button" onClick={handleMarkCooked}>
            Marcar como preparada
          </button>
          <button className="btn-ghost" type="button" onClick={handleToggleFavorite}>
            {recipe.is_favorited ? '♥ Favoritada' : '♡ Favoritar'}
          </button>
          {isOwner && (
            <>
              <Link className="btn-ghost" to={`/receitas/${recipe.id}/editar`}>
                Editar
              </Link>
              <button className="btn-ghost" type="button" onClick={handleDelete} style={{ color: 'var(--danger)' }}>
                Excluir
              </button>
            </>
          )}
        </div>
        {cookedMessage && <p className="empty-hint">{cookedMessage}</p>}

        <div className="card" style={{ marginTop: 16 }}>
          <h2>Sua avaliação</h2>
          <StarRating value={recipe.my_rating ?? 0} onChange={handleRate} size={22} />
          {recipe.avg_rating != null && (
            <p className="rating-summary" style={{ marginTop: 8 }}>
              Média da cozinha: ★ {recipe.avg_rating} ({recipe.ratings_count}{' '}
              {recipe.ratings_count === 1 ? 'avaliação' : 'avaliações'})
            </p>
          )}
        </div>
      </div>

      <div className="detail-grid">
        <div className="card">
          <h2>Ingredientes</h2>
          <ul className="ingredient-list">
            {recipe.ingredients.map((ingredient) => (
              <li key={ingredient.id}>
                {ingredient.amount && <span className="ingredient-amount">{ingredient.amount}</span>}
                <span>{ingredient.name}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="card">
          <h2>Modo de preparo</h2>
          <ol className="step-list" style={{ listStyle: 'none' }}>
            {recipe.steps.map((step, index) => (
              <li key={step.id}>
                <span className="step-number">{index + 1}</span>
                <span>{step.description}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>

      <div className="card">
        <h2>Comentários</h2>
        {comments.length === 0 && <p className="empty-hint">Nenhum comentário ainda.</p>}
        <ul className="comment-list">
          {comments.map((comment) => (
            <li className="comment" key={comment.id}>
              <div className="comment-meta">
                <span>
                  <strong>{comment.user_name}</strong> · {new Date(comment.created_at).toLocaleDateString('pt-BR')}
                </span>
                {comment.user_id === user?.id && (
                  <button className="btn-danger" type="button" onClick={() => handleRemoveComment(comment.id)}>
                    Excluir
                  </button>
                )}
              </div>
              <div className="comment-body">{comment.body}</div>
            </li>
          ))}
        </ul>

        <form className="form-row" style={{ marginTop: 14 }} onSubmit={handleAddComment}>
          <label className="field" style={{ flex: 1 }}>
            Adicionar comentário
            <textarea rows={2} value={commentBody} onChange={(e) => setCommentBody(e.target.value)} />
          </label>
          <button className="btn" type="submit">
            Comentar
          </button>
        </form>
      </div>
    </div>
  )
}
