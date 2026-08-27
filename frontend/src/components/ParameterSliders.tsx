interface ParameterSlidersProps {
  parameters: Record<string, number>
  overrides: Record<string, number>
  onChange: (name: string, value: number) => void
}

const BUILTIN_PARAMS = new Set([
  'STARTTIME',
  'STOPTIME',
  'DT',
  'DTMIN',
  'DTMAX',
  'TOLERANCE',
  'DTOUT',
  'ROOTTOL',
])

export default function ParameterSliders({
  parameters,
  overrides,
  onChange,
}: ParameterSlidersProps) {
  const modelParams = Object.entries(parameters).filter(
    ([k]) => !BUILTIN_PARAMS.has(k.toUpperCase()),
  )

  if (modelParams.length === 0) {
    return <p style={{ fontSize: '0.8rem', color: '#57534e' }}>No model parameters</p>
  }

  return (
    <>
      {modelParams.map(([name, defaultVal]) => {
        const val = overrides[name] ?? defaultVal
        const abs = Math.abs(val) || 1
        const min = val >= 0 ? 0 : val - abs * 2
        const max = val + abs * 2
        const step = abs < 0.01 ? abs / 100 : abs / 50

        return (
          <div key={name} className="param-slider">
            <label>
              <span>{name}</span>
              <span>{val.toPrecision(4)}</span>
            </label>
            <input
              type="range"
              min={min}
              max={max}
              step={step}
              value={val}
              onChange={(e) => onChange(name, parseFloat(e.target.value))}
            />
          </div>
        )
      })}
    </>
  )
}
