import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listQuestions, type QuestionSummary } from '../api'
import SettingsDialog from '../components/SettingsDialog'
import UploadQuestions from '../components/UploadQuestions'
import './QuestionList.css'

function getStatusMarker(status: QuestionSummary['status']) {
  if (status === 'solved') {
    return <span className="status-solved" title="Solved">✓</span>
  }
  if (status === 'attempted') {
    return <span className="status-attempted" title="Attempted">●</span>
  }
  return null
}

export default function QuestionList() {
  const [questions, setQuestions] = useState<QuestionSummary[]>([])
  const [loadError, setLoadError] = useState('')
  const [search, setSearch] = useState('')
  const [difficulty, setDifficulty] = useState('')
  const [topic, setTopic] = useState('')
  const [settingsOpen, setSettingsOpen] = useState(false)

  function loadQuestions() {
    listQuestions()
      .then(setQuestions)
      .catch((error: Error) => setLoadError(error.message))
  }

  useEffect(loadQuestions, [])

  const allTopics = new Set<string>()
  for (const question of questions) {
    for (const questionTopic of question.topics) {
      allTopics.add(questionTopic)
    }
  }
  const sortedTopics = [...allTopics].sort()

  const searchText = search.trim().toLowerCase()
  const visibleQuestions: QuestionSummary[] = []
  for (const question of questions) {
    if (difficulty && question.difficulty !== difficulty) {
      continue
    }
    if (topic && !question.topics.includes(topic)) {
      continue
    }
    if (searchText && !question.title.toLowerCase().includes(searchText) && question.frontend_id !== searchText) {
      continue
    }
    visibleQuestions.push(question)
  }

  return (
    <div className="question-list-page">
      <header className="question-list-header">
        <h1>local-leetcode</h1>
        <div className="question-list-filters">
          <input
            placeholder="Search by title or number"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
            <option value="">All difficulties</option>
            <option value="Easy">Easy</option>
            <option value="Medium">Medium</option>
            <option value="Hard">Hard</option>
          </select>
          <select value={topic} onChange={(event) => setTopic(event.target.value)}>
            <option value="">All topics</option>
            {sortedTopics.map((topicName) => (
              <option key={topicName} value={topicName}>
                {topicName}
              </option>
            ))}
          </select>
          <UploadQuestions onUploaded={loadQuestions} />
          <button onClick={() => setSettingsOpen(true)}>Settings</button>
        </div>
      </header>
      {settingsOpen && <SettingsDialog onClose={() => setSettingsOpen(false)} />}

      {loadError && <p className="error-text">Couldn't load questions: {loadError}</p>}
      <p className="muted">
        {visibleQuestions.length} of {questions.length} questions
      </p>

      <table className="question-table">
        <thead>
          <tr>
            <th className="status-column"></th>
            <th>#</th>
            <th>Title</th>
            <th>Difficulty</th>
            <th>Topics</th>
          </tr>
        </thead>
        <tbody>
          {visibleQuestions.map((question) => (
            <tr key={question.slug}>
              <td className="status-column">{getStatusMarker(question.status)}</td>
              <td className="muted">{question.frontend_id ?? '—'}</td>
              <td>
                <Link to={`/questions/${question.slug}`}>{question.title}</Link>
              </td>
              <td className={`difficulty-${question.difficulty}`}>{question.difficulty}</td>
              <td className="muted">{question.topics.join(', ')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
