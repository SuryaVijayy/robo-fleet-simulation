import { useEffect, useState, useRef } from 'react'
import { play } from '../playback'
import { colors } from '../fleet/Map'
import {
  initial,
  resize,
  request,
  save,
  type Result,
  type Batch,
  type Setup,
  type Profile,
} from './model'
import Floor from './Floor'
import './style.css'
const metrics = {
  generated: 'Generated',
  completed: 'Completed',
  outstanding: 'Backlog',
  orders_per_hour: 'Orders / h',
  availability: 'Availability',
  utilization: 'Utilization',
  charge_queue: 'Charge queue',
  failures: 'Failures',
}
const units: Record<string, string> = {
  width_m: 'Width (m)',
  length_m: 'Length (m)',
  speed_m_s: 'Speed (m/s)',
  variability: 'Speed spread (0–0.95)',
  payload_kg: 'Payload (kg)',
  capacity_wh: 'Battery (Wh)',
  move_wh_s: 'Moving (Wh/s)',
  idle_wh_s: 'Idle (Wh/s)',
  charge_wh_s: 'Charging (Wh/s)',
  mtbf_s: 'MTBF (s, 0 disables)',
  mttr_s: 'MTTR (s)',
}
function fmt(v: number | null) {
  return v == null ? '—' : Number(v.toFixed(3))
}
function Downloads({ data }: { data: Result | Batch }) {
  return (
    <div className="downloads">
      {['json', ...Object.keys(data.csv)].map((k) => (
        <button key={k} onClick={() => save(data, k)}>
          {k === 'json' ? 'Results JSON' : k + ' CSV'}
        </button>
      ))}
    </div>
  )
}

