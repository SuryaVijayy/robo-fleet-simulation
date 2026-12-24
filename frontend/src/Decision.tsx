import { useState, useEffect } from 'react'
import './decision.css'
type Values = Record<string, number>
type Stat = {
  mean: number | null
  low95: number | null
  high95: number | null
  n: number
}
type Row = {
  id: string
  stats: Record<string, Stat>
  delta?: Record<string, Stat>
  config: Record<string, unknown>
  score: number | null
  status: string
  eligible: boolean
  pareto: boolean
  components: Values
  violations: Values
  failures: { seed: number; error: string }[]
  samples: unknown[]
}
type Report = {
  problem: Record<string, unknown>
  ranked: Row[]
  checks: Record<string, Record<string, Row>>
  recommendation: { id: string | null; explanation: string[] }
}
type State = {
  state: string
  report?: Report
  error?: string
  evaluated?: number
  budget?: number
  validations?: number
  total?: number
}
const url = '/api/decision'
const labels: Record<string, string> = {
  cost_h: 'Cost / h ($)',
  throughput_h: 'Orders / h',
  mean_s: 'Mean (s)',
  p95_s: 'P95 (s)',
  cost_order: '$ / order',
  wh_per_order: 'Wh / order',
  on_time: 'On time',
  completion: 'Completion',
  growth_h: 'Backlog / h',
  period_cost: 'Period ($)',
}
const names: Record<string, string> = {
  sizing: 'Fleet sizing',
  dispatch: 'Dispatch capacity',
  layout: 'Warehouse layout',
  charging: 'Charging infrastructure',
  robust: 'Robust operation',
  'dispatch-random': 'Random search',
  'dispatch-adaptive': 'Adaptive search',
}
const initial = {
  base: {
    fleet: 6,
    active: 2,
    capacity: 1,
    lanes: 4,
    paired_lanes: true,
    rate: 3,
    warm: 40,
    observe: 180,
    drain: 140,
    strategy: { lane_admission: true },
    access: { parking: 'stay' },
  },
  variables: { active: [2, 3, 4], capacity: [1, 2] },
  objectives: { cost_h: 1, p95_s: 1 },
  minimum: { completion: 1 },
  maximum: {},
  budget: 6,
  method: 'exhaustive',
  workers: 3,
  stress: [],
  seeds: [7, 42, 101],
  holdout: [307, 401, 503],
}
const fmt = (n?: number | null) =>
  n == null ? '—' : n.toLocaleString('en', { maximumFractionDigits: 3 })
const ci = (x?: Stat) =>
  x?.low95 == null ? '—' : '[' + fmt(x.low95) + ', ' + fmt(x.high95) + ']'
