import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import './monaco'
import './index.css'
import QuestionList from './pages/QuestionList'
import Workspace from './pages/Workspace'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<QuestionList />} />
        <Route path="/questions/:slug" element={<Workspace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
