import { useCallback, useEffect, useMemo, useState } from 'react'
import DataPanel from './components/DataPanel'
import ParameterSliders from './components/ParameterSliders'
import PlotPanel from './components/PlotPanel'
import {
  fetchExamples,
  METHODS,
  simulate,
  type ExampleModel,
  type IntegrationMethod,
  type ObservedSeries,
  type SimulateResponse,
} from './lib/api'

const DEFAULT_EQUATIONS = `METHOD RK4
STARTTIME = 0
STOPTIME = 10
DT = 0.05

k = 0.3

INIT A = 100
d/dt(A) = -k * A

DISPLAY A, k`

export default function App() {
  const [equations, setEquations] = useState(DEFAULT_EQUATIONS)
  const [method, setMethod] = useState<IntegrationMethod>('RK4')
  const [examples, setExamples] = useState<ExampleModel[]>([])
  const [selectedExample, setSelectedExample] = useState('')
  const [result, setResult] = useState<SimulateResponse | null>(null)
  const [paramOverrides, setParamOverrides] = useState<Record<string, number>>({})
  const [observedData, setObservedData] = useState<ObservedSeries[]>([])
  const [visibleVariables, setVisibleVariables] = useState<Set<string>>(new Set())
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('Ready')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchExamples()
      .then(setExamples)
      .catch(() => setStatus('Could not load examples'))
  }, [])

  const availableVariables = useMemo(() => {
    const names = new Set<string>()
    if (result) {
      Object.keys(result.variables).forEach((k) => names.add(k))
    }
    observedData.forEach((s) => names.add(s.variable))
    if (names.size === 0) {
      const displayMatch = equations.match(/DISPLAY\s+(.+)/i)
      if (displayMatch) {
        displayMatch[1].split(',').forEach((n) => names.add(n.trim()))
      }
    }
    return Array.from(names)
  }, [result, observedData, equations])

  useEffect(() => {
    if (availableVariables.length > 0 && visibleVariables.size === 0) {
      setVisibleVariables(new Set(availableVariables))
    }
  }, [availableVariables, visibleVariables.size])

  const runSimulation = useCallback(async () => {
    setLoading(true)
    setError(null)
    setStatus('Running...')
    try {
      const res = await simulate(equations, method, paramOverrides)
      setResult(res)
      setParamOverrides((prev) => {
        const next = { ...prev }
        for (const [k, v] of Object.entries(res.parameters)) {
          if (!(k in next) && !isBuiltin(k)) next[k] = v
        }
        return next
      })
      const vars = new Set(Object.keys(res.variables))
      observedData.forEach((s) => vars.add(s.variable))
      setVisibleVariables(vars)
      setStatus(`Done — ${res.method}, ${res.time.length} points`)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Simulation failed'
      setError(msg)
      setStatus('Error')
    } finally {
      setLoading(false)
    }
  }, [equations, method, paramOverrides, observedData])

  const loadExample = (id: string) => {
    const ex = examples.find((e) => e.id === id)
    if (ex) {
      setEquations(ex.equations)
      setSelectedExample(id)
      setParamOverrides({})
      setResult(null)
      setStatus(`Loaded: ${ex.name}`)
    }
  }

  const toggleVariable = (name: string) => {
    setVisibleVariables((prev) => {
      const next = new Set(prev)
      if (next.has(name)) next.delete(name)
      else next.add(name)
      return next
    })
  }

  const handleAddSeries = (series: ObservedSeries) => {
    setObservedData((prev) => [...prev, series])
    setVisibleVariables((prev) => new Set([...prev, series.variable]))
  }

  const handleRemoveSeries = (index: number) => {
    setObservedData((prev) => prev.filter((_, i) => i !== index))
  }

  const handleAddManualPoint = (variable: string, time: number, value: number) => {
    setObservedData((prev) => {
      const existing = prev.find((s) => s.variable === variable)
      if (existing) {
        return prev.map((s) =>
          s.variable === variable
            ? {
                ...s,
                points: [...s.points, { time, value }].sort((a, b) => a.time - b.time),
              }
            : s,
        )
      }
      return [
        ...prev,
        {
          variable,
          points: [{ time, value }],
          label: `${variable} (observed)`,
        },
      ]
    })
    setVisibleVariables((prev) => new Set([...prev, variable]))
  }

  const parameters = result?.parameters ?? {}

  return (
    <div className="app">
      <header className="toolbar">
        <h1>Madonna Web</h1>
        <div className="toolbar-group">
          <label htmlFor="example-select">Example</label>
          <select
            id="example-select"
            value={selectedExample}
            onChange={(e) => loadExample(e.target.value)}
          >
            <option value="">— Select —</option>
            {examples.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.name}
              </option>
            ))}
          </select>
        </div>
        <div className="toolbar-group">
          <label htmlFor="method-select">Method</label>
          <select
            id="method-select"
            value={method}
            onChange={(e) => setMethod(e.target.value as IntegrationMethod)}
          >
            {METHODS.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
        <button
          type="button"
          className="primary"
          onClick={runSimulation}
          disabled={loading}
        >
          {loading ? 'Running...' : 'Run'}
        </button>
      </header>

      <div className="main">
        <section className="panel">
          <div className="panel-header">Equations</div>
          <textarea
            className="equation-editor"
            value={equations}
            onChange={(e) => setEquations(e.target.value)}
            spellCheck={false}
          />
        </section>

        <section className="panel">
          <div className="panel-header">Graph</div>
          {availableVariables.length > 0 && (
            <div className="variable-toggles">
              {availableVariables.map((name) => (
                <label key={name}>
                  <input
                    type="checkbox"
                    checked={visibleVariables.has(name)}
                    onChange={() => toggleVariable(name)}
                  />
                  {name}
                </label>
              ))}
            </div>
          )}
          <PlotPanel
            result={result}
            observedData={observedData}
            visibleVariables={visibleVariables}
          />
        </section>
      </div>

      <div className="bottom-panels">
        <div className="params-panel">
          <div className="panel-header" style={{ margin: '-0.5rem -0.75rem 0.5rem', padding: '0.5rem 0.75rem' }}>
            Parameters
          </div>
          <ParameterSliders
            parameters={parameters}
            overrides={paramOverrides}
            onChange={(name, value) =>
              setParamOverrides((prev) => ({ ...prev, [name]: value }))
            }
          />
        </div>
        <DataPanel
          observedData={observedData}
          availableVariables={availableVariables.length > 0 ? availableVariables : ['y', 'A', 'N']}
          onAddSeries={handleAddSeries}
          onRemoveSeries={handleRemoveSeries}
          onAddManualPoint={handleAddManualPoint}
        />
      </div>

      <footer className={`status-bar ${error ? 'error' : ''}`}>
        {error || status}
      </footer>
    </div>
  )
}

function isBuiltin(name: string): boolean {
  return [
    'STARTTIME',
    'STOPTIME',
    'DT',
    'DTMIN',
    'DTMAX',
    'TOLERANCE',
    'DTOUT',
    'ROOTTOL',
  ].includes(name.toUpperCase())
}
