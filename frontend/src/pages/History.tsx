import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { meApi } from '../lib/resources'
import type { HistoryEntry } from '../lib/types'

export default function History() {
  const [entries, setEntries] = useState<HistoryEntry[]>([])

  useEffect(() => {
    meApi.history().then(setEntries)
  }, [])

  return (
    <div>
      <div className="page-header">
        <h1>Histórico</h1>
      </div>

      {entries.length === 0 && <p className="empty-hint">Você ainda não marcou nenhuma receita como preparada.</p>}

      <div className="card">
        <table className="data-table">
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.id}>
                <td>
                  <Link to={`/receitas/${entry.recipe_id}`}>{entry.recipe_title}</Link>
                </td>
                <td>{new Date(entry.used_at).toLocaleString('pt-BR')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
