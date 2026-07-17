import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { categoriesApi, recipesApi } from '../lib/resources'
import { DIFFICULTIES, type Category, type Difficulty } from '../lib/types'

type IngredientRow = { amount: string; name: string }
type StepRow = { description: string }

export default function RecipeForm() {
  const { id } = useParams()
  const isEditing = Boolean(id)
  const navigate = useNavigate()

  const [categories, setCategories] = useState<Category[]>([])
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [categoryId, setCategoryId] = useState<number | null>(null)
  const [difficulty, setDifficulty] = useState<Difficulty>('facil')
  const [prepTime, setPrepTime] = useState('')
  const [servings, setServings] = useState('')
  const [ingredients, setIngredients] = useState<IngredientRow[]>([{ amount: '', name: '' }])
  const [steps, setSteps] = useState<StepRow[]>([{ description: '' }])
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    categoriesApi.list().then((list) => {
      setCategories(list)
      if (!isEditing && list.length > 0) setCategoryId(list[0].id)
    })
  }, [isEditing])

  useEffect(() => {
    if (!id) return
    recipesApi.get(Number(id)).then((recipe) => {
      setTitle(recipe.title)
      setDescription(recipe.description ?? '')
      setCategoryId(recipe.category_id)
      setDifficulty(recipe.difficulty)
      setPrepTime(recipe.prep_time_minutes != null ? String(recipe.prep_time_minutes) : '')
      setServings(recipe.servings != null ? String(recipe.servings) : '')
      setIngredients(recipe.ingredients.map((i) => ({ amount: i.amount ?? '', name: i.name })))
      setSteps(recipe.steps.map((s) => ({ description: s.description })))
    })
  }, [id])

  function updateIngredient(index: number, patch: Partial<IngredientRow>) {
    setIngredients((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)))
  }

  function updateStep(index: number, description: string) {
    setSteps((prev) => prev.map((row, i) => (i === index ? { description } : row)))
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)

    const cleanIngredients = ingredients
      .map((row) => ({ amount: row.amount.trim() || null, name: row.name.trim() }))
      .filter((row) => row.name)
    const cleanSteps = steps.map((row) => ({ description: row.description.trim() })).filter((row) => row.description)

    if (!categoryId) {
      setError('Escolha uma categoria.')
      return
    }
    if (cleanIngredients.length === 0) {
      setError('Adicione ao menos um ingrediente.')
      return
    }
    if (cleanSteps.length === 0) {
      setError('Adicione ao menos um passo do modo de preparo.')
      return
    }

    const payload = {
      title: title.trim(),
      description: description.trim() || null,
      category_id: categoryId,
      difficulty,
      prep_time_minutes: prepTime ? Number(prepTime) : null,
      servings: servings ? Number(servings) : null,
      ingredients: cleanIngredients,
      steps: cleanSteps,
    }

    setIsSubmitting(true)
    try {
      const saved = isEditing ? await recipesApi.update(Number(id), payload) : await recipesApi.create(payload)
      navigate(`/receitas/${saved.id}`)
    } catch {
      setError('Não foi possível salvar a receita.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div>
      <div className="page-header">
        <h1>{isEditing ? 'Editar receita' : 'Nova receita'}</h1>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="card">
          <h2>Dados gerais</h2>
          <div className="form-row">
            <label className="field" style={{ flex: '1 1 260px' }}>
              Título
              <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={160} />
            </label>
          </div>
          <div className="form-row" style={{ marginTop: 10 }}>
            <label className="field" style={{ flex: '1 1 100%' }}>
              Descrição (opcional)
              <textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
            </label>
          </div>
          <div className="form-row" style={{ marginTop: 10 }}>
            <label className="field">
              Categoria
              <select value={categoryId ?? ''} onChange={(e) => setCategoryId(Number(e.target.value))} required>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Dificuldade
              <select value={difficulty} onChange={(e) => setDifficulty(e.target.value as Difficulty)}>
                {DIFFICULTIES.map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Tempo de preparo (min)
              <input type="number" min={0} value={prepTime} onChange={(e) => setPrepTime(e.target.value)} />
            </label>
            <label className="field">
              Porções
              <input type="number" min={1} value={servings} onChange={(e) => setServings(e.target.value)} />
            </label>
          </div>
        </div>

        <div className="card">
          <h2>Ingredientes</h2>
          {ingredients.map((row, index) => (
            <div className="dynamic-row" key={index}>
              <label className="field" style={{ flex: '0 0 120px' }}>
                Quantidade
                <input
                  value={row.amount}
                  onChange={(e) => updateIngredient(index, { amount: e.target.value })}
                  placeholder="2 xícaras"
                />
              </label>
              <label className="field">
                Ingrediente
                <input
                  value={row.name}
                  onChange={(e) => updateIngredient(index, { name: e.target.value })}
                  placeholder="Farinha de trigo"
                />
              </label>
              {ingredients.length > 1 && (
                <button
                  type="button"
                  className="dynamic-row-remove"
                  onClick={() => setIngredients((prev) => prev.filter((_, i) => i !== index))}
                >
                  Remover
                </button>
              )}
            </div>
          ))}
          <button
            type="button"
            className="btn-ghost"
            onClick={() => setIngredients((prev) => [...prev, { amount: '', name: '' }])}
          >
            + Adicionar ingrediente
          </button>
        </div>

        <div className="card">
          <h2>Modo de preparo</h2>
          {steps.map((row, index) => (
            <div className="dynamic-row" key={index}>
              <span className="step-number" style={{ marginTop: 8 }}>
                {index + 1}
              </span>
              <label className="field">
                Passo {index + 1}
                <textarea rows={2} value={row.description} onChange={(e) => updateStep(index, e.target.value)} />
              </label>
              {steps.length > 1 && (
                <button
                  type="button"
                  className="dynamic-row-remove"
                  onClick={() => setSteps((prev) => prev.filter((_, i) => i !== index))}
                >
                  Remover
                </button>
              )}
            </div>
          ))}
          <button type="button" className="btn-ghost" onClick={() => setSteps((prev) => [...prev, { description: '' }])}>
            + Adicionar passo
          </button>
        </div>

        {error && <p className="auth-error">{error}</p>}

        <div className="recipe-detail-actions">
          <button className="btn" type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Salvando…' : 'Salvar receita'}
          </button>
          <button className="btn-ghost" type="button" onClick={() => navigate(-1)}>
            Cancelar
          </button>
        </div>
      </form>
    </div>
  )
}
