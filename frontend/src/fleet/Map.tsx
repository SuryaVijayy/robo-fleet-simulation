import { useLayoutEffect, useRef } from 'react'
import type { Result } from './api'
import { floor, pad } from '../draw'
import type { Point } from '../api'

const baseColors = [
  '#235bf1',
  '#00866b',
  '#8b45d8',
  '#d35315',
  '#c12766',
  '#006f97',
  '#867000',
  '#364768',
  '#a22cac',
  '#257a31',
  '#b72f29',
  '#225197',
  '#914327',
  '#5a658c',
  '#098486',
  '#5e44cc',
]

// Keep high contrast on white and use the roster number as the unique key.
export const colors = Array.from({ length: 100 }, (_, i) => {
  if (i < baseColors.length) return baseColors[i]
  const hue = (i * 137.508) % 360
  const parts = [0, 8, 4].map((offset) => {
    const k = (offset + hue / 30) % 12
    const channel = 0.35 - 0.26 * Math.max(-1, Math.min(k - 3, 9 - k, 1))
    return Math.round(channel * 255)
      .toString(16)
      .padStart(2, '0')
  })
  return '#' + parts.join('')
})

export default function MapView({
  data,
  tick,
  selected,
  choose,
}: {
  data: Result
  tick: number
  selected: number
  choose: (i: number) => void
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const { inputs, frames } = data
  const { width, height } = inputs
  const scale = 1300 / (Math.max(width, height) + 2 * pad)
  const index = Math.floor(tick)
  const { robots } = frames[index]
  useLayoutEffect(() => {
    const c = canvas.current!.getContext('2d')!
    const { circle, rect } = floor(c, inputs)
    const line = (points: Point[], future: boolean, i: number) => {
      c.beginPath()
      c.strokeStyle = colors[i]
      c.lineWidth = future ? 0.115 : 0.16
      c.lineCap = 'round'
      c.lineJoin = 'round'
      c.setLineDash(future ? [0.15, 0.25] : [])
      for (const [x, y] of points) c.lineTo(x + 0.5, y + 0.5)
      c.stroke()
      c.setLineDash([])
    }
    robots.forEach((r, i) => {
      line(
        frames
          .slice(Math.max(0, index - 10), index + 1)
          .map((f) => f.robots[i].cell),
        false,
        i,
      )
      if (i !== selected || !r.task) return
      const future: Point[] = []
      for (let j = index; j < frames.length; j++) {
        const q = frames[j].robots[i]
        future.push(q.cell)
        if (q.task !== r.task) break
      }
      line(future, true, i)
      const job = inputs.orders.find((o) => o.id === r.task)!
      for (const [label, [x, y]] of [
        ['P', job.pickup],
        ['D', job.delivery],
      ] as const) {
        if (label === 'P' && r.loaded) continue
        rect(x + 0.02, y + 0.02, 0.96, 0.96, '#ffbf39', 0.15)
        c.font = 'bold .64px sans-serif'
        c.fillStyle = '#192438'
        c.fillText(label, x + 0.5, y + 0.53)
      }
    })
    robots.forEach((r, i) => {
      const [a, b] = r.cell
      const [u, v] = frames[index + 1]?.robots[i].cell ?? r.cell
      const x = a + 0.5 + (u - a) * (tick - index),
        y = b + 0.5 + (v - b) * (tick - index)
      if (i === selected) circle(x, y, 0.76, colors[i] + '35')
      circle(x, y, 0.57, 'white')
      circle(x, y, 0.51, colors[i])
      c.fillStyle = 'white'
      c.font = i >= 99 ? 'bold .40px sans-serif' : 'bold .59px sans-serif'
      c.fillText(String(i + 1), x, y + 0.035)
      if (r.loaded) rect(x + 0.22, y - 0.53, 0.32, 0.32, '#ffbe38', 0.05)
    })
  }, [inputs, robots, frames, selected, index, tick])
  return (
    <canvas
      ref={canvas}
      aria-label="Warehouse fleet, select a robot in the roster"
      width={Math.round((width + 2 * pad) * scale)}
      height={Math.round((height + 2 * pad) * scale)}
      onClick={(e) => {
        const b = e.currentTarget.getBoundingClientRect()
        const x = ((e.clientX - b.left) * (width + 2 * pad)) / b.width - pad
        const y = ((e.clientY - b.top) * (height + 2 * pad)) / b.height - pad
        const i = robots.findIndex(
          (r) => Math.hypot(x - r.cell[0] - 0.5, y - r.cell[1] - 0.5) < 0.8,
        )
        if (i >= 0) choose(i)
      }}
    />
  )
}
