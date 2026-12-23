export type Difficulty = 'Easy' | 'Medium' | 'Hard'
export type ProgressStatus = 'attempted' | 'solved' | null

export type QuestionSummary = {
  slug: string
  frontend_id: string | null
  title: string
  difficulty: Difficulty
  topics: string[]
  source: 'bank' | 'user'
  status: ProgressStatus
}

export type Example = {
  example_num?: number
  example_text: string
  images?: string[]
}

export type TestCase = {
  id: number
  kind: 'function' | 'design'
  input: unknown
  expected: unknown
  source: 'example' | 'generated'
}

export type SkippedExample = {
  example_num: number
  reason: string
}

export type Question = {
  id: number
  slug: string
  frontend_id: string | null
  title: string
  difficulty: Difficulty
  topics: string[]
  description: string
  examples: Example[]
  constraints: string[]
  hints: string[]
  follow_ups: string[]
  python_starter: string
  source: 'bank' | 'user'
  skipped_examples: SkippedExample[]
  judging_tags: string[]
  test_cases: TestCase[]
  status: ProgressStatus
}

export type TestResult = {
  test_case_id: number
  passed: boolean
  input: unknown
  expected: unknown
  actual: unknown
  error: string | null
  stdout: string
  duration_ms: number
}

export type RunResult = {
  passed: number
  total: number
  results: TestResult[]
}

export type Job = {
  id: number
  question_id: number
  status: 'queued' | 'running' | 'done' | 'failed' | 'cancelled'
  priority: number
  error: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export type BruteForce = {
  question_id: number
  code: string
  source: 'llm' | 'user'
  verified: boolean
  updated_at: string
}

export type BruteForceState = {
  brute_force: BruteForce | null
  job: Job | null
}

export type JobSummary = {
  counts: Record<string, number>
  running: { slug: string; started_at: string } | null
}

export type ComplexityAnalysis = {
  time: string
  space: string
  explanation: string
}

export type GeneratedTestChange = {
  test_case_id: number
  input: unknown
  old_expected: unknown
  new_expected: unknown
  error: string | null
}

export class ApiError extends Error {
  status: number
  errors: string[]
  results: RunResult | null
  changes: GeneratedTestChange[] | null

  constructor(status: number, errors: string[], results: RunResult | null, changes: GeneratedTestChange[] | null) {
    super(errors.join('\n'))
    this.status = status
    this.errors = errors
    this.results = results
    this.changes = changes
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const options: RequestInit = { method }
  if (body !== undefined) {
    options.headers = { 'Content-Type': 'application/json' }
    options.body = typeof body === 'string' ? body : JSON.stringify(body)
  }
  const response = await fetch(path, options)

  if (!response.ok) {
    let errors = [`Request failed with status ${response.status}`]
    let results: RunResult | null = null
    let changes: GeneratedTestChange[] | null = null
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') {
        errors = [data.detail]
      } else if (data.detail && Array.isArray(data.detail.errors)) {
        errors = data.detail.errors
        results = data.detail.results ?? null
        changes = data.detail.changes ?? null
      }
    } catch {
      // The body wasn't JSON; keep the status message.
    }
    throw new ApiError(response.status, errors, results, changes)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

export function listQuestions() {
  return request<QuestionSummary[]>('GET', '/api/questions')
}

export function getQuestion(slug: string) {
  return request<Question>('GET', `/api/questions/${slug}`)
}

export function uploadQuestion(fileText: string) {
  return request<{ slug: string; tests_added: number; skipped_examples: SkippedExample[] }>(
    'POST',
    '/api/questions',
    fileText,
  )
}

export function getDraft(slug: string) {
  return request<{ draft: { code: string; updated_at: string } | null }>('GET', `/api/questions/${slug}/draft`)
}

export function saveDraft(slug: string, code: string) {
  return request<void>('PUT', `/api/questions/${slug}/draft`, { code })
}

export function runTests(slug: string, code: string) {
  return request<RunResult>('POST', `/api/questions/${slug}/run`, { code })
}

export function getBruteForce(slug: string) {
  return request<BruteForceState>('GET', `/api/questions/${slug}/brute-force`)
}

export function generateBruteForce(slug: string) {
  return request<BruteForceState>('POST', `/api/questions/${slug}/brute-force/generate`)
}

// Without confirmChanges, the backend refuses (409, with the list of changes) if any generated test's
// expected output would change.
export function saveBruteForce(slug: string, code: string, confirmChanges: boolean) {
  return request<{
    verified: boolean
    generated_tests_kept: number
    generated_tests_dropped: number
    generated_tests_changed: number
  }>('PUT', `/api/questions/${slug}/brute-force`, { code, confirm_changes: confirmChanges })
}

export function deleteTestCase(testCaseId: number) {
  return request<void>('DELETE', `/api/test-cases/${testCaseId}`)
}

export function getJobSummary() {
  return request<JobSummary>('GET', '/api/jobs')
}

export function generateAllBruteForces() {
  return request<{ queued: number }>('POST', '/api/brute-forces/generate-all')
}

export function cancelQueuedJobs() {
  return request<{ cancelled: number }>('POST', '/api/jobs/cancel-queued')
}

export function analyzeComplexity(slug: string, code: string) {
  return request<ComplexityAnalysis>('POST', `/api/questions/${slug}/complexity`, { code })
}

export type TimerMode = 'stopwatch' | 'interview'

export type Attempt = {
  id: number
  question_id: number
  mode: TimerMode
  time_limit_seconds: number | null
  started_at: number
  paused_at: number | null
  paused_seconds: number
  ended_at: number | null
  solved: boolean
  elapsed_seconds: number
}

export type Run = {
  id: number
  attempt_id: number | null
  code: string
  passed: number
  total: number
  elapsed_seconds: number | null
  created_at: number
}

export type History = {
  attempts: (Attempt & { runs: Run[] })[]
  other_runs: Run[]
}

export type Settings = {
  timer_mode: TimerMode
  interview_limit_seconds: Record<string, number>
}

export function getAttempt(slug: string) {
  return request<{ attempt: Attempt | null }>('GET', `/api/questions/${slug}/attempt`)
}

export function startAttempt(slug: string) {
  return request<{ attempt: Attempt }>('POST', `/api/questions/${slug}/attempt/start`)
}

export function pauseAttempt(slug: string) {
  return request<{ attempt: Attempt }>('POST', `/api/questions/${slug}/attempt/pause`)
}

export function resumeAttempt(slug: string) {
  return request<{ attempt: Attempt }>('POST', `/api/questions/${slug}/attempt/resume`)
}

export function resetAttempt(slug: string) {
  return request<{ attempt: Attempt }>('POST', `/api/questions/${slug}/attempt/reset`)
}

export function getHistory(slug: string) {
  return request<History>('GET', `/api/questions/${slug}/history`)
}

export function getSettings() {
  return request<Settings>('GET', '/api/settings')
}

export function saveSettings(timerMode: TimerMode) {
  return request<Settings>('PUT', '/api/settings', { timer_mode: timerMode })
}
