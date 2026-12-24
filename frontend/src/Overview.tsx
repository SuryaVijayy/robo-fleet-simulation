import { useState, useEffect } from 'react'
type Stat = {
  mean: number | null
  low95: number | null
  high95: number | null
  n: number
}
type Group = {
  case: string
  stats: Record<string, Stat>
  delta: Record<string, Stat>
  same_orders: boolean
}
const labels: Record<string, string> = {
  archive: 'Phase 8 · 6 total / 3 active',
  gate: 'Gated · 6 / 3',
  two: 'Gated · 4 / 2',
  regional: 'Paired routes · 6 / 3',
  eight: 'Gated · 8 / 4',
  one: 'One service slot',
  road: 'Corridor parking',
  docks: 'Two charging docks',
}
const metrics = {
  throughput_h: 'Deliveries / h',
  completion: 'Completed (%)',
  on_time: 'Within 120 s (%)',
  p95_s: 'P95 delivery (s)',
  backlog_final: 'Pending after drain',
  charge_queue_s: 'Charger queue (robot-s)',
  routing_s: 'Route blocked (robot-s)',
  intersection_s: 'Gate wait (robot-s)',
  deadlocks: 'Deadlock events',
  cost_order: 'USD / delivery',
}
const display = (x: number | null, k: string) =>
  x == null
    ? '—'
    : (x * (['completion', 'on_time'].includes(k) ? 100 : 1)).toLocaleString(
        'en',
        { maximumFractionDigits: 2 },
      )
function Comparison() {
  const [study, set] = useState('shift'),
    [groups, load] = useState<Group[]>([]),
    [choice, pick] = useState('two'),
    [error, fail] = useState('')
  const url = '/api/release/' + study
  useEffect(() => {
    const c = new AbortController()
    fail('')
    load([])
    fetch(url, { signal: c.signal })
      .then(async (r) => {
        if (!r.ok) throw Error('Study unavailable')
        const data = await r.json()
        if (!c.signal.aborted) load(data.groups)
      })
      .catch((e) => {
        if (!c.signal.aborted) fail(String(e))
      })
    return () => c.abort()
  }, [url])
  const base = groups.find(
      (g) => g.case === (study === 'dock_probe' ? 'gate' : 'archive'),
    ),
    alt = groups.find((g) => g.case === choice)
  return (
    <section>
      <h2>Compare recorded experiments</h2>
      <div className="fields">
        <label>
          Study
          <select
            value={study}
            onChange={(e) => {
              set(e.target.value)
              pick(e.target.value === 'dock_probe' ? 'docks' : 'two')
            }}
          >
            <option value="shift">8-hour shifts</option>
            <option value="pilot">10-minute screening</option>
            <option value="dock_probe">8-hour dock test</option>
          </select>
        </label>
        <label>
          Alternative
          <select value={choice} onChange={(e) => pick(e.target.value)}>
            {groups
              .filter((g) => g !== base)
              .map((g) => (
                <option key={g.case} value={g.case}>
                  {labels[g.case]}
                </option>
              ))}
          </select>
        </label>
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : !base || !alt ? (
        <p role="status">Loading measurements…</p>
      ) : (
        <>
          <p>
            Baseline <b>{labels[base.case]}</b> · {alt.stats.completion.n}{' '}
            matched seeds
            {!alt.same_orders ? ' · Delivery locations differ' : ''}
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Mean per run</th>
                  <th>Baseline</th>
                  <th>Alternative</th>
                  <th>Change [95% CI]</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(metrics).map(([k, name]) => {
                  const d = alt.delta[k]
                  return (
                    <tr key={k}>
                      <th>{name}</th>
                      <td>{display(base.stats[k].mean, k)}</td>
                      <td>{display(alt.stats[k].mean, k)}</td>
                      <td>
                        {display(d.mean, k)} [{display(d.low95, k)},{' '}
                        {display(d.high95, k)}]
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <p>
            Change is alternative minus baseline. Percent changes use percentage
            points. Completion includes drain. P95 includes only delivered
            orders. Costs use hypothetical USD.
          </p>
          <a href={url} download>
            Download study JSON ↓
          </a>
        </>
      )}
    </section>
  )
}
function Generator() {
  const [config, edit] = useState({
      fleet: 6,
      active: 3,
      rate: 3,
      capacity: 2,
      chargers: 1,
      seed: 8101,
    }),
    [placement, park] = useState('apron'),
    [error, fail] = useState(''),
    [busy, wait] = useState(false)
  async function generate() {
    wait(true)
    fail('')
    try {
      const r = await fetch('/api/release/design', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...config,
          placement,
          lanes: 3,
          mixed: true,
          strategy: { lane_admission: true },
          access: { parking: 'stay' },
        }),
      })
      const data = await r.json()
      if (!r.ok)
        throw Error(
          typeof data.detail === 'string'
            ? data.detail
            : 'Check numeric ranges and fleet size.',
        )
      sessionStorage.setItem('design', JSON.stringify(data))
      location.assign('?mode=physical&generated=1')
    } catch (e) {
      fail(String(e))
      wait(false)
    }
  }
  return (
    <section>
      <h2>Generate a warehouse</h2>
      <p>
        Short live demo · Three lanes, mixed robots, 150 s of demand and 60 s to
        drain. Separate from recorded shifts.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void generate()
        }}
      >
        <div className="fields">
          {(Object.keys(config) as (keyof typeof config)[]).map((k, i) => (
            <label key={k}>
              {
                [
                  'Fleet size',
                  'Active limit',
                  'Orders / min',
                  'Service slots',
                  'Chargers',
                  'Seed',
                ][i]
              }
              <input
                type="number"
                required
                min={i === 2 || i === 5 ? 0 : 1}
                step={i === 2 ? 'any' : 1}
                max={[200, config.fleet, 100, 3, 6, 999999][i]}
                value={config[k]}
                onChange={(e) => edit({ ...config, [k]: +e.target.value })}
              />
            </label>
          ))}
        </div>
        <label>
          Parking
          <select value={placement} onChange={(e) => park(e.target.value)}>
            <option value="apron">Dedicated apron</option>
            <option value="corridor">Corridor obstruction</option>
          </select>
        </label>
        <button disabled={busy}>
          {busy ? 'Generating…' : 'Open physical simulator →'}
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      <h2>Decision workflow</h2>
      <ol>
        <li>Generate a layout, inspect access and select Simulate.</li>
        <li>Review queues, routes and idle units in replay.</li>
        <li>
          Compare alternatives in <a href="?mode=experiments">Experiments</a>.
        </li>
        <li>
          <a href="?mode=optimize&case=sizing">Optimize fleet size</a>, check
          holdout failures and export the report.
        </li>
      </ol>
      <a href="/api/release/confirmation" download>
        Download fresh seed checks ↓
      </a>
    </section>
  )
}
export default function Overview() {
  return (
    <main className="overview">
      <div className="brief">
        <small>OPERATIONS REVIEW　 /　 8-HOUR SHIFTS</small>
        <h1>Fleet planning</h1>
        <p>
          No tested shift cleared demand. The four-robot fleet averaged 16.45
          deliveries/h and finished 23.2% of orders. Investigate blocked charger
          access before adding robots.
        </p>
      </div>
      <div className="columns">
        <Generator />
        <Comparison />
      </div>
    </main>
  )
}
