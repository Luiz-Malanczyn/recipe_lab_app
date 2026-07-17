import { useEffect, useState, type FormEvent } from 'react'
import { householdApi } from '../lib/resources'
import type { Household as HouseholdType } from '../lib/types'

export default function Household() {
  const [household, setHousehold] = useState<HouseholdType | null>(null)
  const [name, setName] = useState('')
  const [joinCode, setJoinCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)

  function reload() {
    householdApi.me().then((h) => {
      setHousehold(h)
      setName(h.name)
    })
  }

  useEffect(reload, [])

  async function handleRename(event: FormEvent) {
    event.preventDefault()
    if (!name.trim()) return
    await householdApi.rename(name.trim())
    reload()
  }

  async function handleRegenerate() {
    await householdApi.regenerateInvite()
    reload()
  }

  async function handleJoin(event: FormEvent) {
    event.preventDefault()
    if (!joinCode.trim()) return
    setError(null)
    setInfo(null)
    try {
      await householdApi.join(joinCode.trim())
      setJoinCode('')
      setInfo('Você entrou em outra cozinha. A página vai recarregar pra atualizar suas receitas.')
      setTimeout(() => window.location.reload(), 1500)
    } catch {
      setError('Código de convite inválido.')
    }
  }

  if (!household) return null

  return (
    <div>
      <div className="page-header">
        <h1>Cozinha</h1>
      </div>

      <div className="card">
        <h2>Nome da cozinha</h2>
        <form className="form-row" onSubmit={handleRename}>
          <label className="field">
            Nome
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <button className="btn" type="submit">
            Salvar
          </button>
        </form>
      </div>

      <div className="card">
        <h2>Convidar alguém</h2>
        <p className="empty-hint" style={{ marginTop: -8, marginBottom: 12 }}>
          Compartilhe o código abaixo. Quem se cadastrar com ele entra na mesma cozinha e passa a
          ver, avaliar e comentar as mesmas receitas.
        </p>
        <div className="form-row">
          <label className="field">
            Código de convite
            <input value={household.invite_code} readOnly style={{ fontWeight: 600, letterSpacing: '0.05em' }} />
          </label>
          <button className="btn-ghost" onClick={handleRegenerate} type="button">
            Gerar novo código
          </button>
        </div>
      </div>

      <div className="card">
        <h2>Membros</h2>
        <table className="data-table">
          <tbody>
            {household.members.map((member) => (
              <tr key={member.id}>
                <td>{member.name}</td>
                <td>{member.email}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h2>Entrar em outra cozinha</h2>
        <p className="empty-hint" style={{ marginTop: -8, marginBottom: 12 }}>
          Se você tem um código de convite de outra cozinha, insira abaixo. Isso troca a cozinha da
          sua conta — o que você vê passa a ser o dela.
        </p>
        <form className="form-row" onSubmit={handleJoin}>
          <label className="field">
            Código de convite
            <input value={joinCode} onChange={(e) => setJoinCode(e.target.value.toUpperCase())} />
          </label>
          <button className="btn" type="submit">
            Entrar
          </button>
        </form>
        {error && <p className="auth-error">{error}</p>}
        {info && <p className="empty-hint">{info}</p>}
      </div>
    </div>
  )
}
