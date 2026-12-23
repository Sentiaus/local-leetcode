import { useState } from 'react'
import { deleteTestCase, type Question, type TestCase } from '../api'
import { formatTestInput } from '../formatTestInput'
import ConfirmDialog from './ConfirmDialog'

type Props = {
  question: Question
  onDeleted: () => void
}

function TestCaseCard({ testCase, number, onDelete }: { testCase: TestCase; number: number; onDelete?: () => void }) {
  return (
    <div className="test-case-card">
      <div className="test-case-header">
        <strong>Test {number}</strong>
        {onDelete && (
          <button className="delete-button" onClick={onDelete}>
            Delete
          </button>
        )}
      </div>
      <pre>{formatTestInput(testCase.input)}</pre>
      <span className="muted">Expected</span>
      <pre>{JSON.stringify(testCase.expected)}</pre>
    </div>
  )
}

export default function TestsTab({ question, onDeleted }: Props) {
  const [deleteError, setDeleteError] = useState('')
  const [testToDelete, setTestToDelete] = useState<TestCase | null>(null)

  const exampleTests = question.test_cases.filter((testCase) => testCase.source === 'example')
  const generatedTests = question.test_cases.filter((testCase) => testCase.source === 'generated')

  async function handleDelete(testCase: TestCase) {
    setTestToDelete(null)
    setDeleteError('')
    try {
      await deleteTestCase(testCase.id)
      onDeleted()
    } catch (error) {
      setDeleteError((error as Error).message)
    }
  }

  return (
    <div className="tests-tab">
      {testToDelete && (
        <ConfirmDialog
          title="Delete this generated test?"
          message="It will no longer be run against your code. This can't be undone."
          confirmLabel="Delete"
          danger
          onConfirm={() => handleDelete(testToDelete)}
          onCancel={() => setTestToDelete(null)}
        />
      )}
      <h3>From the examples ({exampleTests.length})</h3>
      {exampleTests.length === 0 && <p className="muted">No examples could be turned into tests.</p>}
      {exampleTests.map((testCase, index) => (
        <TestCaseCard key={testCase.id} testCase={testCase} number={index + 1} />
      ))}

      <h3>Generated ({generatedTests.length})</h3>
      <p className="muted">
        Inputs written by the LLM; expected outputs come from the brute force. Delete any that break the problem's
        rules, such as an input with no valid answer.
      </p>
      {deleteError && <p className="error-text">{deleteError}</p>}
      {generatedTests.length === 0 && <p className="muted">No generated tests yet.</p>}
      {generatedTests.map((testCase, index) => (
        <TestCaseCard
          key={testCase.id}
          testCase={testCase}
          number={index + 1}
          onDelete={() => setTestToDelete(testCase)}
        />
      ))}
    </div>
  )
}
