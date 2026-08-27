import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  TimeScale,
} from 'chart.js'
import { Line } from 'react-chartjs-2'
import type { ObservedSeries, SimulateResponse } from '../lib/api'
import { OBSERVED_COLORS, SERIES_COLORS } from '../lib/api'

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  TimeScale,
)

interface PlotPanelProps {
  result: SimulateResponse | null
  observedData: ObservedSeries[]
  visibleVariables: Set<string>
}

export default function PlotPanel({
  result,
  observedData,
  visibleVariables,
}: PlotPanelProps) {
  if (!result && observedData.length === 0) {
    return (
      <div className="plot-container">
        <div className="empty-state">Run simulation to see results</div>
      </div>
    )
  }

  const datasets: Array<{
    label: string
    data: Array<{ x: number; y: number }>
    borderColor: string
    backgroundColor: string
    borderWidth: number
    pointRadius: number
    showLine: boolean
    borderDash?: number[]
  }> = []

  if (result) {
    let colorIdx = 0
    for (const [name, values] of Object.entries(result.variables)) {
      if (!visibleVariables.has(name)) continue
      const color = SERIES_COLORS[colorIdx % SERIES_COLORS.length]
      colorIdx++
      datasets.push({
        label: name,
        data: result.time.map((t, i) => ({ x: t, y: values[i] })),
        borderColor: color,
        backgroundColor: color,
        borderWidth: 2,
        pointRadius: 0,
        showLine: true,
      })
    }
  }

  observedData.forEach((series, idx) => {
    if (!visibleVariables.has(series.variable)) return
    const color = series.color || OBSERVED_COLORS[idx % OBSERVED_COLORS.length]
    datasets.push({
      label: series.label || `${series.variable} (observed)`,
      data: series.points.map((p) => ({ x: p.time, y: p.value })),
      borderColor: color,
      backgroundColor: color,
      borderWidth: 0,
      pointRadius: 5,
      showLine: false,
      borderDash: [4, 4],
    })
  })

  const chartData = { datasets }

  return (
    <div className="plot-container">
      <Line
        data={chartData}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { position: 'top' },
            title: {
              display: true,
              text: 'Simulation Results',
              font: { size: 14, weight: 'normal' },
            },
          },
          scales: {
            x: {
              type: 'linear',
              title: { display: true, text: 'TIME' },
            },
            y: {
              title: { display: true, text: 'Value' },
            },
          },
        }}
      />
    </div>
  )
}
