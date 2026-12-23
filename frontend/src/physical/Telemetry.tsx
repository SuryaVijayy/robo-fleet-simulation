import type { Frame, Sample } from './model'

function Chart({
  data,
  field,
  name,
  time,
}: {
  data: Sample[]
  field: 'v' | 'a'
  name: string
  time: number
}) {
  const start = Math.max(0, time - 20)
  const limit = Math.max(0.1, ...data.map((s) => Math.abs(s[field])))
  const base = field === 'v' ? 51 : 27
  const points = data
    .map((s) =>
      [(300 * (s.t - start)) / 20, base - ((base - 3) * s[field]) / limit].join(
        ',',
      ),
    )
    .join(' ')
  return (
    <div className={'chart ' + field}>
      <div>
        {name}
        <strong>{data.at(-1)?.[field].toFixed(2)}</strong>
      </div>
      <svg
        role="img"
        aria-label={name + ' history'}
        viewBox="0 0 300 54"
        preserveAspectRatio="none"
      >
        <path
          d={'M0 ' + base + 'h300'}
          stroke="#bdcad9"
          strokeDasharray="4 3"
        />
        <polyline
          fill="none"
          points={points}
          stroke="currentColor"
          strokeWidth="2"
        />
      </svg>
      <small>
        {start.toFixed(1)} s · {field === 'a' ? '±' : '0–'}
        {limit.toFixed(2)} full scale · {(start + 20).toFixed(1)} s
      </small>
    </div>
  )
}

export default function Telemetry({
  data,
  row,
  time,
}: {
  data: Sample[]
  row: Frame['robots'][number]
  time: number
}) {
  const pose = data.at(-1)
  if (!pose) return null
  const stop = pose.stop.map((v) => v.toFixed(2)).join(', ')
  return (
    <section className="telemetry">
      <div className="reading">
        <strong>
          {row.id} ·{' '}
          {pose.braking
            ? 'braking'
            : pose.down
              ? 'failed'
              : row.state.replaceAll('_', ' ')}
        </strong>
        <span>
          Heading {((pose.yaw * 180) / Math.PI).toFixed(1)}° ·{' '}
          {pose.omega.toFixed(2)} rad/s
        </span>
        <span>Predicted stop ({stop}) m</span>
      </div>
      <div className="charts">
        <Chart data={data} field="v" name="Speed (m/s)" time={time} />
        <Chart data={data} field="a" name="Acceleration (m/s²)" time={time} />
      </div>
      {!!row.plan?.length && (
        <details>
          <summary>
            Planned segment · arrival {row.due?.toFixed(2)} s ·{' '}
            {(pose.progress * 100).toFixed(0)}% elapsed
          </summary>
          {row.plan.map((p) => (
            <div key={p.t}>
              {p.t.toFixed(2)} s · ({p.xy.map((n) => n.toFixed(2)).join(', ')})
              m · {((p.yaw * 180) / Math.PI).toFixed(1)}°
            </div>
          ))}
        </details>
      )}
    </section>
  )
}
