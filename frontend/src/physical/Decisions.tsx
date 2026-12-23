import { useState } from 'react'
import { request } from './model'
import type { Frame, Run } from './model'

export function Decisions({ run, frame }: { run: Run; frame: Frame }) {
  const [robot, choose] = useState(frame.robots[0].id)
  const [order, select] = useState('')
  const [control, set] = useState<Run['metrics']>()
  const [status, note] = useState('')
  const row = frame.robots.find((r) => r.id === robot)
  const log =
    run.diagnostics?.filter((x) => x.robot === robot && x.tick <= frame.tick) ??
    []
  const orders = new Set(log.flatMap((d) => (d.order ? [d.order] : [])))
  const decision = log
    .slice()
    .reverse()
    .find((d) => d.order && (!order || order === d.order))
  const route = log
    .slice()
    .reverse()
    .find((d) => d.event === 'route_score')
  async function compare() {
    note('Running…')
    try {
      const result = await request<Run>(
        'simulate',
        {
          ...run.inputs,
          strategy: {},
          policy: 'nearest',
          charging: 'fixed',
          access: { admission: 'scheduled', parking: 'clear' },
        },
        new AbortController().signal,
      )
      set(result.metrics)
      note('')
    } catch (err) {
      note(String(err))
    }
  }
  return (
    <section className="decisions">
      {run.diagnostics?.length === 20000 && (
        <p>Showing the first 20,000 decisions.</p>
      )}
      <strong>
        Dispatch at {frame.tick} s · {frame.active?.length} active
      </strong>
      <p>
        Red shows recent blocking. Amber rings mark empty grants, green rings
        occupied grants.
      </p>
      {frame.grants?.map((g) => (
        <div key={g.robot}>
          {g.robot} → {g.point.join(', ')} ·{' '}
          {g.until === null
            ? 'scheduled'
            : 'expires ' + g.until.toFixed(1) + ' s'}
        </div>
      ))}
      {run.events
        .filter((x) => x.kind === 'grant_expired' && x.tick <= frame.tick)
        .slice(-2)
        .map((x) => (
          <div key={x.robot + '-' + x.tick}>
            {x.robot} expired at {x.tick} s
          </div>
        ))}
      <label>
        Inspect robot
        <select
          value={robot}
          onChange={(e) => {
            choose(e.target.value)
            select('')
          }}
        >
          {frame.robots.map((r) => (
            <option key={r.id}>{r.id}</option>
          ))}
        </select>
      </label>
      <p>
        {row?.state} · {row?.task ?? 'No order'} · blockers{' '}
        {row?.blockers?.join(', ') || 'none'}
      </p>
      {route && (
        <p>
          Predicted route wait {route.predicted_wait?.toFixed(1)} s at{' '}
          {route.tick} s
        </p>
      )}
      {!!orders.size && (
        <label>
          Evaluated order
          <select value={order} onChange={(e) => select(e.target.value)}>
            <option value="">Latest</option>
            {[...orders].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
      )}
      {decision && (
        <p>
          {run.events.find(
            (x) =>
              x.tick === decision.tick &&
              x.kind === 'assigned' &&
              x.task === decision.order,
          )?.robot
            ? 'Assigned to ' +
              run.events.find(
                (x) =>
                  x.tick === decision.tick &&
                  x.kind === 'assigned' &&
                  x.task === decision.order,
              )?.robot
            : 'Unassigned this round'}
        </p>
      )}
      {decision && (
        <p>
          {decision.order} at {decision.tick} s ·{' '}
          {decision.reason
            ? 'Rejected for ' + decision.reason
            : 'Eligible · cost ' +
              decision.cost?.toFixed(3) +
              ' · ' +
              decision.seconds?.toFixed(1) +
              ' s · ' +
              decision.required_wh?.toFixed(2) +
              ' Wh including reserve'}
          <br />
          {Object.entries(decision.factors ?? {})
            .map(([k, v]) => k + ' ' + v.toFixed(2))
            .join(' · ')}
        </p>
      )}
      <button disabled={status === 'Running…'} onClick={compare}>
        Compare with scheduled + nearest
      </button>
      {status}
      {control && (
        <table>
          <thead>
            <tr>
              <th>Full run</th>
              <th>Control</th>
              <th>Chosen</th>
            </tr>
          </thead>
          <tbody>
            {[
              'completed',
              'outstanding',
              'p95_s',
              'wh_per_order',
              'reserved_empty_s',
              'grant_expired',
              'on_time',
            ].map((k) => (
              <tr key={k}>
                <td>{k.replaceAll('_', ' ')}</td>
                <td>{control[k]?.toFixed(1) ?? '—'}</td>
                <td>{run.metrics[k]?.toFixed(1) ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
