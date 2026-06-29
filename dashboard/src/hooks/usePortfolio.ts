import { useState, useEffect } from 'react'
import type { Portfolio } from '../types/api'

interface State {
  data: Portfolio | null
  loading: boolean
  error: string | null
}

export function usePortfolio(name: string): State {
  const [state, setState] = useState<State>({ data: null, loading: true, error: null })

  useEffect(() => {
    setState(s => ({ ...s, loading: true, error: null }))
    fetch(`/api/v1/portfolio/${name}`)
      .then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.json() as Promise<Portfolio>
      })
      .then(data => setState({ data, loading: false, error: null }))
      .catch((e: Error) => setState({ data: null, loading: false, error: e.message }))
  }, [name])

  return state
}
