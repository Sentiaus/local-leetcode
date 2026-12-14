import { ApiError, type ComplexityAnalysis } from '../api'

type Props = {
  analysis: ComplexityAnalysis | null
  error: unknown
  loading: boolean
}

export default function ComplexityPanel({ analysis, error, loading }: Props) {
  if (loading) {
    return <p className="muted pulsing">Asking the local model to analyze your code…</p>
  }
  if (error) {
    // The backend endpoint isn't built yet, so the route doesn't exist (404/405).
    if (error instanceof ApiError && (error.status === 404 || error.status === 405 || error.status === 501)) {
      return <p className="muted">Complexity analysis isn't available yet.</p>
    }
    return <p className="error-text">{(error as Error).message}</p>
  }
  if (!analysis) {
    return <p className="muted">Click "Analyze complexity" to get the time and space complexity of your code.</p>
  }
  return (
    <div className="complexity-panel">
      <div className="complexity-values">
        <div>
          <span className="muted">Time</span>
          <code>{analysis.time}</code>
        </div>
        <div>
          <span className="muted">Space</span>
          <code>{analysis.space}</code>
        </div>
      </div>
      <p className="description-text">{analysis.explanation}</p>
    </div>
  )
}
