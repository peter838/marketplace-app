import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Marketplace from './pages/Marketplace'
import AppDetailPage from './pages/AppDetailPage'

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Marketplace />} />
        <Route path="/apps/:slug" element={<AppDetailPage />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
