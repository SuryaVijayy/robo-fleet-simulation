import { useEffect, useState } from 'react'
import './lab.css'
type Config = Record<string, string | number>
type Group = {
  case: string
  config: Config
  config_hash: string
  reference?: string
  delta?: Group['stats']
  completed: number
  failed: number
  stats: Record<
    string,
    {
      mean: number | null
      low95: number | null
      high95: number | null
      n: number
    }
  >
}
type Result = {
  spec: { axes: Record<string, unknown[]> }
  status: { state: string; error?: string; workers?: number }
  rows: {
    case: string
    id: string
    seed: number
    config_hash: string
    error?: string
    mode: string
    metrics?: Record<string, number | null>
  }[]
  groups: Group[]
  total: number
}
const api = '/api/experiments'
async function request(url: string, body?: unknown) {
  const r = await fetch(
    api + url,
    body === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
  )
  const data = await r.json()
  if (!r.ok)
    throw Error(
      typeof data.detail === 'string'
        ? data.detail
        : JSON.stringify(data.detail),
    )
  return data
}
const labels: Record<string, string> = {
  throughput_h: 'Deliveries / h',
  completion: 'Completion fraction',
  p95_s: 'P95 fulfillment · s',
  growth_h: 'Backlog growth / h',
  ms_tick: 'Compute · ms / tick',
  speed: 'Simulation speed · ×',
  peak_mb: 'Peak memory · MiB',
  routing_s: 'Routing delay · robot-s',
  workstation_s: 'Station delay · robot-s',
  charging_s: 'Charging delay · robot-s',
  recovery_s: 'Recovery delay · robot-s',
  wh_per_order: 'Energy · Wh / order',
  collisions: 'Audit conflicts',
}
const fmt = (v?: number | null) =>
  v == null ? '—' : v.toLocaleString('en', { maximumFractionDigits: 3 })
