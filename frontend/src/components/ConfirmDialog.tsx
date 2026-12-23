import { useEffect, type ReactNode } from 'react'

type Props = {
  title: string
  message: string
  confirmLabel: string
  danger?: boolean
  onConfirm: () => void
  onCancel: () => void
  children?: ReactNode
}

export default function ConfirmDialog({ title, message, confirmLabel, danger = false, onConfirm, onCancel, children }: Props) {
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onCancel()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onCancel])

  // Clicks are stopped here so a confirm shown on top of another dialog doesn't close that dialog too.
  return (
    <div
      className="dialog-backdrop confirm-backdrop"
      onClick={(event) => {
        event.stopPropagation()
        onCancel()
      }}
    >
      <div className="dialog confirm-dialog" role="alertdialog" onClick={(event) => event.stopPropagation()}>
        <h2>{title}</h2>
        <p>{message}</p>
        {children}
        <div className="dialog-actions confirm-actions">
          {/* Cancel gets focus, so pressing Enter by accident never confirms. */}
          <button onClick={onCancel} autoFocus>
            Cancel
          </button>
          <button className={danger ? 'danger' : 'primary'} onClick={onConfirm}>
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  )
}