export default function Operations() {
  const [data, set] = useState<Result>(),
    [batch, report] = useState<Batch>()
  const [time, seek] = useState(0),
    [running, start] = useState(false),
    [speed, rate] = useState(4)
  const [focus, select] = useState(0),
    [busy, loading] = useState(false),
    [error, fail] = useState('')
  const [mode, change] = useState('Scenario'),
    [text, edit] = useState('')
  const [metric, measure] = useState('orders_per_hour')
  const dialog = useRef<HTMLDialogElement>(null),
    req = useRef<AbortController | null>(null)
  const s = data?.inputs ?? initial
  const frame = data?.frames[Math.min(s.ticks - 1, Math.floor(time))]
  const r = frame?.robots[focus],
    unit = s.robots[focus]
  function cancel() {
    req.current?.abort()
    loading(false)
    fail('')
    dialog.current?.close()
  }
  async function load(body: unknown, compare = false) {
    const controller = new AbortController()
    req.current?.abort()
    req.current = controller
    loading(true)
    fail('')
    try {
      if (compare) {
        const d = await request<Batch>('batch', body, controller.signal)
        if (!controller.signal.aborted) report(d)
      } else {
        const d = await request<Result>('simulate', body, controller.signal)
        if (!controller.signal.aborted) {
          set(d)
          seek(0)
          select(0)
          report(undefined)
        }
      }
      if (!controller.signal.aborted) dialog.current?.close()
    } catch (e) {
      if (!controller.signal.aborted) fail(String(e))
    } finally {
      if (!controller.signal.aborted) loading(false)
    }
  }
  useEffect(() => {
    void load(initial)
    return () => req.current?.abort()
  }, [])
  useEffect(() => {
    if (running)
      return play(time, s.ticks, speed / 4, (t) => {
        seek(t)
        if (t === s.ticks) start(false)
      })
  }, [running, speed, s])
  function open(name: string) {
    start(false)
    change(name)
    edit(JSON.stringify(s, null, 2))
    fail('')
    dialog.current?.showModal()
  }
  function submit(form: HTMLFormElement) {
    const fields = new FormData(form)
    const val = (k: string) => String(fields.get(k))
    try {
      if (mode === 'JSON') {
        void load(JSON.parse(text))
        return
      }
      if (mode === 'Batch') {
        const numbers = (k: string) =>
          val(k)
            .split(',')
            .map((x) => {
              if (!x.trim() || !Number.isSafeInteger(+x))
                throw Error('Enter comma-separated integers')
              return +x
            })
        const scenarios: Record<string, Setup> = {}
        for (const size of numbers('sizes')) {
          if (size < 1 || size > 100) throw Error('Use 1–100 robots')
          for (const policy of fields.getAll('policies'))
            scenarios[size + ' · ' + policy] = {
              ...resize(s, size),
              policy: String(policy),
            }
        }
        if (!Object.keys(scenarios).length)
          throw Error('Select at least one policy')
        void load({ scenarios, seeds: numbers('seeds') }, true)
        return
      }
      if (mode === 'Robot') {
        const profile = {
          ...unit.profile,
          model: val('model'),
          repair: val('repair'),
        }
        for (const key of Object.keys(units))
          Object.assign(profile, { [key]: +val(key) })
        void load({
          ...s,
          robots: s.robots.map((v, i) =>
            i === focus || fields.has('all')
              ? { ...v, profile, initial_soc: +val('soc') }
              : v,
          ),
        })
        return
      }
      void load({
        ...resize(s, +val('size')),
        ticks: +val('ticks'),
        seed: +val('seed'),
        policy: val('policy'),
        threshold: +val('threshold'),
        charging: val('charging'),
        demand: { ...s.demand, per_minute: +val('rate') },
      })
    } catch (e) {
      fail(String(e))
    }
  }
  const field = (
    name: string,
    label: string,
    v: number,
    min = 0,
    max?: number,
    step = 'any',
  ) => (
    <label key={name}>
      {label}
      <input
        name={name}
        type="number"
        min={min}
        max={max}
        step={step}
        required
        defaultValue={v}
      />
    </label>
  )
  const policies = ['fifo', 'nearest', 'batch']
  return (
    <>
      <header>
        <div className="bar">
          <svg width="33" height="36" viewBox="0 0 32 36">
            <path
              fill="#ffbf39"
              d="M16 1 31 9 16 17 1 9zM1 13l13 7v15L1 27zM18 20l13-7v6l-13 7zM18 29l13-7v5l-13 8z"
            />
          </svg>
          <strong>RoboFleet</strong>
          <span>Warehouse simulator</span>
          <a className="switch" href="?mode=physical">
            Physical editor
          </a>
          <a className="switch" href="?mode=fleet">
            Fleet mode
          </a>
        </div>
      </header>
      <main className="fleet ops">
        <div className="heading">
          <h1>Operations</h1>
          <span className="phase">Phase 03</span>
          <button className="configure" onClick={() => open('Scenario')}>
            Configure
          </button>
          <button onClick={() => open('Batch')}>Batch</button>
        </div>
        {busy && <p role="status">Simulating…</p>}
        {error && !dialog.current?.open && <p role="alert">{error}</p>}
        {batch && (
          <section className="comparison">
            <h2>
              Monte Carlo comparison
              <button onClick={() => report(undefined)}>Close</button>
            </h2>
            <select
              aria-label="Batch metric"
              value={metric}
              onChange={(e) => measure(e.target.value)}
            >
              {Array.from(new Set(batch.summary.map((q) => q.metric))).map(
                (k) => (
                  <option key={k} value={k}>
                    {k.replaceAll('_', ' ')}
                  </option>
                ),
              )}
            </select>
            <table>
              <thead>
                <tr>
                  <th>Robots · policy</th>
                  <th>n</th>
                  <th>Mean</th>
                  <th>SD</th>
                  <th>95% interval</th>
                </tr>
              </thead>
              <tbody>
                {batch.summary
                  .filter((q) => q.metric === metric)
                  .map((q) => (
                    <tr key={q.scenario}>
                      <td>{q.scenario}</td>
                      <td>{q.n}</td>
                      <td>{fmt(q.mean)}</td>
                      <td>{fmt(q.sd)}</td>
                      <td>
                        {fmt(q.low95)} – {fmt(q.high95)}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
            <Downloads data={batch} />
          </section>
        )}
        {data && frame && r && (
          <>
            <section className="strip">
              {Object.entries(metrics).map(([k, label]) => (
                <div key={k}>
                  {label}
                  <strong>
                    {['availability', 'utilization'].includes(k)
                      ? ((frame.metrics[k] ?? 0) * 100).toFixed(1) + '%'
                      : fmt(frame.metrics[k])}
                  </strong>
                </div>
              ))}
            </section>
            <div className="workspace">
              <section className="map">
                <div className="maphead">
                  <h2>Warehouse floor</h2>
                  <span className="dimensions">
                    {s.width} × {s.height}
                  </span>
                  <span className="status">
                    {running
                      ? 'Running'
                      : time === s.ticks
                        ? 'Finished'
                        : time
                          ? 'Paused'
                          : 'Ready'}
                  </span>
                </div>
                <div className="floor">
                  <Floor data={data} tick={time} focus={focus} />
                </div>
                <div className="legend">
                  <span>ϟ Charger</span>
                  <span>
                    <i style={{ background: '#008958' }} />
                    Charging
                  </span>
                  <span>
                    <i style={{ background: '#c23335' }} />
                    Failed
                  </span>
                </div>
                <div className="transport">
                  <input
                    aria-label="Simulation second"
                    type="range"
                    min="0"
                    max={s.ticks}
                    value={Math.floor(time)}
                    onChange={(e) => {
                      start(false)
                      seek(+e.target.value)
                    }}
                  />
                  <button
                    className="configure"
                    onClick={() => {
                      if (time === s.ticks) seek(0)
                      start(!running)
                    }}
                  >
                    {running
                      ? 'Pause'
                      : time === s.ticks
                        ? 'Replay'
                        : time
                          ? 'Resume'
                          : 'Start'}
                  </button>
                  <button
                    onClick={() => {
                      start(false)
                      seek(0)
                    }}
                  >
                    Reset
                  </button>
                  <span>
                    {frame.tick}–{frame.tick + 1} / {s.ticks} s
                  </span>
                  <select
                    aria-label="Speed"
                    value={speed}
                    onChange={(e) => rate(+e.target.value)}
                  >
                    {[1, 2, 4, 8, 16, 32].map((n) => (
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
                    Fleet status<small>{s.robots.length} robots</small>
                  </h2>
                  <div className="rosterlist">
                    {frame.robots.map((bot, i) => (
                      <button
                        key={bot.id}
                        aria-pressed={i === focus}
                        onClick={() => select(i)}
                      >
                        <b style={{ background: colors[i] }}>{i + 1}</b>
                        <strong>{bot.id}</strong>
                        <span>
                          {Math.round(
                            (100 * bot.after_wh) /
                              s.robots[i].profile.capacity_wh,
                          )}
                          %
                        </span>
                        <em>{bot.state.replaceAll('_', ' ')}</em>
                      </button>
                    ))}
                  </div>
                  <div className="task">
                    <strong>{unit.profile.model}</strong> ·{' '}
                    {r.task ?? 'No order'}
                    <small>
                      {r.after_wh.toFixed(1)} / {unit.profile.capacity_wh} Wh ·{' '}
                      {unit.profile.payload_kg} kg payload
                    </small>
                    <button onClick={() => open('Robot')}>
                      Edit {unit.id} profile
                    </button>
                  </div>
                </section>
                <section className="summary">
                  <h2>
                    Experiment<small>Seed {s.seed}</small>
                  </h2>
                  <p>
                    {s.policy} · {s.charging} charging
                  </p>
                  <p>
                    {frame.metrics.queued} queued · {frame.metrics.downtime_s} s
                    downtime
                  </p>
                  <details>
                    <summary>Operational metrics</summary>
                    {Object.entries(frame.metrics).map(([k, v]) => (
                      <div className="metricrow" key={k}>
                        {k.replaceAll('_', ' ')}
                        <strong>{fmt(v)}</strong>
                      </div>
                    ))}
                  </details>
                  <details>
                    <summary>Event log ({frame.event_count})</summary>
                    <ol>
                      {data.events
                        .slice(0, frame.event_count)
                        .reverse()
                        .map((e, i) => (
                          <li key={i}>
                            {e.tick}s · {e.robot} {e.kind.replaceAll('_', ' ')}{' '}
                            {e.task} {e.detail}
                          </li>
                        ))}
                    </ol>
                  </details>
                  <details>
                    <summary>Full run &amp; exports</summary>
                    <p>
                      {Math.round(data.wall_ms)} ms computation · {s.ticks}{' '}
                      simulated seconds
                    </p>
                    <Downloads data={data} />
                  </details>
                </section>
              </aside>
            </div>
          </>
        )}
        <dialog ref={dialog} onCancel={cancel}>
          <form
            key={mode + JSON.stringify(s) + focus}
            onSubmit={(e) => {
              e.preventDefault()
              submit(e.currentTarget)
            }}
          >
            <h2>
              {mode === 'Robot' ? unit.id + ' profile' : mode + ' settings'}
            </h2>
            {mode === 'Scenario' && (
              <>
                {field('size', 'Robots', s.robots.length, 1, 100, '1')}
                {field('seed', 'Seed', s.seed, -2147483648, 2147483647, '1')}
                {field('ticks', 'Seconds', s.ticks, 1, 1000, '1')}
                {field('rate', 'Orders / minute', s.demand.per_minute, 0, 600)}
                {field('threshold', 'Charge threshold', s.threshold, 0, 0.999)}
                <label>
                  Charging
                  <select name="charging" defaultValue={s.charging}>
                    <option>fixed</option>
                    <option>opportunity</option>
                  </select>
                </label>
                <label>
                  Allocation
                  <select name="policy" defaultValue={s.policy}>
                    {policies.map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                </label>
                <small>
                  Use JSON for manual orders, spikes, service bays, chargers and
                  aisle rules. Manual orders override demand.
                </small>
                <button type="button" onClick={() => change('JSON')}>
                  Edit scenario JSON
                </button>
              </>
            )}
            {mode === 'Robot' && (
              <>
                <label>
                  Model
                  <input
                    name="model"
                    defaultValue={unit.profile.model}
                    required
                  />
                </label>
                {field(
                  'soc',
                  'Initial charge fraction',
                  unit.initial_soc,
                  0.001,
                  1,
                )}
                {Object.entries(units).map(([k, label]) =>
                  field(k, label, Number(unit.profile[k as keyof Profile])),
                )}
                <label>
                  Repair
                  <select name="repair" defaultValue={unit.profile.repair}>
                    <option>fixed</option>
                    <option>exponential</option>
                    <option>uniform</option>
                  </select>
                </label>
                <label>
                  <input type="checkbox" name="all" />
                  Apply to all robots
                </label>
                <small>
                  Dimensions are metadata. Each robot occupies one cell at rest.
                </small>
              </>
            )}
            {mode === 'JSON' && (
              <textarea
                aria-label="Scenario JSON"
                rows={18}
                value={text}
                onChange={(e) => edit(e.target.value)}
              />
            )}
            {mode === 'Batch' && (
              <>
                <label>
                  Seeds
                  <input name="seeds" defaultValue="7,42,101" required />
                </label>
                <label>
                  Fleet sizes
                  <input name="sizes" defaultValue={s.robots.length} required />
                </label>
                <p>
                  Use comma-separated integers. Added robots inherit the first
                  profile.
                </p>
                {policies.map((k) => (
                  <label key={k}>
                    <input
                      type="checkbox"
                      name="policies"
                      value={k}
                      defaultChecked
                    />
                    {k}
                  </label>
                ))}
              </>
            )}
            {error && <p role="alert">{error}</p>}
            <div className="actions">
              <button type="button" onClick={cancel}>
                Cancel
              </button>
              <button className="primary" disabled={busy}>
                {busy
                  ? 'Running…'
                  : mode === 'Batch'
                    ? 'Run batch'
                    : 'Apply & reset'}
              </button>
            </div>
          </form>
        </dialog>
      </main>
    </>
  )
}
