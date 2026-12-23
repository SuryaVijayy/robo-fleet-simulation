import { useEffect, useRef, useState } from 'react'
import { simulate, type Layout, type Point, type Run } from './api'
import WarehouseCanvas from './WarehouseCanvas'
import { play } from './playback'

const icons = {
  grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  tune: 'M3 6h4m4 0h10M3 18h10m4 0h4M7 4h4v4H7zM13 16h4v4h-4z',
  chart: 'M4 19V9m7 10V4m7 15v-7',
  reset: 'M3 4v6h6M4 10a8.5 8.5 0 1 1 .9 6',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3c-1 .5-1 1-1 2m0 3h.01',
  shelf: 'M3 4h18v16H3zM3 12h18M9 4v8m6 0v8',
  goal: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  start:
    'M12 21S4 14 4 9a8 8 0 0 1 16 0c0 5-8 12-8 12ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  pause: 'M8 5v14M16 5v14',
  play: 'M6 4l13 8-13 8z',
  close: 'M5 5l14 14M5 19L19 5',
}
function Icon({ name }: { name: keyof typeof icons }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill={name === 'play' ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth={name === 'pause' ? 4 : 1.9}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={icons[name]} />
    </svg>
  )
}
export const obstacles: Point[] = []
for (const x of [3, 7, 11, 15])
  for (const y of [2, 8, 14])
    for (let i = 0; i < 2; i++)
      for (let j = 0; j < 4; j++) obstacles.push([x + i, y + j])
const initial: Layout = {
  width: 20,
  height: 20,
  start: [1, 17],
  goal: [18, 2],
  obstacles,
}
type Mode = 'start' | 'goal' | 'shelf'
type State =
  | 'Ready'
  | 'Planning'
  | 'Running'
  | 'Paused'
  | 'Arrived'
  | 'Unreachable'
  | 'Error'
const same = (a: Point, b: Point) => a[0] === b[0] && a[1] === b[1]

function NumberField({
  label,
  value,
  set,
}: {
  label: string
  value: number
  set: (n: number) => void
}) {
  const [draft, change] = useState<string | null>(null)
  return (
    <input
      aria-label={label}
      type="number"
      step="1"
      value={draft ?? value}
      onChange={(e) => change(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === 'Enter') e.currentTarget.blur()
      }}
      onBlur={() => {
        if (draft !== null && draft !== '') set(Number(draft))
        change(null)
      }}
    />
  )
}

