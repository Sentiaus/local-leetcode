import Editor from '@monaco-editor/react'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  analyzeComplexity,
  generateBruteForce,
  getAttempt,
  getBruteForce,
  getDraft,
  getQuestion,
  pauseAttempt,
  resetAttempt,
  resumeAttempt,
  runTests,
  saveDraft,
  startAttempt,
  type Attempt,
  type BruteForceState,
  type ComplexityAnalysis,
  type Question,
  type RunResult,
} from '../api'
import BruteForceTab from '../components/BruteForceTab'
import ComplexityPanel from '../components/ComplexityPanel'
import ConfirmDialog from '../components/ConfirmDialog'
import DescriptionTab from '../components/DescriptionTab'
import HistoryTab from '../components/HistoryTab'
import TestResults from '../components/TestResults'
import TestsTab from '../components/TestsTab'
import Timer from '../components/Timer'
import './Workspace.css'

type Tab = 'description' | 'brute-force' | 'tests' | 'history'

const AUTOSAVE_DELAY_MS = 1000
const JOB_POLL_MS = 2000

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
  const [bruteForceState, setBruteForceState] = useState<BruteForceState | null>(null)
  const [bottomPanel, setBottomPanel] = useState<'results' | 'complexity'>('results')
  const [complexity, setComplexity] = useState<ComplexityAnalysis | null>(null)
  const [complexityError, setComplexityError] = useState<unknown>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [confirmingReset, setConfirmingReset] = useState(false)
  const [attempt, setAttempt] = useState<Attempt | null>(null)
  const [attemptFetchedAt, setAttemptFetchedAt] = useState(0)
  const [confirmingTimerReset, setConfirmingTimerReset] = useState(false)
  const startingAttempt = useRef(false)
  const [historyRefreshKey, setHistoryRefreshKey] = useState(0)

  useEffect(() => {
    Promise.all([getQuestion(slug), getDraft(slug)])
      .then(([loadedQuestion, draftResponse]) => {
        setQuestion(loadedQuestion)
        setCode(draftResponse.draft ? draftResponse.draft.code : loadedQuestion.python_starter)
      })
      .catch((error: Error) => setLoadError(error.message))
  }, [slug])

  function showAttempt(latest: Attempt | null) {
    setAttempt(latest)
    setAttemptFetchedAt(Date.now() / 1000)
  }

  useEffect(() => {
    getAttempt(slug).then((response) => showAttempt(response.attempt))
  }, [slug])

  // Opening a question asks for its brute force; the backend skips this if one already exists.
  useEffect(() => {
    generateBruteForce(slug)
      .then(setBruteForceState)
      .catch(() => setBruteForceState({ brute_force: null, job: null }))
  }, [slug])

  const jobStatus = bruteForceState?.job?.status
  const jobActive = jobStatus === 'queued' || jobStatus === 'running'
  useEffect(() => {
    if (!jobActive) {
      return
    }
    const timer = setInterval(async () => {
      const latest = await getBruteForce(slug)
      setBruteForceState(latest)
      const stillActive = latest.job?.status === 'queued' || latest.job?.status === 'running'
      if (!stillActive) {
        getQuestion(slug).then(setQuestion)
      }
    }, JOB_POLL_MS)
    return () => clearInterval(timer)
  }, [jobActive, slug])

  function handleBruteForceSaved() {
    getQuestion(slug).then(setQuestion)
    getBruteForce(slug).then(setBruteForceState)
  }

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

  // For code the app puts in the editor (Reset, restoring from History). Never starts the timer.
  function setCodeWithoutStartingTimer(value: string) {
    setCode(value)
    setSaveState('unsaved')
  }

  // Only typing starts the timer. A solved attempt stays finished until "New attempt" is clicked.
  function handleTyping(value: string | undefined) {
    setCodeWithoutStartingTimer(value ?? '')
    const noAttemptRunning = attempt === null || (attempt.ended_at !== null && !attempt.solved)
    if (noAttemptRunning && !startingAttempt.current) {
      startingAttempt.current = true
      startAttempt(slug)
        .then((response) => showAttempt(response.attempt))
        .finally(() => {
          startingAttempt.current = false
        })
    }
  }

  function handleReset() {
    if (question) {
      setCodeWithoutStartingTimer(question.python_starter)
    }
    setConfirmingReset(false)
  }

  function handleTimerReset() {
    setConfirmingTimerReset(false)
    resetAttempt(slug).then((response) => showAttempt(response.attempt))
  }

  async function handleRun() {
    if (code === null || !question) {
      return
    }
    setRunning(true)
    setRunError('')
    setBottomPanel('results')
    try {
      const result = await runTests(slug, code)
      setRunResult(result)
      getAttempt(slug).then((response) => showAttempt(response.attempt))
      setHistoryRefreshKey((key) => key + 1)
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

  async function handleAnalyze() {
    if (code === null) {
      return
    }
    setBottomPanel('complexity')
    setAnalyzing(true)
    setComplexityError(null)
    try {
      setComplexity(await analyzeComplexity(slug, code))
    } catch (error) {
      setComplexityError(error)
    } finally {
      setAnalyzing(false)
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
      {confirmingReset && (
        <ConfirmDialog
          title="Reset your code?"
          message="This replaces everything in the editor with the starter code. Your current code will be lost."
          confirmLabel="Reset"
          danger
          onConfirm={handleReset}
          onCancel={() => setConfirmingReset(false)}
        />
      )}
      {confirmingTimerReset && (
        <ConfirmDialog
          title="Reset the timer?"
          message="This ends the current attempt as unsolved and keeps it in History. A new attempt starts when you next type."
          confirmLabel="Reset timer"
          danger
          onConfirm={handleTimerReset}
          onCancel={() => setConfirmingTimerReset(false)}
        />
      )}
      <section className="workspace-left">
        <nav className="tabs">
          <Link to="/" className="back-link">
            ← Questions
          </Link>
          <button className={activeTab === 'description' ? 'tab active' : 'tab'} onClick={() => setActiveTab('description')}>
            Description
          </button>
          <button className={activeTab === 'brute-force' ? 'tab active' : 'tab'} onClick={() => setActiveTab('brute-force')}>
            Brute force {jobActive && <span className="pulsing">●</span>}
          </button>
          <button className={activeTab === 'tests' ? 'tab active' : 'tab'} onClick={() => setActiveTab('tests')}>
            Tests ({question.test_cases.length})
          </button>
          <button className={activeTab === 'history' ? 'tab active' : 'tab'} onClick={() => setActiveTab('history')}>
            History
          </button>
        </nav>
        <div className="tab-content">
          {activeTab === 'description' && <DescriptionTab question={question} />}
          {activeTab === 'brute-force' && (
            <BruteForceTab question={question} state={bruteForceState} onSaved={handleBruteForceSaved} />
          )}
          {activeTab === 'tests' && <TestsTab question={question} onDeleted={() => getQuestion(slug).then(setQuestion)} />}
          {activeTab === 'history' && (
            <HistoryTab slug={slug} refreshKey={historyRefreshKey} onRestore={setCodeWithoutStartingTimer} />
          )}
        </div>
      </section>

      <section className="workspace-right">
        <div className="editor-toolbar">
          <span className="muted">
            {question.status === 'solved' && <span className="pass">✓ Solved · </span>}
            {saveState === 'saved' && 'Saved'}
            {saveState === 'unsaved' && 'Saving…'}
            {saveState === 'error' && <span className="error-text">Couldn't save draft</span>}
          </span>
          <Timer
            attempt={attempt}
            fetchedAt={attemptFetchedAt}
            onPause={() => pauseAttempt(slug).then((response) => showAttempt(response.attempt))}
            onResume={() => resumeAttempt(slug).then((response) => showAttempt(response.attempt))}
            onReset={() => setConfirmingTimerReset(true)}
            onNewAttempt={() => startAttempt(slug).then((response) => showAttempt(response.attempt))}
          />
          <div className="toolbar-buttons">
            <button onClick={() => setConfirmingReset(true)}>Reset</button>
            <button onClick={handleAnalyze} disabled={analyzing}>
              Analyze complexity
            </button>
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
            onChange={handleTyping}
            options={{ minimap: { enabled: false }, fontSize: 14, scrollBeyondLastLine: false, padding: { top: 12, bottom: 12 } }}
          />
        </div>
        <div className="results-panel">
          <div className="panel-switcher">
            <button className={bottomPanel === 'results' ? 'tab active' : 'tab'} onClick={() => setBottomPanel('results')}>
              Test results
            </button>
            <button
              className={bottomPanel === 'complexity' ? 'tab active' : 'tab'}
              onClick={() => setBottomPanel('complexity')}
            >
              Complexity
            </button>
          </div>
          {bottomPanel === 'results' && (
            <>
              {runError && <p className="error-text">{runError}</p>}
              {!runResult && !runError && <p className="muted">Run your code to see test results.</p>}
              {runResult && <TestResults result={runResult} testCases={question.test_cases} />}
            </>
          )}
          {bottomPanel === 'complexity' && (
            <ComplexityPanel analysis={complexity} error={complexityError} loading={analyzing} />
          )}
        </div>
      </section>
    </div>
  )
}
