export function LoadingSpinner() {
  return (
    <div className="flex items-center justify-center h-full min-h-16">
      <div className="w-6 h-6 border-2 border-surface2 border-t-mauve rounded-full animate-spin" />
    </div>
  )
}
