import Editor from '@monaco-editor/react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getQuestion, type Question } from '../api'
import DescriptionTab from '../components/DescriptionTab'
import './Workspace.css'

type Tab = 'description'

export default function Workspace() {
  const { slug = '' } = useParams()
  const [question, setQuestion] = useState<Question | null>(null)
  const [loadError, setLoadError] = useState('')
  const [activeTab, setActiveTab] = useState<Tab>('description')

  useEffect(() => {
    getQuestion(slug)
      .then(setQuestion)
      .catch((error: Error) => setLoadError(error.message))
  }, [slug])

  if (loadError) {
    return (
      <div className="workspace-message">
        <p className="error-text">{loadError}</p>
        <Link to="/">Back to questions</Link>
      </div>
    )
  }
  if (!question) {
    return <div className="workspace-message muted">Loading…</div>
  }

  return (
    <div className="workspace">
      <section className="workspace-left">
        <nav className="tabs">
          <Link to="/" className="back-link">
            ← Questions
          </Link>
          <button className={activeTab === 'description' ? 'tab active' : 'tab'} onClick={() => setActiveTab('description')}>
            Description
          </button>
        </nav>
        <div className="tab-content">{activeTab === 'description' && <DescriptionTab question={question} />}</div>
      </section>

      <section className="workspace-right">
        <div className="editor-area">
          <Editor
            language="python"
            theme="vs-dark"
            defaultValue={question.python_starter}
            options={{ minimap: { enabled: false }, fontSize: 14, scrollBeyondLastLine: false }}
          />
        </div>
      </section>
    </div>
  )
}
