import { useRef, useState, useEffect } from 'react'
import type { Point } from '../api'
import { play } from '../playback'
import Canvas from './Canvas'
import type { Tool } from './Canvas'
import Telemetry from './Telemetry'
import type { Access, Drive, Profile } from './model'
import { demo, download, request, historyAt, parameters } from './model'
import type { Clearance, Layout, Run } from './model'
import './editor.css'

const tools: [Tool, string][] = [
  ['select', 'Select'],
  ['shelf', 'Rectangle'],
  ['polygon', 'Polygon'],
  ['aisle', 'Aisle'],
  ['charger', 'Charger'],
  ['workstation', 'Workstation'],
  ['pan', 'Pan'],
]
const metrics = [
  ['completed', 'Delivered'],
  ['outstanding', 'Outstanding'],
  ['orders_per_hour', 'Orders / hour'],
  ['distance_m', 'Travel (m)'],
  ['p95_s', 'P95 (s)'],
  ['congestion_s', 'Blocked (robot-s)'],
  ['failures', 'Failures'],
  ['deadlocks', 'Cycles'],
]
const rounded = (p: Point): Point =>
  p.map((v) => Math.round(v * 100) / 100) as Point
const field = (
  label: string,
  n: number,
  set: (n: number) => void,
  min = 0,
  step = 0.1,
) => (
  <label>
    {label}
    <input
      type="number"
      step={step}
      min={min}
      value={n}
      onChange={(e) => {
        if (e.target.value !== '' && Number.isFinite(+e.target.value))
          set(+e.target.value)
      }}
    />
  </label>
)