function download(name: string, data: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }),
  )
  const a = document.createElement('a')
  a.href = url
  a.download = name + '.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export default function Lab() {
  const [key, pick] = useState('study'),
    [list, history] = useState<string[]>([]),
    [data, set] = useState<Result>(),
    [error, warn] = useState(''),
    [refresh, bump] = useState(0)
  const [cases, edit] = useState(
    JSON.stringify(
      { Parked: { active: 2 }, Corridor: { active: 2, placement: 'corridor' } },
      null,
      2,
    ),
  )
  const [axis, change] = useState('fleet'),
    [values, enter] = useState('6, 16, 32'),
    [seeds, count] = useState(3),
    [mode, record] = useState('metrics'),
    [workers, limit] = useState(2)
  const [metric, select] = useState('throughput_h'),
    [family, filter] = useState('fixed'),
    [selected, inspect] = useState('')
  const busy = ['starting', 'running'].includes(data?.status.state ?? '')
  useEffect(() => {
    let live = true,
      timer = 0
    request('')
      .then((ids) => {
        if (live) history(ids)
      })
      .catch((e) => warn(String(e)))
    async function poll() {
      try {
        const result = await request('/' + key)
        if (live) {
          set(result)
          if (['starting', 'running'].includes(result.status.state))
            timer = window.setTimeout(poll, 900)
        }
      } catch (e) {
        if (live) warn(String(e))
      }
    }
    poll()
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [key, refresh])
  function open(id: string) {
    inspect('')
    set(undefined)
    pick(id)
    bump((x) => x + 1)
  }
  async function action(kind: string) {
    warn('')
    try {
      if (kind === 'start') {
        const nums = values.split(',').map((v) => Number(v.trim()))
        if (axis && (!nums.every(Number.isFinite) || !values.trim()))
          throw Error('Enter comma-separated numeric values')
        const result = await request('', {
          cases: JSON.parse(cases),
          axes: axis ? { [axis]: nums } : {},
          seeds: Array.from({ length: seeds }, (_, i) => 42 + i),
          workers,
          mode,
        })
        open(result.key)
      } else {
        await request('/' + key + '/' + kind, {})
        bump((x) => x + 1)
      }
    } catch (e) {
      warn(String(e))
    }
  }
  const study = key === 'study'
  const dimension = study
    ? family === 'rate'
      ? 'rate'
      : 'fleet'
    : Object.keys(data?.spec.axes ?? {})[0]
  const groups = (data?.groups ?? [])
    .filter(
      (g) =>
        !study ||
        family === 'all cases' ||
        g.case.startsWith(family + '-') ||
        (family === 'rate' && g.case === 'fixed-16'),
    )
    .sort(
      (a, b) =>
        Number(a.config[dimension]) - Number(b.config[dimension]) ||
        a.case.localeCompare(b.case),
    )
  const top = Math.max(
    0.001,
    ...groups.map((g) => Math.abs(g.stats[metric]?.mean ?? 0)),
  )
  const id = (g: Group) => g.case + g.config_hash
  const current = groups.find((g) => id(g) === selected) ?? groups[0]
  const difference = current?.delta?.[metric]
  const failed = data?.rows.filter((r) => r.error).length ?? 0
  return (
    <>
      <header>
        <div className="bar">
          <strong>RoboFleet</strong>
          <span>Experiment lab</span>
          <a className="switch" href="?mode=optimize">
            Optimize
          </a>
          <a className="switch" href="?mode=physical">
            Physical warehouse ↗
          </a>
        </div>
      </header>
      <main className="lab">
        <div className="labrow">
          <div>
            <h1>Experiment workspace</h1>
            <p>Compare warehouse designs using matched order streams.</p>
          </div>
          <select
            aria-label="Batch history"
            value={key}
            onChange={(e) => open(e.target.value)}
          >
            <option value="study">Phase 7 · published study</option>
            {list.map((k) => (
              <option key={k} value={k}>
                Batch {k.slice(0, 8)}
              </option>
            ))}
          </select>
        </div>
        {error && <p role="alert">{error}</p>}
        <div className="labgrid">
          <section>
            <h2>New experiment</h2>
            <label>
              Scenario batch · JSON
              <textarea
                spellCheck={false}
                value={cases}
                onChange={(e) => edit(e.target.value)}
              />
            </label>
            <label>
              Sweep
              <select
                value={axis}
                onChange={(e) => {
                  change(e.target.value)
                  enter(
                    (
                      {
                        fleet: '6, 16, 32',
                        active: '1, 2, 4',
                        rate: '1, 3, 5, 8',
                        corridor: '1.3, 2, 3',
                        capacity: '1, 2',
                      } as Config
                    )[e.target.value]?.toString() ?? '',
                  )
                }}
              >
                {Object.entries({
                  '': 'No sweep',
                  fleet: 'Total robots',
                  active: 'Dispatch limit',
                  rate: 'Orders per minute',
                  corridor: 'Aisle width (m)',
                  capacity: 'Station capacity',
                }).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            {axis && (
              <label>
                Values
                <input value={values} onChange={(e) => enter(e.target.value)} />
              </label>
            )}
            {axis === 'corridor' && (
              <small>Set topology to “aisle” in each case.</small>
            )}
            <div className="labrow">
              <label>
                Seeds
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={seeds}
                  onChange={(e) => count(+e.target.value)}
                />
              </label>
              <label>
                Workers
                <input
                  type="number"
                  min={1}
                  max={6}
                  value={workers}
                  onChange={(e) => limit(+e.target.value)}
                />
              </label>
            </div>
            <label>
              Recording
              <select value={mode} onChange={(e) => record(e.target.value)}>
                {['metrics', 'events', 'sampled', 'full'].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            <button
              className="launch"
              disabled={busy}
              onClick={() => action('start')}
            >
              Run batch
            </button>
            <small>
              Seeds start at 42. The first case is the reference. Each case runs
              headless. Default windows use 30 s warm-up, 120 s observation and
              60 s drain.
            </small>
          </section>
          <div>
            <section>
              <div className="labrow">
                <h2>{study ? 'Scaling study' : 'Batch ' + key.slice(0, 8)}</h2>
                <strong>{data?.status.state ?? 'Loading'}</strong>
              </div>
              {data && (
                <>
                  <progress max={data.total} value={data.rows.length} />
                  <div className="labrow">
                    <span>
                      {data.rows.length - failed} successful · {failed} failed ·{' '}
                      {data.total} total
                    </span>
                    {busy ? (
                      <button onClick={() => action('cancel')}>Cancel</button>
                    ) : (
                      !study && (
                        <>
                          <button onClick={() => action('resume')}>
                            Resume
                          </button>
                          {!!failed && (
                            <button onClick={() => action('resume?retry=true')}>
                              Retry failed
                            </button>
                          )}
                        </>
                      )
                    )}
                  </div>
                  {data.status.error && <p role="alert">{data.status.error}</p>}
                  <div className="labrow">
                    <button onClick={() => download('runs', data.rows)}>
                      Raw results ↓
                    </button>
                    <button onClick={() => download('summary', data.groups)}>
                      Statistics ↓
                    </button>
                  </div>
                </>
              )}
            </section>
            <section>
              <div className="labrow">
                {study && (
                  <select
                    aria-label="Study family"
                    value={family}
                    onChange={(e) => filter(e.target.value)}
                  >
                    {Object.entries({
                      fixed: 'Fleet scaling',
                      area: 'Floor area',
                      rate: 'Demand saturation',
                      all: 'Full dispatch',
                      road: 'Corridor starts',
                      capacity: 'Service capacity',
                      'all cases': 'All scenarios',
                    }).map(([k, v]) => (
                      <option value={k} key={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                )}
                <select
                  aria-label="Chart metric"
                  value={metric}
                  onChange={(e) => select(e.target.value)}
                >
                  {Object.entries(labels).map(([k, v]) => (
                    <option value={k} key={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <p>Mean across seeds · select a row to inspect its runs</p>
              <div className="bars">
                {groups.map((g) => {
                  const v = g.stats[metric]?.mean
                  return (
                    <button
                      className={g === current ? 'chosen' : ''}
                      key={id(g)}
                      onClick={() => inspect(id(g))}
                    >
                      <span>
                        {study && family === 'rate'
                          ? 'Rate ' + g.config.rate
                          : g.case}
                        {dimension && !study ? ' · ' + g.config[dimension] : ''}
                      </span>
                      <i
                        style={{
                          width: (Math.abs(v ?? 0) / top) * 100 + '%',
                          background: (v ?? 0) < 0 ? '#ca7c30' : undefined,
                        }}
                      />
                      <b>{fmt(v)}</b>
                    </button>
                  )
                })}
              </div>
              {current && (
                <>
                  <p>
                    {current.case} · {current.completed} successful ·{' '}
                    {current.failed} failed · 95% CI [
                    {fmt(current.stats[metric]?.low95)},{' '}
                    {fmt(current.stats[metric]?.high95)}]
                  </p>
                  {difference && (
                    <p>
                      Paired change vs {current.reference} ·{' '}
                      {fmt(difference.mean)} · 95% CI [{fmt(difference.low95)},{' '}
                      {fmt(difference.high95)}] · {difference.n} pairs
                    </p>
                  )}
                  <details>
                    <summary>Configuration and estimates</summary>
                    <pre>{JSON.stringify(current.config, null, 2)}</pre>
                    {Object.keys(labels).map((k) => (
                      <p key={k}>
                        {labels[k]} · {fmt(current.stats[k]?.mean)}
                      </p>
                    ))}
                  </details>
                  <div className="trials">
                    {data?.rows
                      .filter((r) => r.case + r.config_hash === id(current))
                      .sort((a, b) => a.seed - b.seed)
                      .map((r) => (
                        <div key={r.id}>
                          <b>Seed {r.seed}</b>
                          <span>{r.error ?? fmt(r.metrics?.[metric])}</span>
                          {!study && r.metrics && r.mode !== 'metrics' && (
                            <a href={api + '/' + key + '/trace/' + r.id}>
                              Trace ↓
                            </a>
                          )}
                        </div>
                      ))}
                  </div>
                </>
              )}
            </section>
          </div>
        </div>
      </main>
    </>
  )
}
