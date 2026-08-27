import { useRef, useState } from 'react'
import type { ObservedSeries } from '../lib/api'
import { OBSERVED_COLORS } from '../lib/api'

interface DataPanelProps {
  observedData: ObservedSeries[]
  availableVariables: string[]
  onAddSeries: (series: ObservedSeries) => void
  onRemoveSeries: (index: number) => void
  onAddManualPoint: (variable: string, time: number, value: number) => void
}

export default function DataPanel({
  observedData,
  availableVariables,
  onAddSeries,
  onRemoveSeries,
  onAddManualPoint,
}: DataPanelProps) {
  const fileRef = useRef<HTMLInputElement>(null)
  const [variable, setVariable] = useState(availableVariables[0] || 'y')
  const [manualTime, setManualTime] = useState('0')
  const [manualValue, setManualValue] = useState('0')
  const [error, setError] = useState<string | null>(null)

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError(null)
    try {
      const text = await file.text()
      const points = parseCsv(text)
      if (points.length === 0) throw new Error('No valid points found')
      onAddSeries({
        variable,
        points,
        color: OBSERVED_COLORS[observedData.length % OBSERVED_COLORS.length],
        label: `${variable} (observed)`,
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed')
    }
    if (fileRef.current) fileRef.current.value = ''
  }

  const handleManualAdd = () => {
    const t = parseFloat(manualTime)
    const v = parseFloat(manualValue)
    if (Number.isNaN(t) || Number.isNaN(v)) {
      setError('Invalid time or value')
      return
    }
    setError(null)
    onAddManualPoint(variable, t, v)
    setManualTime(String(t + 1))
  }

  return (
    <div className="data-panel">
      <h3>Observed Data</h3>
      <div className="data-actions">
        <select value={variable} onChange={(e) => setVariable(e.target.value)}>
          {availableVariables.map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
          {!availableVariables.includes(variable) && (
            <option value={variable}>{variable}</option>
          )}
        </select>
        <button type="button" onClick={() => fileRef.current?.click()}>
          Upload CSV
        </button>
        <input
          ref={fileRef}
          type="file"
          accept=".csv,.txt,.tsv"
          style={{ display: 'none' }}
          onChange={handleFile}
        />
        <input
          type="number"
          placeholder="Time"
          value={manualTime}
          onChange={(e) => setManualTime(e.target.value)}
          style={{ width: 70 }}
        />
        <input
          type="number"
          placeholder="Value"
          value={manualValue}
          onChange={(e) => setManualValue(e.target.value)}
          style={{ width: 70 }}
        />
        <button type="button" onClick={handleManualAdd}>
          Add Point
        </button>
      </div>
      {error && <p style={{ color: 'var(--error)', fontSize: '0.75rem' }}>{error}</p>}
      <ul className="data-series-list">
        {observedData.map((series, idx) => (
          <li key={`${series.variable}-${idx}`}>
            <span
              className="series-swatch"
              style={{ background: series.color || OBSERVED_COLORS[idx % OBSERVED_COLORS.length] }}
            />
            <span>
              {series.label || series.variable}: {series.points.length} points
            </span>
            <button
              type="button"
              onClick={() => onRemoveSeries(idx)}
              style={{ marginLeft: 'auto', fontSize: '0.7rem' }}
            >
              Remove
            </button>
          </li>
        ))}
        {observedData.length === 0 && (
          <li style={{ color: 'var(--text-muted)' }}>No observed data yet</li>
        )}
      </ul>
    </div>
  )
}

function parseCsv(text: string): Array<{ time: number; value: number }> {
  const lines = text.trim().split(/\r?\n/)
  const points: Array<{ time: number; value: number }> = []
  let start = 0

  const first = lines[0]?.split(/[,\t]/)
  if (first && first.length >= 2) {
    const a = parseFloat(first[0])
    const b = parseFloat(first[1])
    if (Number.isNaN(a) || Number.isNaN(b)) start = 1
  }

  for (let i = start; i < lines.length; i++) {
    const parts = lines[i].split(/[,\t]/).map((p) => p.trim())
    if (parts.length >= 2) {
      const time = parseFloat(parts[0])
      const value = parseFloat(parts[1])
      if (!Number.isNaN(time) && !Number.isNaN(value)) {
        points.push({ time, value })
      }
    }
  }
  return points.sort((a, b) => a.time - b.time)
}
