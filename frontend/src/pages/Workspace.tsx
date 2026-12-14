import Editor from '@monaco-editor/react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getDraft, getQuestion, runTests, saveDraft, type Question, type RunResult } from '../api'
import DescriptionTab from '../components/DescriptionTab'
import TestResults from '../components/TestResults'
import './Workspace.css'

type Tab = 'description'

const AUTOSAVE_DELAY_MS = 1000

export default function Workspace() {
  const { slug = '' } = useParams()
  const [question, setQuestion] = useState<Question | null>(null)
  const [loadError, setLoadError] = useState('')
  const [activeTab, setActiveTab] = useState<Tab>('description')
  const [code, setCode] = useState<string | null>(null)
  const [saveState, setSaveState] = useState<'saved' | 'unsaved' | 'error'>('saved')
  const [running, setRunning] = useState(false)
  const [runResult, setRunResult] = useState<RunResult | null>(null)
  const [runError, setRunError] = useState('')

  useEffect(() => {
    Promise.all([getQuestion(slug), getDraft(slug)])
      .then(([loadedQuestion, draftResponse]) => {
        setQuestion(loadedQuestion)
        setCode(draftResponse.draft ? draftResponse.draft.code : loadedQuestion.python_starter)
      })
      .catch((error: Error) => setLoadError(error.message))
  }, [slug])

  useEffect(() => {
    if (code === null || saveState !== 'unsaved') {
      return
    }
    const timer = setTimeout(() => {
      saveDraft(slug, code)
        .then(() => setSaveState('saved'))
        .catch(() => setSaveState('error'))
    }, AUTOSAVE_DELAY_MS)
    return () => clearTimeout(timer)
  }, [code, saveState, slug])

  function handleCodeChange(value: string | undefined) {
    setCode(value ?? '')
    setSaveState('unsaved')
  }

  function handleReset() {
    if (question && window.confirm('Replace your code with the starter code?')) {
      handleCodeChange(question.python_starter)
    }
  }

  async function handleRun() {
    if (code === null || !question) {
      return
    }
    setRunning(true)
    setRunError('')
    try {
      const result = await runTests(slug, code)
      setRunResult(result)
      setSaveState('saved')
      const allPassed = result.total > 0 && result.passed === result.total
      if (allPassed || question.status !== 'solved') {
        setQuestion({ ...question, status: allPassed ? 'solved' : 'attempted' })
      }
    } catch (error) {
      setRunError((error as Error).message)
    } finally {
      setRunning(false)
    }
  }

  if (loadError) {
    return (
      <div className="workspace-message">
        <p className="error-text">{loadError}</p>
        <Link to="/">Back to questions</Link>
      </div>
    )
  }
  if (!question || code === null) {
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
        <div className="editor-toolbar">
          <span className="muted">
            {question.status === 'solved' && <span className="pass">✓ Solved · </span>}
            {saveState === 'saved' && 'Saved'}
            {saveState === 'unsaved' && 'Saving…'}
            {saveState === 'error' && <span className="error-text">Couldn't save draft</span>}
          </span>
          <div className="toolbar-buttons">
            <button onClick={handleReset}>Reset</button>
            <button className="primary" onClick={handleRun} disabled={running}>
              {running ? 'Running…' : 'Run tests'}
            </button>
          </div>
        </div>
        <div className="editor-area">
          <Editor
            language="python"
            theme="vs-dark"
            value={code}
            onChange={handleCodeChange}
            options={{ minimap: { enabled: false }, fontSize: 14, scrollBeyondLastLine: false }}
          />
        </div>
        <div className="results-panel">
          {runError && <p className="error-text">{runError}</p>}
          {!runResult && !runError && <p className="muted">Run your code to see test results.</p>}
          {runResult && <TestResults result={runResult} testCases={question.test_cases} />}
        </div>
      </section>
    </div>
  )
}
