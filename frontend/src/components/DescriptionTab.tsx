import type { Question } from '../api'

// The scraped descriptions end with empty "Example 1:" / "Constraints:" headings; the real
// examples and constraints are shown from their own fields below.
const PLACEHOLDER_LINE = /^(Example \d+:|Constraints:|Follow-up:|Follow up:)\s*$/

function cleanDescription(description: string) {
  const keptLines: string[] = []
  for (const line of description.split('\n')) {
    if (!PLACEHOLDER_LINE.test(line.trim())) {
      keptLines.push(line)
    }
  }
  return keptLines.join('\n').trim()
}

// The backend stores restored exponents as "10^4"; show them as real superscripts.
function showExponents(text: string) {
  const parts = text.split(/(\d+\^\d+)/)
  return parts.map((part, index) => {
    const match = part.match(/^(\d+)\^(\d+)$/)
    if (!match) {
      return part
    }
    return (
      <span key={index}>
        {match[1]}
        <sup>{match[2]}</sup>
      </span>
    )
  })
}

export default function DescriptionTab({ question }: { question: Question }) {
  return (
    <div className="description-tab">
      <h2>
        {question.frontend_id && <span className="muted">{question.frontend_id}. </span>}
        {question.title}
      </h2>
      <p>
        <span className={`difficulty-${question.difficulty}`}>{question.difficulty}</span>
        {question.topics.length > 0 && <span className="muted"> · {question.topics.join(', ')}</span>}
      </p>

      <p className="description-text">{showExponents(cleanDescription(question.description))}</p>

      {question.examples.map((example, index) => (
        <div key={index} className="example">
          <strong>Example {index + 1}</strong>
          {example.images?.map((imageUrl) => (
            <img key={imageUrl} src={imageUrl} alt={`Example ${index + 1}`} />
          ))}
          <pre>{example.example_text}</pre>
        </div>
      ))}

      {question.skipped_examples.length > 0 && (
        <div className="skipped-note">
          <strong>Examples not turned into tests</strong>
          <ul>
            {question.skipped_examples.map((skipped) => (
              <li key={skipped.example_num}>
                Example {skipped.example_num}: {skipped.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      {question.constraints.length > 0 && (
        <>
          <strong>Constraints</strong>
          <ul>
            {question.constraints.map((constraint) => (
              <li key={constraint}>
                <code>{showExponents(constraint)}</code>
              </li>
            ))}
          </ul>
        </>
      )}

      {question.follow_ups.length > 0 && (
        <>
          <strong>Follow-up</strong>
          <ul>
            {question.follow_ups.map((followUp) => (
              <li key={followUp}>{followUp}</li>
            ))}
          </ul>
        </>
      )}

      {question.hints.map((hint, index) => (
        <details key={index} className="hint">
          <summary>Hint {index + 1}</summary>
          <p>{hint}</p>
        </details>
      ))}
    </div>
  )
}
