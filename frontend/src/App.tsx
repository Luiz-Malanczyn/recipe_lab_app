import { Navigate, Outlet, Route, BrowserRouter, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import Layout from './components/Layout'
import Login from './pages/Login'
import Register from './pages/Register'
import Recipes from './pages/Recipes'
import RecipeForm from './pages/RecipeForm'
import RecipeDetail from './pages/RecipeDetail'
import Favorites from './pages/Favorites'
import History from './pages/History'
import Household from './pages/Household'
import './App.css'

function ProtectedLayout() {
  const { user, isLoading } = useAuth()
  if (isLoading) return null
  if (!user) return <Navigate to="/login" replace />
  return (
    <Layout>
      <Outlet />
    </Layout>
  )
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route element={<ProtectedLayout />}>
        <Route path="/" element={<Recipes />} />
        <Route path="/receitas/nova" element={<RecipeForm />} />
        <Route path="/receitas/:id" element={<RecipeDetail />} />
        <Route path="/receitas/:id/editar" element={<RecipeForm />} />
        <Route path="/favoritas" element={<Favorites />} />
        <Route path="/historico" element={<History />} />
        <Route path="/cozinha" element={<Household />} />
      </Route>
    </Routes>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
