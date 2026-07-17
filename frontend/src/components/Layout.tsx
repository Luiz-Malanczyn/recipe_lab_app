import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

const NAV_ITEMS = [
  { to: '/', label: 'Receitas', end: true },
  { to: '/favoritas', label: 'Favoritas' },
  { to: '/historico', label: 'Histórico' },
  { to: '/cozinha', label: 'Cozinha' },
]

export default function Layout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()

  return (
    <div className="app-shell">
      <header className="app-topbar">
        <span className="app-brand">Receitas</span>
        <nav className="app-nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => 'app-nav-link' + (isActive ? ' active' : '')}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="app-topbar-user">
          <span>{user?.name}</span>
          <button onClick={logout}>Sair</button>
        </div>
      </header>
      <main className="app-content">{children}</main>
    </div>
  )
}