export default function App() {
  const [layout, setLayout] = useState(initial)
  const [run, setRun] = useState<Run | null>(null)
  const [state, status] = useState<State>('Ready')
  const [mode, tool] = useState<Mode>('shelf')
  const [tick, seek] = useState(0)
  const [speed, rate] = useState(1)
  const [message, notice] = useState('')
  const request = useRef<AbortController | null>(null)
  const guide = useRef<HTMLDialogElement>(null)
  const locked = ['Planning', 'Running', 'Paused'].includes(state)
  const length = run?.path_length ?? 0

  function reset() {
    request.current?.abort()
    setRun(null)
    seek(0)
    status('Ready')
    notice('')
  }
  async function plan(preview = false) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    notice('')
    status('Planning')
    seek(0)
    setRun(null)
    try {
      const result = await simulate(layout, controller.signal)
      if (controller.signal.aborted) return
      setRun(result)
      if (result.status === 'unreachable') {
        status('Unreachable')
        notice('No route. Open an aisle or move an endpoint.')
      } else
        status(preview ? 'Ready' : result.path_length ? 'Running' : 'Arrived')
    } catch (error) {
      if (!controller.signal.aborted) {
        status('Error')
        notice(
          error instanceof Error ? error.message : 'Request failed. Retry.',
        )
      }
    }
  }
  useEffect(() => {
    void plan(true)
    return () => request.current?.abort()
  }, [])
  useEffect(() => {
    if (state !== 'Running') return
    return play(tick, length, speed, (t) => {
      seek(t)
      if (t === length) status('Arrived')
    })
    // Capture the playhead only when starting, resuming or changing speed.
  }, [state, length, speed])
  function update(next: Layout) {
    const { width, height, start, goal, obstacles } = next
    if (
      ![width, height].every((n) => Number.isInteger(n) && n >= 1 && n <= 100)
    )
      return notice('Use whole grid dimensions from 1 to 100.')
    if (
      [start, goal, ...obstacles].some(
        ([x, y]) =>
          !Number.isInteger(x) ||
          !Number.isInteger(y) ||
          x < 0 ||
          y < 0 ||
          x >= width ||
          y >= height,
      )
    )
      return notice(
        'Keep all shelves and endpoints inside the grid. Coordinates begin at 0.',
      )
    if (obstacles.some((p) => same(start, p) || same(goal, p)))
      return notice('Start and goal require open floor.')
    reset()
    setLayout(next)
  }
  function edit(p: Point) {
    if (mode !== 'shelf') return update({ ...layout, [mode]: p })
    const filtered = layout.obstacles.filter((q) => !same(p, q))
    if (filtered.length === layout.obstacles.length) filtered.push(p)
    update({ ...layout, obstacles: filtered })
  }
  return (
    <>
      <header>
        <div className="bar">
          <svg width="33" height="36" viewBox="0 0 32 36" aria-hidden="true">
            <path
              fill="#ffbf39"
              d="M16 1 31 9 16 17 1 9zM1 13l13 7v15L1 27zM18 20l13-7v6l-13 7zM18 29l13-7v5l-13 8z"
            />
          </svg>
          <strong>RoboFleet</strong>
          <span>Warehouse simulator</span>
          <a className="switch" href="?mode=fleet">
            Fleet mode
          </a>
          <button onClick={() => guide.current?.showModal()}>
            <Icon name="help" />
            Guide
          </button>
        </div>
      </header>
      <main>
        <div className="heading">
          <h1>Single-robot navigation</h1>
          <span className="phase">Phase 01</span>
        </div>
        <div className="workspace">
          <section className="map">
            <div className="maphead">
              <h2>
                <Icon name="grid" />
                Warehouse floor
              </h2>
              <span className="dimensions">
                {layout.width} × {layout.height}
              </span>
              <span role="status" className={'status ' + state}>
                {state}
              </span>
            </div>
            <WarehouseCanvas
              {...{ layout, tick, edit, locked }}
              path={run?.path ?? []}
            />
            <div className="legend">
              <span>
                <i className="bot" />
                Robot
              </span>
              <span>
                <i className="target" />
                Goal
              </span>
              <span>
                <i className="rack" />
                Shelving
              </span>
              <span>
                <i className="line" />
                Route
              </span>
            </div>
          </section>
          <aside>
            <section className="controls">
              <h2>
                <Icon name="tune" />
                Configuration
              </h2>
              <fieldset disabled={locked}>
                <div className="pair">
                  Grid size{' '}
                  <label>
                    W
                    <NumberField
                      label="Width"
                      value={layout.width}
                      set={(width) => update({ ...layout, width })}
                    />
                  </label>
                  <label>
                    H
                    <NumberField
                      label="Height"
                      value={layout.height}
                      set={(height) => update({ ...layout, height })}
                    />
                  </label>
                </div>
                {(['start', 'goal'] as const).map((key) => (
                  <div className="pair" key={key}>
                    <span>
                      <i className={key} />
                      {key === 'start' ? 'Start' : 'Goal'}
                    </span>
                    {['X', 'Y'].map((axis, i) => (
                      <label key={axis}>
                        {axis}
                        <NumberField
                          label={key + ' ' + axis}
                          value={layout[key][i]}
                          set={(n) =>
                            update({
                              ...layout,
                              [key]: layout[key].map((v, j) =>
                                i === j ? n : v,
                              ),
                            })
                          }
                        />
                      </label>
                    ))}
                  </div>
                ))}
                <div className="tools">
                  {(['start', 'goal', 'shelf'] as const).map((t) => (
                    <button
                      key={t}
                      aria-label={'Edit ' + t}
                      aria-pressed={mode === t}
                      onClick={() => {
                        tool(t)
                        notice('')
                      }}
                    >
                      <Icon name={t} />
                      {t === 'shelf'
                        ? 'Shelves'
                        : t === 'goal'
                          ? 'Goal'
                          : 'Start'}
                    </button>
                  ))}
                </div>
                <div className="hint">
                  <small>
                    Click a cell to{' '}
                    {mode === 'shelf'
                      ? 'add or remove shelving.'
                      : 'move the ' + mode + '.'}
                  </small>
                  <button
                    disabled={!layout.obstacles.length}
                    onClick={() => update({ ...layout, obstacles: [] })}
                  >
                    Clear shelves
                  </button>
                </div>
              </fieldset>
              {message && <p role="alert">{message}</p>}
              <div className="speed">
                Playback speed{' '}
                <select
                  aria-label="Playback speed"
                  value={speed}
                  onChange={(e) => rate(Number(e.target.value))}
                >
                  {[0.5, 1, 2, 4].map((s) => (
                    <option value={s} key={s}>
                      {s}×
                    </option>
                  ))}
                </select>
              </div>
              <div className="actions">
                <button
                  className="primary"
                  disabled={state === 'Planning'}
                  onClick={() => {
                    if (state === 'Running') status('Paused')
                    else if (state === 'Paused') status('Running')
                    else if (state === 'Ready' && run)
                      status(length ? 'Running' : 'Arrived')
                    else void plan()
                  }}
                >
                  <Icon name={state === 'Running' ? 'pause' : 'play'} />
                  {state === 'Running'
                    ? 'Pause'
                    : state === 'Paused'
                      ? 'Resume'
                      : state === 'Planning'
                        ? 'Planning…'
                        : 'Start'}
                </button>
                <button onClick={reset}>
                  <Icon name="reset" />
                  Reset
                </button>
              </div>
            </section>
            <section className="metrics">
              <h2>
                <Icon name="chart" />
                Run metrics <b>A* · Manhattan</b>
              </h2>
              <div>
                Path length{' '}
                <strong>
                  {run?.path_length ?? '—'} <small>moves</small>
                </strong>
              </div>
              <div>
                Expanded nodes <strong>{run?.expanded_nodes ?? '—'}</strong>
              </div>
              <div>
                Computation time{' '}
                <strong>
                  {run ? run.computation_ms.toFixed(3) : '—'} <small>ms</small>
                </strong>
              </div>
            </section>
          </aside>
        </div>
      </main>
      <dialog ref={guide}>
        <h2>
          Navigation guide
          <button aria-label="Close" onClick={() => guide.current?.close()}>
            <Icon name="close" />
          </button>
        </h2>
        <p>
          Coordinates begin at (0, 0) in the top left. X increases right and Y
          increases down. Choose a tool and click the floor, or enter
          coordinates and press Enter. Move endpoints and remove outlying
          shelves before shrinking the grid.
        </p>
        <p>
          The initial dashed route previews the shortest path. After edits,
          press Start to compute a new route. Each move takes 250 ms at 1×.
          Pause preserves progress. Reset clears the run and keeps your layout.
        </p>
        <p>
          A* considers four directions. Its Manhattan estimate adds the
          horizontal and vertical distances remaining. Expanded nodes count
          cells whose neighbors were checked. Computation time measures Python
          search and route reconstruction only.
        </p>
      </dialog>
    </>
  )
}
