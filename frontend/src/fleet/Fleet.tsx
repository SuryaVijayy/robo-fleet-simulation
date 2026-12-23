import { useState, useEffect, useRef } from 'react'
import { obstacles } from '../App'
import { play } from '../playback'
import MapView, { colors } from './Map'
import { compute, download, type Result } from './api'

const defaults = {
  size: 4,
  count: 20,
  seed: 42,
  ticks: 300,
  policy: 'fifo',
  obstacles,
}
const labels = [
  ['delivered', 'Delivered'],
  ['throughput', 'Orders / tick'],
  ['utilization', 'Utilization'],
  ['mean', 'Mean ticks'],
  ['p95', 'P95 ticks'],
  ['distance', 'Moves'],
  ['wait', 'Wait ticks'],
  ['deadlock', 'Deadlocks'],
]
const policies: Record<string, string> = {
  fifo: 'FIFO',
  nearest: 'Nearest available',
  batch: 'Minimum cost',
}
function show(key: string, n: number | null) {
  if (n === null) return '—'
  if (key === 'utilization') return (n * 100).toFixed(1) + '%'
  return key === 'throughput' ? n.toFixed(3) : key === 'mean' ? n.toFixed(1) : n
}

export default function Fleet() {
  const [data, set] = useState<Result>()
  const [running, start] = useState(false)
  const [busy, loading] = useState(false)
  const [error, fail] = useState('')
  const [tick, seek] = useState(0)
  const [speed, rate] = useState(1)
  const [selected, choose] = useState(0)
  const [custom, edit] = useState('')
  const [advanced, expand] = useState(false)
  const request = useRef<AbortController | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  function reset() {
    request.current?.abort()
    start(false)
    seek(0)
    loading(false)
    fail('')
  }
  async function load(input: unknown) {
    reset()
    const controller = new AbortController()
    request.current = controller
    loading(true)
    try {
      const result = await compute(input, controller.signal)
      if (!controller.signal.aborted) {
        choose(0)
        set(result)
        dialog.current?.close()
      }
    } catch (e) {
      if (!controller.signal.aborted)
        fail(e instanceof Error ? e.message : 'Request failed')
    } finally {
      if (!controller.signal.aborted) loading(false)
    }
  }
  useEffect(() => {
    void load(defaults)
    return () => request.current?.abort()
  }, [])
  useEffect(() => {
    if (!running || !data) return
    return play(tick, data.elapsed, speed, (t) => {
      seek(t)
      if (t === data.elapsed) start(false)
    })
  }, [data, running, speed])
  const t = Math.floor(tick)
  const frame = data?.frames[t]
  const robot = frame?.robots[selected]
  const task = data?.inputs.orders.find((o) => o.id === robot?.task)
  const end = t === data?.elapsed
  const state = busy
    ? 'Planning'
    : running
      ? 'Running'
      : end
        ? data?.stop.replaceAll('_', ' ')
        : tick
          ? 'Paused'
          : 'Ready'
  const inputs = data?.inputs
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
          <a className="switch" href="?mode=operations">
            Operations
          </a>
          <a className="switch" href="?mode=single">
            Single robot
          </a>
        </div>
      </header>
      <main className="fleet">
        <div className="heading">
          <h1>Fleet orchestration</h1>
          <span className="phase">Phase 02</span>
          <button
            className="configure"
            onClick={() => {
              start(false)
              fail('')
              expand(false)
              edit(JSON.stringify(inputs ?? defaults, null, 2))
              dialog.current?.showModal()
            }}
          >
            Configure
          </button>
        </div>
        {error && !dialog.current?.open && <p role="alert">{error}</p>}
        {busy && (
          <p role="status">
            Planning fleet movement… <button onClick={reset}>Cancel</button>
          </p>
        )}
        {data && frame && inputs && robot && (
          <>
            <section className="strip">
              {labels.map(([key, label]) => (
                <div key={key}>
                  {label}
                  <strong>
                    {show(key, frame.metrics[key])}
                    {key === 'delivered' && (
                      <small> / {inputs.orders.length}</small>
                    )}
                  </strong>
                </div>
              ))}
            </section>
            <div className="workspace">
              <section className="map">
                <div className="maphead">
                  <h2>Warehouse floor</h2>
                  <span className="dimensions">
                    {inputs.width} × {inputs.height}
                  </span>
                  <span className={'status ' + state} role="status">
                    {state}
                  </span>
                </div>
                <div className="floor">
                  <MapView {...{ data, tick, selected, choose }} />
                </div>
                <div className="legend">
                  <span>
                    <i
                      className="line"
                      style={{ borderColor: colors[selected] }}
                    />
                    Upcoming route
                  </span>
                  <span>
                    <b>P</b>Pickup
                  </span>
                  <span>
                    <b>D</b>Delivery
                  </span>
                </div>
                <div className="transport">
                  <input
                    type="range"
                    min="0"
                    max={data.elapsed}
                    value={t}
                    aria-label="Simulation tick"
                    onChange={(e) => {
                      start(false)
                      seek(+e.target.value)
                    }}
                  />
                  <button
                    className="configure"
                    disabled={!data.elapsed || busy}
                    onClick={() => {
                      if (end) seek(0)
                      start(!running)
                    }}
                  >
                    {running
                      ? 'Pause'
                      : end
                        ? 'Replay'
                        : tick
                          ? 'Resume'
                          : 'Start'}
                  </button>
                  <button onClick={reset}>Reset</button>
                  <span>
                    Tick {t} / {data.elapsed}
                  </span>
                  <select
                    aria-label="Playback speed"
                    value={speed}
                    onChange={(e) => rate(+e.target.value)}
                  >
                    {[0.5, 1, 2, 4, 8, 16].map((n) => (
                      <option key={n} value={n}>
                        {n}×
                      </option>
                    ))}
                  </select>
                </div>
              </section>
              <aside>
                <section className="roster">
                  <h2>
                    Robots <small>{inputs.robots.length} total</small>
                  </h2>
                  <div className="rosterlist">
                    {frame.robots.map((r, i) => (
                      <button
                        key={r.id}
                        aria-pressed={i === selected}
                        onClick={() => choose(i)}
                      >
                        <b style={{ background: colors[i] }}>{i + 1}</b>
                        <strong>{r.id}</strong>
                        <span>{r.task ?? '—'}</span>
                        <em>{r.state}</em>
                      </button>
                    ))}
                  </div>
                  <div className="task">
                    <strong>{robot.id}</strong> ·{' '}
                    {task
                      ? robot.loaded
                        ? 'Delivering ' + task.id
                        : 'Collecting ' + task.id
                      : 'No active order'}
                    {task && (
                      <div>
                        Pickup ({task.pickup.join(', ')}) · Delivery (
                        {task.delivery.join(', ')})
                      </div>
                    )}
                    <small>
                      Dashed path shows recorded movement for the selected
                      order.
                    </small>
                  </div>
                </section>
                <section className="summary">
                  <h2>
                    Experiment <small>Seed {inputs.seed}</small>
                  </h2>
                  <p>
                    {policies[inputs.policy]} · {inputs.orders.length} orders ·{' '}
                    {inputs.ticks} tick limit
                  </p>
                  <p>
                    {frame.metrics.queued} queued · {frame.metrics.active}{' '}
                    active · {frame.metrics.failed} failed
                  </p>
                  <p>
                    {frame.metrics.stall} stalls · {frame.metrics.retry} retries
                    · {frame.metrics.exhausted} exhausted
                  </p>
                  <details>
                    <summary>Event log through tick {t}</summary>
                    <ol>
                      {data.events
                        .filter((e) => e.tick <= t)
                        .reverse()
                        .map((e, i) => (
                          <li key={i}>
                            {e.tick} · {e.robot} {e.kind} {e.task} {e.detail}
                          </li>
                        ))}
                    </ol>
                  </details>
                  <details>
                    <summary>Final results &amp; exports</summary>
                    <p>
                      {data.stop.replaceAll('_', ' ')} ·{' '}
                      {data.frames[data.elapsed].metrics.delivered} delivered by
                      tick {data.elapsed}
                    </p>
                    <p>
                      {data.limits.search.toLocaleString()} expansions per
                      search ·{' '}
                      {[
                        'budget',
                        'blocked',
                        'disconnected',
                        'work_limit',
                      ].reduce(
                        (sum, key) => sum + (data.searches[key] ?? 0),
                        0,
                      )}{' '}
                      failed searches · {data.searches.partial ?? 0} partial
                      routes
                    </p>
                    <div className="downloads">
                      {['json', 'run', 'robots', 'tasks'].map((k) => (
                        <button key={k} onClick={() => download(data, k)}>
                          {k === 'json' ? 'Experiment JSON' : k + ' CSV'}
                        </button>
                      ))}
                    </div>
                  </details>
                </section>
              </aside>
            </div>
          </>
        )}
        <dialog ref={dialog} onCancel={reset}>
          <form
            key={JSON.stringify(inputs)}
            onSubmit={(e) => {
              e.preventDefault()
              const fields = new FormData(e.currentTarget)
              if (advanced) {
                try {
                  void load(JSON.parse(custom))
                } catch {
                  fail('Enter valid JSON.')
                }
              } else
                void load({
                  ...defaults,
                  ...Object.fromEntries(
                    [...fields.entries()].map(([k, v]) => [
                      k,
                      k === 'policy' ? v : Number(v),
                    ]),
                  ),
                })
            }}
          >
            <h2>Configure experiment</h2>
            <p>
              Generate a seeded workload on the 20 × 20 floor or specify exact
              starts and orders. Choose 1–100 robots. Above 16, each search has
              a 300-expansion budget. Crowded aisles can reduce throughput.
            </p>
            <label>
              <input
                type="checkbox"
                checked={advanced}
                onChange={(e) => expand(e.target.checked)}
              />{' '}
              Use explicit scenario JSON
            </label>
            {advanced ? (
              <textarea
                aria-label="Scenario JSON"
                rows={14}
                value={custom}
                onChange={(e) => edit(e.target.value)}
              />
            ) : (
              <>
                {(
                  [
                    ['size', 'Robots', 1, 100, inputs?.robots.length ?? 4],
                    ['count', 'Orders', 1, 100, inputs?.orders.length ?? 20],
                    [
                      'seed',
                      'Seed',
                      -2147483648,
                      2147483647,
                      inputs?.seed ?? 42,
                    ],
                    ['ticks', 'Tick limit', 1, 1000, inputs?.ticks ?? 300],
                  ] as const
                ).map(([name, label, min, max, value]) => (
                  <label key={name}>
                    {label}
                    <input
                      name={name}
                      type="number"
                      min={min}
                      max={max}
                      required
                      defaultValue={value}
                    />
                  </label>
                ))}
                <label>
                  Allocation
                  <select name="policy" defaultValue={inputs?.policy}>
                    {Object.entries(policies).map(([key, value]) => (
                      <option key={key} value={key}>
                        {value}
                      </option>
                    ))}
                  </select>
                </label>
              </>
            )}
            {error && <p role="alert">{error}</p>}
            <div className="actions">
              <button
                type="button"
                onClick={() => {
                  reset()
                  dialog.current?.close()
                }}
              >
                Cancel
              </button>
              <button className="primary" disabled={busy}>
                {busy ? 'Planning…' : 'Plan run'}
              </button>
            </div>
          </form>
        </dialog>
      </main>
    </>
  )
}
