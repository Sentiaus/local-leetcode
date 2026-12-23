import { useEffect, useState } from 'react'
import type { Attempt } from '../api'
import { formatDuration } from '../formatDuration'

type Props = {
  attempt: Attempt | null
  // When the attempt was fetched (seconds), so a running clock can keep counting from its elapsed time.
  fetchedAt: number
  onPause: () => void
  onResume: () => void
  onReset: () => void
  onNewAttempt: () => void
}

function nowInSeconds() {
  return Date.now() / 1000
}

export default function Timer({ attempt, fetchedAt, onPause, onResume, onReset, onNewAttempt }: Props) {
  const [now, setNow] = useState(nowInSeconds)
  const running = attempt !== null && attempt.ended_at === null && attempt.paused_at === null

  useEffect(() => {
    if (!running) {
      return
    }
    const timer = setInterval(() => setNow(nowInSeconds()), 1000)
    return () => clearInterval(timer)
  }, [running])

  if (attempt === null || (attempt.ended_at !== null && !attempt.solved)) {
    return <span className="timer muted">Timer starts when you type</span>
  }

  if (attempt.ended_at !== null) {
    return (
      <span className="timer">
        <span className="pass">Solved in {formatDuration(attempt.elapsed_seconds)}</span>
        <button className="timer-button" onClick={onNewAttempt}>
          New attempt
        </button>
      </span>
    )
  }

  const elapsed = running ? attempt.elapsed_seconds + (now - fetchedAt) : attempt.elapsed_seconds
  let clock = formatDuration(elapsed)
  let overtime = false
  if (attempt.time_limit_seconds !== null) {
    const remaining = attempt.time_limit_seconds - elapsed
    overtime = remaining < 0
    clock = overtime ? `+${formatDuration(-remaining)} over` : `${formatDuration(remaining)} left`
  }

  return (
    <span className="timer">
      <span className={overtime ? 'timer-clock fail' : 'timer-clock'}>
        {attempt.paused_at !== null && 'Paused · '}
        {clock}
      </span>
      {attempt.paused_at === null ? (
        <button className="timer-button" onClick={onPause}>
          Pause
        </button>
      ) : (
        <button className="timer-button" onClick={onResume}>
          Resume
        </button>
      )}
      <button className="timer-button" onClick={onReset}>
        Reset timer
      </button>
    </span>
  )
}