export default function Editor() {
  const [layout, store] = useState(demo),
    [run, record] = useState<Run>(),
    [tool, choose] = useState<Tool>('select')
  const [selected, select] = useState(-1),
    [robot, focus] = useState(0),
    [draft, trace] = useState<Point[]>([])
  const [aisleWidth, setWidth] = useState(1.5),
    [zoom, setZoom] = useState(1)
  const [time, seek] = useState(0),
    [playing, playback] = useState(false),
    [speed, rate] = useState(4)
  const [status, notice] = useState(''),
    [error, fail] = useState(false),
    [busy, loading] = useState(false)
  const [clearance, overlay] = useState<Clearance>()
  const [text, edit] = useState('')
  const controller = useRef<AbortController | null>(null),
    dialog = useRef<HTMLDialogElement>(null)
  const file = useRef<HTMLInputElement>(null)
  const t = Math.min(Math.floor(time), (run?.frames.length ?? 1) - 1),
    frame = run?.frames[t]
  const object = layout.obstacles[selected],
    unit = layout.robots[robot]
  const measured = run?.frames[Math.floor(time) - 1]?.metrics
  const history = historyAt(run?.frames ?? [], robot, time)
  const finite = layout.robots.some(
    (r) => r.profile.motion && r.profile.motion !== 'ideal',
  )
  const scenario = finite ? layout : { ...layout, access: undefined }
  const current = run?.capacity?.series[Math.floor(time) - 1]
  const access = layout.access ?? {}
  function configureAccess(updates: Access) {
    change({ ...layout, access: { ...access, ...updates } })
  }
  function profile(updates: Partial<Profile>) {
    change({
      ...layout,
      robots: layout.robots.map((r, i) =>
        i === robot ? { ...r, profile: { ...r.profile, ...updates } } : r,
      ),
    })
  }
  function change(next: Layout) {
    controller.current?.abort()
    loading(false)
    overlay(undefined)
    store(next)
    record(undefined)
    notice('')
    playback(false)
    seek(0)
  }
  function replace(
    index: number,
    updates: Partial<Layout['obstacles'][number]>,
  ) {
    change({
      ...layout,
      obstacles: layout.obstacles.map((o, i) =>
        i === index ? { ...o, ...updates } : o,
      ),
    })
  }
  function addPolygon() {
    if (draft.length < 3) return
    const count = layout.obstacles.length
    change({
      ...layout,
      obstacles: [
        ...layout.obstacles,
        { id: unique('Polygon'), kind: 'obstacle', vertices: draft },
      ],
    })
    select(count)
    trace([])
    choose('select')
  }
  function unique(prefix: string) {
    let n = layout.obstacles.length + 1
    while (layout.obstacles.some((o) => o.id === prefix + ' ' + n)) n++
    return prefix + ' ' + n
  }
  function draw(a: Point, b: Point) {
    a = rounded(a)
    b = rounded(b)
    if (tool === 'charger' || tool === 'workstation') {
      const key = tool === 'charger' ? 'chargers' : 'services'
      change({
        ...layout,
        [key]: [...layout[key], { cells: [b], capacity: 1 }],
      })
    }
    if (
      tool === 'shelf' &&
      Math.abs(b[0] - a[0]) > 0.12 &&
      Math.abs(b[1] - a[1]) > 0.12
    ) {
      const rectangle: [number, number, number, number] = [
        Math.min(a[0], b[0]),
        Math.min(a[1], b[1]),
        Math.abs(a[0] - b[0]),
        Math.abs(a[1] - b[1]),
      ]
      select(layout.obstacles.length)
      change({
        ...layout,
        obstacles: [
          ...layout.obstacles,
          { id: unique('Shelf'), kind: 'shelf', rectangle },
        ],
      })
      choose('select')
    }
    if (tool === 'polygon') trace([...draft, b])
    if (tool === 'aisle' && Math.hypot(a[0] - b[0], a[1] - b[1]) > 0.2)
      change({
        ...layout,
        aisles: [...layout.aisles, { start: a, end: b, width: aisleWidth }],
      })
  }
  function move(i: number, d: Point) {
    if (Math.hypot(...d) < 0.025) return
    const o = layout.obstacles[i]
    if (o.rectangle) {
      const [x, y, w, h] = o.rectangle
      const [a, b] = rounded([x + d[0], y + d[1]])
      replace(i, { rectangle: [a, b, w, h] })
    } else
      replace(i, {
        vertices: o.vertices?.map(([x, y]) => rounded([x + d[0], y + d[1]])),
      })
  }
  async function send(
    kind: 'validate' | 'simulate',
    input: unknown = scenario,
    importing = false,
  ) {
    controller.current?.abort()
    const c = new AbortController()
    controller.current = c
    loading(true)
    fail(false)
    notice('')
    playback(false)
    try {
      if (kind === 'validate') {
        const result = await request<{ layout: Layout; clearance?: Clearance }>(
          kind + '?robot=' + (importing ? 0 : robot),
          input,
          c.signal,
        )
        if (!c.signal.aborted) {
          if (importing) {
            store(result.layout)
            record(undefined)
            seek(0)
            select(-1)
            focus(0)
            trace([])
            dialog.current?.close()
          }
          overlay(result.clearance)
          notice('Layout and station access validated.')
        }
      } else {
        const result = await request<Run>(kind, input, c.signal)
        if (!c.signal.aborted) {
          choose('pan')
          record(result)
          seek(0)
          notice('Simulation ready.')
        }
      }
    } catch (e) {
      if (!c.signal.aborted) {
        fail(true)
        notice(e instanceof Error ? e.message : String(e))
      }
    } finally {
      if (!c.signal.aborted) loading(false)
    }
  }
  function importText(raw: string) {
    try {
      const value = JSON.parse(raw)
      void send('validate', value?.inputs ?? value, true)
    } catch (e) {
      fail(true)
      notice(e instanceof Error ? e.message : String(e))
    }
  }
  useEffect(() => () => controller.current?.abort(), [])
  const duration = run?.frames.length ?? 0
  useEffect(() => {
    if (playing)
      return play(time, duration, speed / 4, (n) => {
        seek(n)
        if (n >= duration) playback(false)
      })
  }, [playing, speed, duration])
  return (
    <>
      <header>
        <div className="bar">
          <strong>RoboFleet</strong>
          <span>Warehouse simulator</span>
          <a className="switch" href="?mode=operations">
            Grid operations
          </a>
        </div>
      </header>
      <main className="fleet physical">
        <div className="heading">
          <h1>Physical warehouse</h1>
          <div className="physical-buttons">
            <button onClick={() => void send('validate')} disabled={busy}>
              Validate
            </button>
            <button
              className="configure"
              onClick={() => void send('simulate')}
              disabled={busy}
            >
              {busy ? 'Working…' : 'Simulate'}
            </button>
          </div>
        </div>
        {status && <p role={error ? 'alert' : 'status'}>{status}</p>}
        {frame && (
          <section className="strip">
            {metrics.map(([key, label]) => (
              <div key={key}>
                {label}
                <strong>
                  {measured?.[key] == null
                    ? '—'
                    : Number(measured[key]?.toFixed(2))}
                </strong>
              </div>
            ))}
          </section>
        )}
        <div className="workspace">
          <section className="map">
            <div className="maphead">
              <h2>Floor plan</h2>
              <span className="dimensions">
                {layout.width} × {layout.height} m
              </span>
              <label className="zoom">
                Zoom{' '}
                <input
                  type="range"
                  aria-label="Map zoom"
                  min=".5"
                  max="3"
                  step=".1"
                  value={zoom}
                  onChange={(e) => setZoom(+e.target.value)}
                />
              </label>
            </div>
            <div className="editor-toolbar">
              {tools.map(([key, label]) => (
                <button
                  key={key}
                  disabled={!!run && key !== 'pan'}
                  aria-pressed={tool === key}
                  onClick={() => {
                    choose(key)
                    trace([])
                  }}
                >
                  {label}
                </button>
              ))}
              {tool === 'polygon' && (
                <button onClick={addPolygon} disabled={draft.length < 3}>
                  Close polygon
                </button>
              )}
            </div>
            <Canvas
              {...{ layout, frame, time, tool, selected, zoom, draft }}
              history={history}
              focused={robot}
              clearance={clearance}
              onDraw={run ? () => {} : draw}
              onMove={run ? () => {} : move}
              onSelect={select}
            />
            <div className="legend">
              <span>
                <b>C</b>Charger
              </span>
              <span>
                <b>S</b>Workstation
              </span>
              <span>Dashed · Planned route</span>
              {finite && (
                <>
                  <span>Teal · Executed, last 20 s</span>
                  <span>Orange · Braking envelope</span>
                  <span>Halo · Safety margin</span>
                </>
              )}
              <span>Amber · Blocked</span>
              {clearance && (
                <span>Shaded · {clearance.robot} clearance samples</span>
              )}
            </div>
            {run && (
              <div className="transport">
                <input
                  type="range"
                  min={0}
                  max={duration}
                  value={time}
                  step=".01"
                  aria-label="Simulation time"
                  onChange={(e) => {
                    playback(false)
                    seek(+e.target.value)
                  }}
                />
                <button
                  className="configure"
                  onClick={() => {
                    if (time >= duration) seek(0)
                    playback(!playing)
                  }}
                >
                  {playing ? 'Pause' : time >= duration ? 'Replay' : 'Play'}
                </button>
                <button
                  onClick={() => {
                    playback(false)
                    seek(0)
                  }}
                >
                  Rewind
                </button>
                <span>
                  {time.toFixed(1)} / {duration} s
                </span>
                <select
                  aria-label="Playback speed"
                  value={speed}
                  onChange={(e) => rate(+e.target.value)}
                >
                  {[1, 2, 4, 8, 16].map((n) => (
                    <option key={n} value={n}>
                      {n}×
                    </option>
                  ))}
                </select>
              </div>
            )}
            {frame && (
              <Telemetry data={history} time={time} row={frame.robots[robot]} />
            )}
          </section>
          <aside>
            <section className="controls">
              <h2>Layout</h2>
              <div className="physical-fields">
                {field(
                  'Width (m)',
                  layout.width,
                  (width) => change({ ...layout, width }),
                  0.5,
                )}
                {field(
                  'Length (m)',
                  layout.height,
                  (height) => change({ ...layout, height }),
                  0.5,
                )}
                {field(
                  'Search spacing (m)',
                  layout.resolution,
                  (resolution) => change({ ...layout, resolution }),
                  0.1,
                )}
                {field('New aisle width (m)', aisleWidth, setWidth, 0.1)}
                {finite && (
                  <>
                    {field(
                      'Samples / second',
                      layout.substeps ?? 5,
                      (substeps) => change({ ...layout, substeps }),
                      1,
                      1,
                    )}
                    <label>
                      Route cost
                      <select
                        value={layout.objective ?? 'time'}
                        onChange={(e) =>
                          change({
                            ...layout,
                            objective: e.target.value as 'energy' | 'time',
                          })
                        }
                      >
                        <option value="time">Time</option>
                        <option value="energy">Energy</option>
                      </select>
                    </label>
                    <label>
                      Reservations
                      <select
                        value={layout.reservation ?? 'timed'}
                        onChange={(e) =>
                          change({
                            ...layout,
                            reservation: e.target.value as 'whole' | 'timed',
                          })
                        }
                      >
                        <option value="timed">Timed sweeps</option>
                        <option value="whole">Whole sweep</option>
                      </select>
                    </label>
                    <label>
                      Station access
                      <select
                        value={access.admission ?? 'arrival'}
                        onChange={(e) =>
                          configureAccess(
                            e.target.value === 'scheduled'
                              ? { admission: 'scheduled' }
                              : { admission: 'arrival', staging: 'hold' },
                          )
                        }
                      >
                        <option value="arrival">On arrival</option>
                        <option value="scheduled">Scheduled</option>
                      </select>
                    </label>
                    {access.admission === 'scheduled' && (
                      <label>
                        Waiting policy
                        <select
                          value={access.staging ?? 'hold'}
                          onChange={(e) =>
                            configureAccess({
                              staging: e.target.value as Access['staging'],
                            })
                          }
                        >
                          <option value="hold">Hold</option>
                          <option
                            value="designated"
                            disabled={!access.waiting_positions?.length}
                          >
                            Staging bays
                          </option>
                        </select>
                      </label>
                    )}
                    <label>
                      Idle parking
                      <select
                        value={access.parking ?? 'stay'}
                        onChange={(e) =>
                          configureAccess({
                            parking: e.target.value as Access['parking'],
                          })
                        }
                      >
                        <option value="stay">Stay</option>
                        <option value="clear">Clear berth</option>
                        <option
                          value="designated"
                          disabled={!access.parking_positions?.length}
                        >
                          Parking bays
                        </option>
                      </select>
                    </label>
                    <small>
                      Use Edit JSON to add waiting_positions and
                      parking_positions under access.
                    </small>
                  </>
                )}
                {layout.aisles.map((aisle, index) => (
                  <div key={index}>
                    {field(
                      'Aisle ' + (index + 1) + ' width (m)',
                      aisle.width,
                      (width) =>
                        change({
                          ...layout,
                          aisles: layout.aisles.map((a, i) =>
                            i === index ? { ...a, width } : a,
                          ),
                        }),
                      0.1,
                    )}
                    <button
                      onClick={() =>
                        change({
                          ...layout,
                          aisles: layout.aisles.filter((_, i) => i !== index),
                        })
                      }
                    >
                      Delete aisle {index + 1}
                    </button>
                  </div>
                ))}
              </div>
              {object && (
                <div className="physical-fields">
                  <strong>{object.id}</strong>
                  {object.rectangle &&
                    ['X (m)', 'Y (m)', 'Width (m)', 'Length (m)'].map(
                      (label, i) => (
                        <div key={label}>
                          {field(
                            label,
                            object.rectangle![i],
                            (n) => {
                              const rectangle = [
                                ...object.rectangle!,
                              ] as NonNullable<typeof object.rectangle>
                              rectangle[i] = n
                              replace(selected, { rectangle })
                            },
                            i >= 2 ? 0.01 : 0,
                          )}
                        </div>
                      ),
                    )}
                  <button
                    onClick={() => {
                      change({
                        ...layout,
                        obstacles: layout.obstacles.filter(
                          (_, i) => i !== selected,
                        ),
                      })
                      select(-1)
                    }}
                  >
                    Delete obstacle
                  </button>
                </div>
              )}
              <div className="downloads">
                <button
                  onClick={() => {
                    edit(JSON.stringify(scenario, null, 2))
                    dialog.current?.showModal()
                  }}
                >
                  Edit JSON
                </button>
                <button onClick={() => file.current?.click()}>Import</button>
                <button
                  onClick={() =>
                    download(
                      'warehouse-layout.json',
                      JSON.stringify(scenario, null, 2),
                    )
                  }
                >
                  Export layout
                </button>
                <input
                  ref={file}
                  hidden
                  type="file"
                  accept="application/json,.json"
                  onChange={async (e) => {
                    const f = e.target.files?.[0]
                    e.target.value = ''
                    if (f) importText(await f.text())
                  }}
                />
              </div>
            </section>
            <section className="controls">
              <h2>Robot motion</h2>
              <div className="physical-fields">
                <label>
                  Robot{' '}
                  <select
                    value={robot}
                    onChange={(e) => focus(+e.target.value)}
                  >
                    {layout.robots.map((r, i) => (
                      <option value={i} key={r.id}>
                        {r.id} · {r.profile.model}
                      </option>
                    ))}
                  </select>
                </label>
                {unit && (
                  <>
                    <label>
                      Motion model
                      <select
                        value={unit.profile.motion ?? 'ideal'}
                        onChange={(e) =>
                          profile({ motion: e.target.value as Drive })
                        }
                      >
                        <option value="ideal">Ideal</option>
                        <option value="omni">Omnidirectional</option>
                        <option value="differential">Differential</option>
                      </select>
                    </label>
                    <small>
                      {unit.profile.motion === 'differential'
                        ? 'Forward, reverse and pivot only. No lateral travel.'
                        : unit.profile.motion === 'omni'
                          ? 'Translation and rotation can overlap.'
                          : 'Constant speed and instant heading changes.'}
                    </small>
                    {field(
                      'Initial yaw (rad)',
                      unit.heading,
                      (heading) =>
                        change({
                          ...layout,
                          robots: layout.robots.map((r, i) =>
                            i === robot ? { ...r, heading } : r,
                          ),
                        }),
                      -6.29,
                      0.01,
                    )}
                    {field(
                      'Forward (m/s)',
                      unit.profile.speed_m_s,
                      (v) => profile({ speed_m_s: v }),
                      0.01,
                      0.05,
                    )}
                    {unit.profile.motion && unit.profile.motion !== 'ideal' && (
                      <>
                        {parameters
                          .filter(
                            ([key]) =>
                              key !== 'track_m' ||
                              unit.profile.motion === 'differential',
                          )
                          .map(([key, label, value]) => (
                            <div key={key}>
                              {field(
                                label,
                                unit.profile[key] ?? value,
                                (v) => profile({ [key]: v }),
                                key === 'variability' ? 0 : 0.01,
                                0.01,
                              )}
                            </div>
                          ))}
                        <label>
                          Failure response
                          <select
                            value={unit.profile.failure_mode ?? 'brake'}
                            onChange={(e) =>
                              profile({
                                failure_mode: e.target.value as
                                  | 'brake'
                                  | 'lock',
                              })
                            }
                          >
                            <option value="brake">Brake</option>
                            <option value="lock">Lock instantly</option>
                          </select>
                        </label>
                      </>
                    )}
                    <label>
                      Footprint{' '}
                      <select
                        value={unit.profile.footprint}
                        onChange={(e) =>
                          change({
                            ...layout,
                            robots: layout.robots.map((r, i) =>
                              i === robot
                                ? {
                                    ...r,
                                    profile: {
                                      ...r.profile,
                                      footprint: e.target.value as
                                        | 'circle'
                                        | 'rectangle',
                                    },
                                  }
                                : r,
                            ),
                          })
                        }
                      >
                        <option>rectangle</option>
                        <option>circle</option>
                      </select>
                    </label>
                    {(
                      [
                        ['width_m', 'Width (m)'],
                        ['length_m', 'Length (m)'],
                        ['clearance', 'Clearance (m)'],
                      ] as const
                    ).map(([key, label]) => (
                      <div key={key}>
                        {field(
                          label,
                          unit.profile[key],
                          (v) =>
                            change({
                              ...layout,
                              robots: layout.robots.map((r, i) =>
                                i === robot
                                  ? {
                                      ...r,
                                      profile: { ...r.profile, [key]: v },
                                    }
                                  : r,
                              ),
                            }),
                          key === 'clearance' ? 0 : 0.01,
                          0.01,
                        )}
                      </div>
                    ))}
                  </>
                )}
              </div>
            </section>
            {run && (
              <section className="summary">
                <h2>Run results</h2>
                {run.capacity && (
                  <>
                    <p>
                      At {Math.floor(time)} s · {current?.backlog ?? 0} open
                      orders · {current?.station_queue ?? 0} waiting for
                      stations · {current?.charge_queue ?? 0} waiting to charge
                    </p>
                    <details>
                      <summary>Station totals for full run</summary>
                      {run.capacity.stations.map((s) => (
                        <p key={s.station}>
                          <strong>{s.station}</strong> ·{' '}
                          {(s.utilization * 100).toFixed(1)}% busy ·{' '}
                          {s.access_delay_s} robot-s access delay · peak queue{' '}
                          {s.peak_queue}
                        </p>
                      ))}
                      <div className="downloads">
                        {['stations', 'series']
                          .filter((key) => run.csv[key])
                          .map((key) => (
                            <button
                              key={key}
                              onClick={() =>
                                download(key + '.csv', run.csv[key], 'text/csv')
                              }
                            >
                              {key === 'series' ? 'Queue history' : 'Stations'}{' '}
                              CSV
                            </button>
                          ))}
                      </div>
                    </details>
                  </>
                )}
                <p>
                  {run.wall_ms.toFixed(0)} ms wall time ·{' '}
                  {run.planning_ms.toFixed(0)} ms planning
                </p>
                <p>
                  {run.metrics.failed_plans} failed planning queries ·{' '}
                  {run.metrics.blocked_steps} blocked steps
                </p>
                <div className="downloads">
                  <button
                    onClick={() => {
                      record(undefined)
                      playback(false)
                      seek(0)
                    }}
                  >
                    Return to editor
                  </button>
                  <button
                    onClick={() =>
                      download('physical-run.json', JSON.stringify(run))
                    }
                  >
                    Export run
                  </button>
                </div>
                <details>
                  <summary>Events through displayed second</summary>
                  <ol>
                    {run.events
                      .filter((e) => e.tick <= time)
                      .slice(-150)
                      .reverse()
                      .map((e, i) => (
                        <li key={i}>
                          {e.tick}s · {e.robot} {e.kind} {e.detail}
                        </li>
                      ))}
                  </ol>
                </details>
              </section>
            )}
          </aside>
        </div>
        <dialog ref={dialog}>
          <h2>Layout JSON</h2>
          <p>
            Edit polygons, zone rules, station capacity, order coordinates and
            robot profiles.
          </p>
          <textarea
            aria-label="Layout JSON"
            value={text}
            onChange={(e) => edit(e.target.value)}
            rows={17}
          />
          {error && status && <p role="alert">{status}</p>}
          <div className="actions">
            <button onClick={() => dialog.current?.close()}>Cancel</button>
            <button className="configure" onClick={() => importText(text)}>
              Apply and validate
            </button>
          </div>
        </dialog>
      </main>
    </>
  )
}
