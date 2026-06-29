import { widgets, GRID_COLS } from './config/dashboard'
import { Widget } from './components/Widget'

export default function App() {
  return (
    <div
      className="min-h-screen bg-base p-5"
      style={{
        display: 'grid',
        gridTemplateColumns: `repeat(${GRID_COLS}, 1fr)`,
        gap: '1rem',
        alignItems: 'start',
      }}
    >
      {widgets.map(config => (
        <Widget key={config.id} config={config} />
      ))}
    </div>
  )
}
