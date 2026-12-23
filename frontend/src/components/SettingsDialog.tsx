import { useEffect, useState } from 'react'
import { cancelQueuedJobs, generateAllBruteForces, getJobSummary, type JobSummary } from '../api'
import ConfirmDialog from './ConfirmDialog'

const POLL_MS = 3000

export default function SettingsDialog({ onClose }: { onClose: () => void }) {
  const [summary, setSummary] = useState<JobSummary | null>(null)
  const [message, setMessage] = useState('')
  const [confirmingGenerateAll, setConfirmingGenerateAll] = useState(false)

  useEffect(() => {
    function loadSummary() {
      getJobSummary()
        .then(setSummary)
        .catch((error: Error) => setMessage(error.message))
    }
    loadSummary()
    const timer = setInterval(loadSummary, POLL_MS)
    return () => clearInterval(timer)
  }, [])

  async function handleGenerateAll() {
    setConfirmingGenerateAll(false)
    const result = await generateAllBruteForces()
    setMessage(`Queued ${result.queued} questions.`)
    setSummary(await getJobSummary())
  }

  async function handleCancel() {
    const result = await cancelQueuedJobs()
    setMessage(`Cancelled ${result.cancelled} queued jobs. The job currently running will finish.`)
    setSummary(await getJobSummary())
  }

  const queuedCount = summary?.counts.queued ?? 0

  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div className="dialog" onClick={(event) => event.stopPropagation()}>
        <div className="dialog-header">
          <h2>Settings</h2>
          <button onClick={onClose}>Close</button>
        </div>

        <h3>Brute force generation</h3>
        <p className="muted">
          A brute force and generated tests are made for a question when you open it. You can also generate them for
          every question in the background (about 14 seconds per question).
        </p>
        {summary && (
          <table className="job-counts">
            <tbody>
              <tr>
                <td>Queued</td>
                <td>{summary.counts.queued}</td>
              </tr>
              <tr>
                <td>Running</td>
                <td>{summary.running ? summary.running.slug : 'nothing'}</td>
              </tr>
              <tr>
                <td>Done</td>
                <td>{summary.counts.done}</td>
              </tr>
              <tr>
                <td>Failed</td>
                <td>{summary.counts.failed}</td>
              </tr>
              <tr>
                <td>Cancelled</td>
                <td>{summary.counts.cancelled}</td>
              </tr>
            </tbody>
          </table>
        )}
        <div className="dialog-actions">
          <button onClick={() => setConfirmingGenerateAll(true)}>Generate all brute forces</button>
          <button onClick={handleCancel} disabled={queuedCount === 0}>
            Cancel queued jobs
          </button>
        </div>
        {message && <p>{message}</p>}
        {confirmingGenerateAll && (
          <ConfirmDialog
            title="Generate all brute forces?"
            message="This generates brute forces and tests for every question in the background and takes about 10 hours for the whole bank. You can cancel it here at any time."
            confirmLabel="Generate"
            onConfirm={handleGenerateAll}
            onCancel={() => setConfirmingGenerateAll(false)}
          />
        )}
      </div>
    </div>
  )
}
