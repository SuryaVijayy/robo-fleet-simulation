import { useRef, useLayoutEffect } from 'react'
import { floor, pad } from '../draw'
import { colors } from '../fleet/Map'
import type { Result } from './model'
export default function Floor({
  data,
  tick,
  focus,
}: {
  data: Result
  tick: number
  focus: number
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  const s = data.inputs
  const scale = 1300 / (Math.max(s.width, s.height) + 2 * pad)
  useLayoutEffect(() => {
    const ctx = ref.current!.getContext('2d')!
    const { circle, rect } = floor(ctx, s)
    for (const station of s.chargers)
      for (const [x, y] of station.cells) {
        rect(x, y, 1, 1, '#c4f5da', 0.16)
        ctx.fillStyle = '#056445'
        ctx.font = 'bold .74px sans-serif'
        ctx.fillText('ϟ', x + 0.5, y + 0.5)
      }
    for (const b of s.closures)
      if (tick >= b.start && tick < b.end) rect(...b.cell, 1, 1, '#ee8461')
    const i = Math.min(Math.floor(tick), s.ticks - 1)
    data.frames[i].robots.forEach((r, j) => {
      const [a, b] = r.cell,
        [c, d] = r.move ?? r.cell
      const frac = r.move ? (tick - r.began) / (r.due - r.began) : 0
      const x = a + 0.5 + (c - a) * frac,
        y = b + 0.5 + (d - b) * frac
      if (j === focus) circle(x, y, 0.78, colors[j] + '42')
      circle(x, y, 0.56, 'white')
      circle(
        x,
        y,
        0.49,
        r.state === 'failed'
          ? '#c23335'
          : r.state === 'charging'
            ? '#008958'
            : colors[j],
      )
      ctx.fillStyle = '#fff'
      ctx.font = 'bold .48px sans-serif'
      ctx.fillText(String(j + 1), x, y + 0.02)
    })
  }, [data, tick, focus, s])
  return (
    <canvas
      ref={ref}
      aria-label="Operations floor with robot locations and charger berths"
      width={Math.round(scale * (s.width + 2 * pad))}
      height={Math.round(scale * (s.height + 2 * pad))}
    />
  )
}
