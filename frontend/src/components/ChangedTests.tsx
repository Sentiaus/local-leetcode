import { useState } from 'react'
import type { GeneratedTestChange } from '../api'
import { formatTestInput } from '../formatTestInput'

type Props = {
  changes: GeneratedTestChange[]
  testNumbers: Map<number, number>
}

export default function ChangedTests({ changes, testNumbers }: Props) {
  const [selectedIndex, setSelectedIndex] = useState(0)
  const selected = changes[selectedIndex]

  return (
    <div className="changed-tests">
      <div className="test-picker">
        {changes.map((change, index) => (
          <button
            key={change.test_case_id}
            className={index === selectedIndex ? 'test-chip selected' : 'test-chip'}
            onClick={() => setSelectedIndex(index)}
          >
            <span className="fail">{change.error ? '!' : '≠'}</span> Generated test {testNumbers.get(change.test_case_id) ?? '?'}
          </button>
        ))}
      </div>

      {selected && (
        <div className="test-detail">
          <label>Input</label>
          <pre>{formatTestInput(selected.input)}</pre>
          <label>Expected before</label>
          <pre>{JSON.stringify(selected.old_expected)}</pre>
          {selected.error ? (
            <>
              <label>Your brute force errors on this input, so the test would be removed</label>
              <pre className="error-text">{selected.error}</pre>
            </>
          ) : (
            <>
              <label>Expected after</label>
              <pre>{JSON.stringify(selected.new_expected)}</pre>
            </>
          )}
        </div>
      )}
    </div>
  )
}
