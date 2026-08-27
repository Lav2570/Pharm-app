export interface ObservedPoint {
  time: number
  value: number
}

export interface ObservedSeries {
  variable: string
  points: ObservedPoint[]
  color?: string
  label?: string
}

export interface SimulateResponse {
  time: number[]
  variables: Record<string, number[]>
  parameters: Record<string, number>
  method: string
  state_names: string[]
  display_names: string[] | null
  messages: string[]
}

export interface ExampleModel {
  id: string
  name: string
  description: string
  equations: string
}

const API_BASE = '/api'

export async function fetchExamples(): Promise<ExampleModel[]> {
  const res = await fetch(`${API_BASE}/examples`)
  if (!res.ok) throw new Error('Failed to load examples')
  const data = await res.json()
  return data.examples
}

export async function simulate(
  equations: string,
  method: string,
  parameterOverrides: Record<string, number>,
  variablesToPlot?: string[],
): Promise<SimulateResponse> {
  const res = await fetch(`${API_BASE}/simulate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      equations,
      method,
      parameter_overrides: parameterOverrides,
      variables_to_plot: variablesToPlot,
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Simulation failed')
  }
  return res.json()
}

export async function parseEquations(equations: string) {
  const res = await fetch(`${API_BASE}/parse`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ equations }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Parse failed')
  }
  return res.json()
}

export async function uploadObservedData(
  file: File,
  variable: string,
): Promise<ObservedSeries> {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(
    `${API_BASE}/upload-data?variable=${encodeURIComponent(variable)}`,
    { method: 'POST', body: form },
  )
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Upload failed')
  }
  return res.json()
}

export const METHODS = ['Euler', 'RK2', 'RK4', 'Auto', 'Stiff'] as const
export type IntegrationMethod = (typeof METHODS)[number]

export const SERIES_COLORS = [
  '#2563eb',
  '#dc2626',
  '#16a34a',
  '#9333ea',
  '#ea580c',
  '#0891b2',
  '#ca8a04',
  '#be185d',
]

export const OBSERVED_COLORS = [
  '#f97316',
  '#e11d48',
  '#84cc16',
  '#06b6d4',
  '#a855f7',
  '#f59e0b',
]
