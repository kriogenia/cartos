import { useState, useEffect } from 'react'
import type { Report, Period } from '../types/api'

interface State {
  data: Report | null
  loading: boolean
  error: string | null
}

export function useReport(name: string, period: Period): State {
  const [state, setState] = useState<State>({ data: null, loading: true, error: null })

  useEffect(() => {
    setState(s => ({ ...s, loading: true, error: null }))
    fetch(`/api/v1/portfolio/${name}/report?period=${period}&limit=49`)
      .then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.json() as Promise<Report>
      })
      .then(data => setState({ data, loading: false, error: null }))
      .catch((e: Error) => setState({ data: null, loading: false, error: e.message }))
  }, [name, period])

  return state
}
