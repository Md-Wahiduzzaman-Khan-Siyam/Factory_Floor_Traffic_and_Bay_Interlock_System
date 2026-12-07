export default function ErrorBanner({ message, onDismiss, disabled }) {
  return (
    <div className="error-banner" role="alert">
      <span className="error-symbol" aria-hidden="true">!</span>
      <div>
        <strong>Connection or request error</strong>
        <p>{message}</p>
      </div>
      <button
        className="error-dismiss"
        onClick={onDismiss}
        aria-label="Dismiss error"
        disabled={disabled}
      >
        ×
      </button>
    </div>
  );
}
