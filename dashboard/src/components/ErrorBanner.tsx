interface Props {
  message: string
}

export function ErrorBanner({ message }: Props) {
  return (
    <div className="flex items-center gap-2 px-3 py-2 bg-red/10 border border-red/30 rounded-lg text-red text-sm">
      <span>⚠</span>
      <span>{message}</span>
    </div>
  )
}
