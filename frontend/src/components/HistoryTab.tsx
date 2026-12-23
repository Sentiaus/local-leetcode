import Editor from '@monaco-editor/react'
import { useEffect, useState } from 'react'
import { getHistory, type History, type Run } from '../api'
import { formatDuration } from '../formatDuration'
import ConfirmDialog from './ConfirmDialog'

type Props = {
  slug: string
  // Changes after every run, so the list reloads with the new run.
  refreshKey: number
  onRestore: (code: string) => void
}

function formatDate(seconds: number) {
  return new Date(seconds * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

function RunRow({ run, number, selected, onSelect }: { run: Run; number: number; selected: boolean; onSelect: () => void }) {
  const passed = run.total > 0 && run.passed === run.total
  return (
    <button className={selected ? 'run-row selected' : 'run-row'} onClick={onSelect}>
      <span className={passed ? 'pass' : 'fail'}>{passed ? '✓' : '✗'}</span>
      <span>Run {number}</span>
      <span className="muted">
        {run.passed} / {run.total} passed
      </span>
      <span className="muted">
        {run.elapsed_seconds !== null ? `at ${formatDuration(run.elapsed_seconds)}` : formatDate(run.created_at)}
      </span>
    </button>
  )
}

export default function HistoryTab({ slug, refreshKey, onRestore }: Props) {
  const [history, setHistory] = useState<History | null>(null)
  const [loadError, setLoadError] = useState('')
  const [selectedRun, setSelectedRun] = useState<Run | null>(null)
  const [confirmingRestore, setConfirmingRestore] = useState(false)

  useEffect(() => {
    getHistory(slug)
      .then(setHistory)
      .catch((error: Error) => setLoadError(error.message))
  }, [slug, refreshKey])

  if (loadError) {
    return <p className="error-text">{loadError}</p>
  }
  if (!history) {
    return <p className="muted">Loading…</p>
  }
  if (history.attempts.length === 0 && history.other_runs.length === 0) {
    return <p className="muted">No attempts yet. The timer starts when you type, and every test run is saved here.</p>
  }

  function renderRuns(runs: Run[]) {
    // Runs come newest first; number them in the order they happened.
    return runs.map((run, index) => (
      <RunRow
        key={run.id}
        run={run}
        number={runs.length - index}
        selected={selectedRun?.id === run.id}
        onSelect={() => setSelectedRun(run)}
      />
    ))
  }

  return (
    <div className="history-tab">
      {selectedRun && (
        <div className="history-code">
          <div className="history-code-header">
            <strong>Code from {formatDate(selectedRun.created_at)}</strong>
            <div className="toolbar-buttons">
              <button onClick={() => setSelectedRun(null)}>Close</button>
              <button className="primary" onClick={() => setConfirmingRestore(true)}>
                Restore this code
              </button>
            </div>
          </div>
          <div className="history-editor">
            <Editor
              language="python"
              theme="vs-dark"
              value={selectedRun.code}
              options={{ readOnly: true, minimap: { enabled: false }, fontSize: 13, scrollBeyondLastLine: false, padding: { top: 12, bottom: 12 } }}
            />
          </div>
        </div>
      )}

      {history.attempts.map((attempt, index) => (
        <div key={attempt.id} className="attempt-card">
          <div className="attempt-header">
            <strong>Attempt {history.attempts.length - index}</strong>
            <span className="muted">{formatDate(attempt.started_at)}</span>
            <span className="muted">{attempt.mode === 'interview' ? 'Interview' : 'Stopwatch'}</span>
            {attempt.ended_at === null && <span className="medium-text">In progress · {formatDuration(attempt.elapsed_seconds)}</span>}
            {attempt.ended_at !== null && attempt.solved && (
              <span className="pass">Solved in {formatDuration(attempt.elapsed_seconds)}</span>
            )}
            {attempt.ended_at !== null && !attempt.solved && (
              <span className="fail">Unsolved after {formatDuration(attempt.elapsed_seconds)}</span>
            )}
          </div>
          {attempt.runs.length === 0 ? <p className="muted">No runs.</p> : renderRuns(attempt.runs)}
        </div>
      ))}

      {history.other_runs.length > 0 && (
        <div className="attempt-card">
          <div className="attempt-header">
            <strong>Runs outside an attempt</strong>
            <span className="muted">No timer was running</span>
          </div>
          {renderRuns(history.other_runs)}
        </div>
      )}

      {confirmingRestore && selectedRun && (
        <ConfirmDialog
          title="Restore this code?"
          message="This replaces everything in the editor with the code from this run. It doesn't start the timer."
          confirmLabel="Restore"
          onConfirm={() => {
            onRestore(selectedRun.code)
            setConfirmingRestore(false)
          }}
          onCancel={() => setConfirmingRestore(false)}
        />
      )}
    </div>
  )
}