const json = (v: unknown) => JSON.stringify(v, null, 2)
async function api(path: string, body?: unknown) {
  const response = await fetch(
    url + path,
    body === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
  )
  const data = await response.json()
  if (!response.ok)
    throw Error(
      typeof data.detail === 'string' ? data.detail : json(data.detail),
    )
  return data
}
function chartValue(r: Row, k: string) {
  return r.stats[k]?.mean
}
function Frontier({
  rows,
  active,
  pick,
}: {
  rows: Row[]
  active: string
  pick: (id: string) => void
}) {
  const [x, X] = useState('cost_h'),
    [y, Y] = useState('p95_s')
  const pts = rows.filter(
    (r) => r.eligible && chartValue(r, x) != null && chartValue(r, y) != null,
  )
  const dir = (k: string) =>
    ['throughput_h', 'completion', 'on_time'].includes(k) ? -1 : 1
  const val = (r: Row, k: string) => chartValue(r, k)! * dir(k)
  const best = pts
    .filter(
      (r) =>
        !pts.some(
          (b) =>
            val(b, x) <= val(r, x) &&
            val(b, y) <= val(r, y) &&
            (val(b, x) < val(r, x) || val(b, y) < val(r, y)),
        ),
    )
    .sort((a, b) => chartValue(a, x)! - chartValue(b, x)!)
  function axis(k: string) {
    const values = pts.map((r) => chartValue(r, k)!)
    const lo = Math.min(...values),
      hi = Math.max(...values)
    return {
      lo,
      hi,
      pos: (r: Row) => (lo === hi ? 0.5 : (chartValue(r, k)! - lo) / (hi - lo)),
    }
  }
  const a = axis(x),
    b = axis(y)
  const px = (r: Row) => 75 + a.pos(r) * 505,
    py = (r: Row) => 175 - b.pos(r) * 145
  const menu = (key: string, set: (k: string) => void, title: string) => (
    <label>
      {title}
      <select value={key} onChange={(e) => set(e.target.value)}>
        {Object.entries(labels).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>
    </label>
  )
  return (
    <section>
      <div className="labrow">
        <h2>Pareto frontier</h2>
        {menu(x, X, 'X')}
        {menu(y, Y, 'Y')}
      </div>
      {pts.length ? (
        <>
          <svg viewBox="0 0 640 210" aria-label="Training results by objective">
            {[0, 0.5, 1].map((v) => (
              <g key={v}>
                <path d={'M70 ' + (175 - v * 145) + 'H590'} stroke="#deebee" />
                <text textAnchor="end" x={64} y={179 - v * 145}>
                  {fmt(b.lo + v * (b.hi - b.lo))}
                </text>
                <text textAnchor="middle" x={75 + v * 505} y={199}>
                  {fmt(a.lo + v * (a.hi - a.lo))}
                </text>
              </g>
            ))}
            <polyline
              points={best.map((r) => px(r) + ',' + py(r)).join(' ')}
              fill="none"
              stroke="#058578"
              strokeWidth="2"
            />
            {pts.map((r) => (
              <circle
                role="button"
                tabIndex={0}
                key={r.id}
                onClick={() => pick(r.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') pick(r.id)
                }}
                cx={px(r)}
                cy={py(r)}
                r={r.id === active ? 8 : 6}
                fill={best.includes(r) ? '#058578' : '#9aacc1'}
                stroke={active === r.id ? '#142857' : 'white'}
                strokeWidth={2}
              >
                <title>
                  {r.id.slice(0, 7)} · {fmt(chartValue(r, x))} /{' '}
                  {fmt(chartValue(r, y))}
                </title>
              </circle>
            ))}
          </svg>
          <small>
            Teal marks nondominated training means on these axes. Gray marks
            dominated designs. Select any point or row.
          </small>
        </>
      ) : (
        <p>No eligible training points on these axes.</p>
      )}
    </section>
  )
}
function Results({ report: r, batch }: { report: Report; batch: string }) {
  const [choice, pick] = useState(r.recommendation.id ?? r.ranked[0]?.id)
  const selected = r.ranked.find((x) => x.id === choice) ?? r.ranked[0]
  const checks = r.checks[selected.id],
    stats = checks?.nominal ?? selected
  const base = r.checks.baseline.nominal
  const val = (row: Row, k: string) => fmt(row.stats[k]?.mean)
  function download() {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(
      new Blob([json(r)], { type: 'application/json' }),
    )
    a.download = 'decision-' + batch + '.json'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1500)
  }
  return (
    <>
      <section className="verdict">
        <div className="labrow">
          <h2>
            {r.recommendation.id
              ? 'Recommended · ' + r.recommendation.id.slice(0, 7)
              : 'No qualifying design'}
          </h2>
          <button onClick={download}>Report ↓</button>
        </div>
        {r.recommendation.id && (
          <div className="kpis">
            {['fleet', 'active', 'capacity', 'chargers'].map((k) => (
              <div key={k}>
                {k}
                <b>
                  {String(r.checks[r.recommendation.id!].nominal.config[k])}
                </b>
              </div>
            ))}
          </div>
        )}
        <p>{r.recommendation.explanation.slice(0, 2).join(' ')}</p>
        <details>
          <summary>Alternatives and risks</summary>
          {r.recommendation.explanation.slice(2).map((s) => (
            <p key={s}>{s}</p>
          ))}
        </details>
      </section>
      <Frontier rows={r.ranked} active={selected.id} pick={pick} />
      <section>
        <h2>Training ranking</h2>
        <p>
          Lower scores rank first. ◆ marks the frontier across weighted
          objectives. Validation can veto a training result.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  'Design',
                  'Total / active',
                  'Slots',
                  '$/h',
                  'Orders/h',
                  'P95 s',
                  'Score',
                  'Status',
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.ranked.map((x) => (
                <tr
                  key={x.id}
                  className={x === selected ? 'chosen' : ''}
                  onClick={() => pick(x.id)}
                >
                  <td>
                    <button onClick={() => pick(x.id)}>
                      {x.pareto ? '◆ ' : ''}
                      {x.id.slice(0, 7)}
                    </button>
                  </td>
                  <td>
                    {String(x.config.fleet)} / {String(x.config.active)}
                  </td>
                  <td>{String(x.config.capacity)}</td>
                  <td>{val(x, 'cost_h')}</td>
                  <td>{val(x, 'throughput_h')}</td>
                  <td>{val(x, 'p95_s')}</td>
                  <td>{fmt(x.score)}</td>
                  <td>{x.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <div className="labrow">
          <h2>
            {selected.id.slice(0, 7)} · {checks ? 'Holdout' : 'Training only'}
          </h2>
          {!!selected.samples.length && (
            <a
              href={'?mode=physical&search=' + batch + '&design=' + selected.id}
            >
              Open physical simulator ↗
            </a>
          )}
        </div>
        <details>
          <summary>Configuration and constraints</summary>
          <pre>
            {json({
              selected: selected.config,
              baseline: base.config,
              minimum: r.problem.minimum,
              maximum: r.problem.maximum,
              weights: r.problem.objectives,
            })}
          </pre>
        </details>
        {Object.entries(checks ?? { training: selected }).map(([name, x]) => (
          <div key={name}>
            <p>
              <strong>{name}</strong> ·{' '}
              {x.eligible ? 'Passed' : JSON.stringify(x.violations)} ·{' '}
              {val(x, 'throughput_h')} orders/h · completion{' '}
              {val(x, 'completion')} · backlog {val(x, 'growth_h')}/h
            </p>
            {x.failures.length > 0 && (
              <details>
                <summary>Failed seeds</summary>
                <pre>{json(x.failures)}</pre>
              </details>
            )}
          </div>
        ))}
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Metric</th>
                <th>Mean</th>
                <th>95% CI</th>
                {checks && (
                  <>
                    <th>Baseline</th>
                    <th>Paired Δ</th>
                    <th>Δ 95% CI</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {Object.keys(labels).map((k) => (
                <tr key={k}>
                  <td>{labels[k]}</td>
                  <td>{val(stats, k)}</td>
                  <td>{ci(stats.stats[k])}</td>
                  {checks && (
                    <>
                      <td>{val(base, k)}</td>
                      <td>{fmt(stats.delta?.[k]?.mean)}</td>
                      <td>{ci(stats.delta?.[k])}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Modeled USD per hour</h3>
        {stats.stats.capex && (
          <p>
            Upfront capital ${fmt(stats.stats.capex.mean)} · Capital / h $
            {fmt(stats.stats.capital_h.mean)} · Operating / h $
            {fmt(stats.stats.opex_h.mean)}
          </p>
        )}
        {Object.entries(stats.components).map(([k, v]) => (
          <div key={k} className="money">
            <span>{k}</span>
            <progress value={v} max={stats.stats.cost_h.mean ?? 1} />
            <b>{fmt(v)}</b>
          </div>
        ))}
        <details>
          <summary>Price assumptions</summary>
          <p>
            Unlisted inputs are hypothetical. Sources refer to imported fields
            before search overrides.
          </p>
          <pre>{json(r.problem.sources ?? {})}</pre>
          <pre>{json(r.problem.prices)}</pre>
        </details>
      </section>
    </>
  )
}
export default function Decision() {
  const [key, pick] = useState(
      new URLSearchParams(location.search).get('case') || 'dispatch',
    ),
    [ids, list] = useState<string[]>([]),
    [state, set] = useState<State>(),
    [version, bump] = useState(0),
    [error, warn] = useState('')
  const [text, edit] = useState(json(initial))
  const busy = ['starting', 'searching', 'validating'].includes(
    state?.state ?? '',
  )
  useEffect(() => {
    let live = true,
      t = 0
    api('')
      .then((r) => {
        if (live) list(r)
      })
      .catch((e) => warn(String(e)))
    async function poll() {
      try {
        const data = await api('/' + key)
        if (live) {
          set(data)
          if (['starting', 'searching', 'validating'].includes(data.state))
            t = window.setTimeout(poll, 750)
        }
      } catch (e) {
        if (live) warn(String(e))
      }
    }
    poll()
    return () => {
      live = false
      clearTimeout(t)
    }
  }, [key, version])
  function open(k: string) {
    warn('')
    set(undefined)
    pick(k)
    bump((n) => n + 1)
  }
  async function act(op: string) {
    warn('')
    try {
      const result = await api(
        op ? '/' + key + '/' + op : '',
        op ? {} : JSON.parse(text),
      )
      open(result.key ?? key)
    } catch (e) {
      warn(String(e))
    }
  }
  let spec: typeof initial | undefined
  try {
    spec = JSON.parse(text)
  } catch {
    spec = undefined
  }
  const field = (name: string, label: string, base = false) => {
    const group = base ? spec?.base : spec
    return (
      <label>
        {label}
        <input
          type="number"
          min="0"
          step="any"
          value={String(group?.[name as keyof typeof group] ?? '')}
          onChange={(e) => {
            const patch = { ...group, [name]: +e.target.value }
            edit(json(base ? { ...spec, base: patch } : patch))
          }}
        />
      </label>
    )
  }
  function setting(
    group: 'minimum' | 'maximum' | 'prices',
    key: string,
    label: string,
  ) {
    const obj = spec as unknown as Record<string, Values>
    return (
      <label>
        {label}
        <input
          type="number"
          step="any"
          disabled={!spec}
          placeholder={group === 'prices' ? 'Default' : 'No limit'}
          value={obj?.[group]?.[key] ?? ''}
          onChange={(e) => {
            const next = { ...obj?.[group] }
            if (e.target.value === '') delete next[key]
            else next[key] = Number(e.target.value)
            edit(json({ ...spec, [group]: next }))
          }}
        />
      </label>
    )
  }
  return (
    <>
      <main className="lab decision">
        <div className="labrow">
          <div>
            <h1>Fleet optimization</h1>
            <p>Test operating requirements against audited simulations.</p>
          </div>
          <select
            aria-label="Results"
            value={key}
            onChange={(e) => open(e.target.value)}
          >
            {ids.map((k) => (
              <option key={k} value={k}>
                {names[k] ?? 'Search ' + k.slice(0, 8)}
              </option>
            ))}
          </select>
        </div>
        {error && <p role="alert">{error}</p>}
        <div className="labgrid">
          <section>
            <div className="labrow">
              <h2>New search</h2>
              <button onClick={() => edit(json(initial))}>Reset</button>
            </div>
            {state?.report && (
              <button onClick={() => edit(json(state.report?.problem))}>
                Use displayed assumptions
              </button>
            )}
            <label>
              Search method
              <select
                value={spec?.method ?? ''}
                disabled={!spec}
                onChange={(e) =>
                  edit(json({ ...spec, method: e.target.value }))
                }
              >
                {['exhaustive', 'random', 'adaptive'].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            <div className="labrow">
              {field('budget', 'Design budget')}
              {field('workers', 'Workers')}
            </div>
            <div className="labrow">
              {field('rate', 'Orders / min', true)}
              {field('lanes', 'Work lanes', true)}
            </div>
            <label>
              Objective preset
              <select
                disabled={!spec}
                value=""
                onChange={(e) =>
                  edit(
                    json({ ...spec, objectives: JSON.parse(e.target.value) }),
                  )
                }
              >
                <option value="" disabled>
                  Choose weights
                </option>
                {Object.entries({
                  'Cost and P95': { cost_h: 1, p95_s: 1 },
                  Throughput: { throughput_h: 1 },
                  'Cost per order': { cost_order: 1 },
                  'Energy and deadlines': { wh_per_order: 1, on_time: 1 },
                }).map(([k, v]) => (
                  <option key={k} value={JSON.stringify(v)}>
                    {k}
                  </option>
                ))}
              </select>
            </label>
            <small>Active weights · {JSON.stringify(spec?.objectives)}</small>
            <details className="controls">
              <summary>Decision variables</summary>
              <p>
                Select a starting domain, then edit its levels in the problem
                definition.
              </p>
              {Object.entries({
                fleet: [3, 4, 6],
                active: [2, 3, 4],
                mixed: [false, true],
                speed: [1, 1.3],
                capacity: [1, 2],
                chargers: [1, 2, 3],
                topology: ['open', 'aisle', 'loop'],
                placement: ['apron', 'corridor'],
                policy: ['fifo', 'nearest', 'batch'],
                'strategy.lane_admission': [false, true],
                'strategy.routing': ['legacy', 'orthogonal'],
              }).map(([k, v]) => {
                const vars = spec?.variables as
                  | Record<string, unknown>
                  | undefined
                return (
                  <label key={k} style={{ display: 'flex' }}>
                    <input
                      type="checkbox"
                      checked={!!vars?.[k]}
                      onChange={(e) => {
                        const next = { ...vars }
                        if (e.target.checked) next[k] = v
                        else delete next[k]
                        edit(json({ ...spec, variables: next }))
                      }}
                    />
                    {k}
                  </label>
                )
              })}
            </details>
            <details className="controls">
              <summary>Operational requirements</summary>
              {setting('minimum', 'throughput_h', 'Minimum orders / hour')}
              {setting('minimum', 'on_time', 'Minimum on-time fraction (0–1)')}
              {setting('maximum', 'p95_s', 'Maximum P95 (seconds)')}
              {setting('maximum', 'growth_h', 'Maximum backlog growth / h')}
              {setting('maximum', 'cost_h', 'Maximum USD / h')}
              <small>
                Limits apply to each seed. Full drain is always required.
              </small>
            </details>
            <details className="controls">
              <summary>Prices & inputs · hypothetical USD by default</summary>
              <label>
                Import observed inputs (JSON)
                <input
                  type="file"
                  accept=".json"
                  onChange={async (e) => {
                    const file = e.target.files?.[0]
                    if (!file) return
                    try {
                      if (file.size > 100000)
                        throw Error('Use a file below 100 kB')
                      const data = await api('/import', {
                        ...JSON.parse(await file.text()),
                        problem: JSON.parse(text),
                      })
                      edit(json(data))
                      warn('')
                    } catch (e) {
                      warn(String(e))
                    }
                  }}
                />
              </label>
              <small>
                Include source, base and prices. Check provenance in the problem
                JSON after editing.
              </small>
              {Object.entries({
                robot: 'Robot purchase',
                labor_h: 'Labor / hour',
                downtime_robot_h: 'Downtime / failed robot-hour',
                infrastructure_hours: 'Infrastructure life (hours)',
                omni_premium: 'Omni premium',
                maintenance_robot_h: 'Maintenance / robot-hour',
                electricity_kwh: 'Electricity / kWh',
                charger: 'Charger purchase',
                service_slot: 'Workstation slot',
                lane: 'Lane investment',
                space_m2_h: 'Space / m² per hour',
                operations_h: 'Operations / hour',
                useful_hours: 'Asset life (hours)',
                period_hours: 'Cost period (hours)',
              }).map(([k, v]) => (
                <div key={k}>{setting('prices', k, v)}</div>
              ))}
            </details>
            <details className="controls">
              <summary>Holdout stress tests</summary>
              {['demand', 'fault', 'speed', 'charging'].map((k) => {
                const selected = Array.isArray(spec?.stress)
                  ? (spec.stress as string[])
                  : []
                return (
                  <label key={k} style={{ display: 'flex' }}>
                    <input
                      type="checkbox"
                      checked={selected.includes(k)}
                      onChange={(e) =>
                        edit(
                          json({
                            ...spec,
                            stress: e.target.checked
                              ? [...selected, k]
                              : selected.filter((x) => x !== k),
                          }),
                        )
                      }
                    />
                    {k}
                  </label>
                )
              })}
            </details>
            <label>
              Problem definition · JSON
              <textarea
                value={text}
                spellCheck={false}
                onChange={(e) => edit(e.target.value)}
              />
            </label>
            <small>
              Set variable levels, minimum and maximum bounds, prices, seeds and
              stress tests. Each trial must fully drain and pass the audit.
              Costs are hypothetical.
            </small>
            <button
              className="launch"
              disabled={!spec || busy}
              onClick={() => act('')}
            >
              Run search
            </button>
            <details>
              <summary>Search rules</summary>
              <p>
                Use lists or numeric ranges with low, high and step. Training
                and holdout seeds must be distinct. Stress options include
                demand, speed, charging and fault. The budget counts training
                designs, with separate baseline and shortlist checks.
              </p>
            </details>
          </section>
          <div>
            {state?.report ? (
              <Results key={key} report={state.report} batch={key} />
            ) : (
              <section>
                <h2>{state?.state ?? 'Loading'}</h2>
                <progress
                  value={state?.validations ?? state?.evaluated ?? 0}
                  max={state?.total ?? state?.budget ?? 1}
                />
                <p>
                  {state?.evaluated ?? 0} designs evaluated{' '}
                  {state?.validations !== undefined &&
                    '· ' + state.validations + ' validation groups'}
                </p>
                {state?.error && <p role="alert">{state.error}</p>}
                {busy ? (
                  <button onClick={() => act('cancel')}>Cancel</button>
                ) : (
                  state && <button onClick={() => act('resume')}>Resume</button>
                )}
              </section>
            )}
          </div>
        </div>
      </main>
    </>
  )
}
