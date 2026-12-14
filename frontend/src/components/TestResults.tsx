import { useState } from 'react'
import type { RunResult, TestCase } from '../api'

export function formatTestInput(input: unknown) {
  const value = input as { arguments?: Record<string, unknown>; operations?: unknown[] }
  if (value.arguments && !Array.isArray(value.arguments)) {
    const parts: string[] = []
    for (const [name, argument] of Object.entries(value.arguments)) {
      parts.push(`${name} = ${JSON.stringify(argument)}`)
    }
    return parts.join('\n')
  }
  return `${JSON.stringify(value.operations)}\n${JSON.stringify(value.arguments)}`
}

type Props = {
  result: RunResult
  testCases: TestCase[]
}

export default function TestResults({ result, testCases }: Props) {
  const [selectedIndex, setSelectedIndex] = useState(0)
  const selected = result.results[selectedIndex]
  const allPassed = result.total > 0 && result.passed === result.total

  const sourceById = new Map<number, TestCase['source']>()
  for (const testCase of testCases) {
    sourceById.set(testCase.id, testCase.source)
  }

  if (result.total === 0) {
    return <p className="muted">This question has no tests yet.</p>
  }

  return (
    <div className="test-results">
      <p className={allPassed ? 'result-summary pass' : 'result-summary fail'}>
        {allPassed ? 'All tests passed' : 'Some tests failed'} · {result.passed} / {result.total}
      </p>

      <div className="test-picker">
        {result.results.map((testResult, index) => (
          <button
            key={testResult.test_case_id}
            className={index === selectedIndex ? 'test-chip selected' : 'test-chip'}
            onClick={() => setSelectedIndex(index)}
          >
            <span className={testResult.passed ? 'pass' : 'fail'}>{testResult.passed ? '✓' : '✗'}</span> Test{' '}
            {index + 1}
            {sourceById.get(testResult.test_case_id) === 'generated' && <span className="muted"> (gen)</span>}
          </button>
        ))}
      </div>

      {selected && (
        <div className="test-detail">
          <label>Input</label>
          <pre>{formatTestInput(selected.input)}</pre>
          <label>Expected</label>
          <pre>{JSON.stringify(selected.expected)}</pre>
          {selected.error ? (
            <>
              <label>Error</label>
              <pre className="error-text">{selected.error}</pre>
            </>
          ) : (
            <>
              <label>Your output</label>
              <pre>{JSON.stringify(selected.actual)}</pre>
            </>
          )}
          {selected.stdout && (
            <>
              <label>Printed</label>
              <pre>{selected.stdout}</pre>
            </>
          )}
          <p className="muted">{selected.duration_ms} ms</p>
        </div>
      )}
    </div>
  )
}
