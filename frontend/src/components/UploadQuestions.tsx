import { useEffect, useRef, useState } from 'react'
import { ApiError, uploadQuestion, type SkippedExample } from '../api'

type UploadResult = {
  fileName: string
  slug?: string
  testsAdded?: number
  skipped?: SkippedExample[]
  errors?: string[]
}

async function uploadFiles(files: File[]) {
  const results: UploadResult[] = []
  for (const file of files) {
    try {
      const response = await uploadQuestion(await file.text())
      results.push({
        fileName: file.name,
        slug: response.slug,
        testsAdded: response.tests_added,
        skipped: response.skipped_examples,
      })
    } catch (error) {
      const errors = error instanceof ApiError ? error.errors : [(error as Error).message]
      results.push({ fileName: file.name, errors })
    }
  }
  return results
}

export default function UploadQuestions({ onUploaded }: { onUploaded: () => void }) {
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [results, setResults] = useState<UploadResult[] | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  async function handleFiles(files: File[]) {
    if (files.length === 0) {
      return
    }
    setUploading(true)
    const uploadResults = await uploadFiles(files)
    setUploading(false)
    setResults(uploadResults)
    onUploaded()
  }

  // Drops are accepted anywhere on the page, so the listeners live on window. They're attached once
  // and call the latest handleFiles through this ref.
  const handleFilesRef = useRef(handleFiles)
  useEffect(() => {
    handleFilesRef.current = handleFiles
  })
  useEffect(() => {
    function handleDragOver(event: DragEvent) {
      event.preventDefault()
      setDragging(true)
    }
    function handleDragLeave(event: DragEvent) {
      if (event.relatedTarget === null) {
        setDragging(false)
      }
    }
    function handleDrop(event: DragEvent) {
      event.preventDefault()
      setDragging(false)
      handleFilesRef.current([...(event.dataTransfer?.files ?? [])])
    }
    window.addEventListener('dragover', handleDragOver)
    window.addEventListener('dragleave', handleDragLeave)
    window.addEventListener('drop', handleDrop)
    return () => {
      window.removeEventListener('dragover', handleDragOver)
      window.removeEventListener('dragleave', handleDragLeave)
      window.removeEventListener('drop', handleDrop)
    }
  }, [])

  return (
    <>
      <button onClick={() => fileInput.current?.click()} disabled={uploading}>
        {uploading ? 'Uploading…' : 'Upload'}
      </button>
      <input
        ref={fileInput}
        type="file"
        accept=".json,application/json"
        multiple
        hidden
        onChange={(event) => {
          handleFiles([...(event.target.files ?? [])])
          event.target.value = ''
        }}
      />

      {dragging && <div className="drop-overlay">Drop question JSON files to add them</div>}

      {results && (
        <div className="dialog-backdrop" onClick={() => setResults(null)}>
          <div className="dialog" onClick={(event) => event.stopPropagation()}>
            <div className="dialog-header">
              <h2>Upload results</h2>
              <button onClick={() => setResults(null)}>Close</button>
            </div>
            {results.map((result) => (
              <div key={result.fileName} className="upload-result">
                <strong>{result.fileName}</strong>
                {result.errors ? (
                  <ul className="error-text">
                    {result.errors.map((error) => (
                      <li key={error}>{error}</li>
                    ))}
                  </ul>
                ) : (
                  <>
                    <p className="pass">
                      Added "{result.slug}" with {result.testsAdded} tests. A brute force is queued.
                    </p>
                    {result.skipped && result.skipped.length > 0 && (
                      <ul className="muted">
                        {result.skipped.map((skipped) => (
                          <li key={skipped.example_num}>
                            Example {skipped.example_num} skipped: {skipped.reason}
                          </li>
                        ))}
                      </ul>
                    )}
                  </>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </>
  )
}
