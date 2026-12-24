import { useLayoutEffect, useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import type { Point } from '../api'
import type { Clearance, Frame, Layout, Sample } from './model'
import { vertices, poseAt } from './model'
export type Tool =
  | 'select'
  | 'shelf'
  | 'polygon'
  | 'charger'
  | 'workstation'
  | 'aisle'
  | 'pan'
type Props = {
  history: Sample[]
  focused: number
  layout: Layout
  frame?: Frame
  clearance?: Clearance
  time: number
  tool: Tool
  selected: number
  zoom: number
  draft: Point[]
  onDraw: (a: Point, b: Point) => void
  onSelect: (n: number) => void
  onMove: (n: number, delta: Point) => void
}

function inside(vertices: Point[], [x, y]: Point) {
  let result = false
  for (let i = 0, j = vertices.length - 1; i < vertices.length; j = i++) {
    const [a, b] = vertices[i],
      [u, v] = vertices[j]
    if (b > y !== v > y && x < ((u - a) * (y - b)) / (v - b) + a)
      result = !result
  }
  return result
}
export default function Canvas({
  layout,
  history,
  focused,
  frame,
  clearance,
  time,
  tool,
  selected,
  zoom,
  draft,
  onDraw,
  onSelect,
  onMove,
}: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const gesture = useRef<{
    start: Point
    client: Point
    index: number
    pan: Point
  } | null>(null)
  const [pointer, track] = useState<Point | null>(null)
  const [pan, setPan] = useState<Point>([0, 0])
  const scale = zoom * Math.min(1010 / layout.width, 634 / layout.height)
  const origin: Point = [
    (1080 - layout.width * scale) / 2 + pan[0],
    (700 - layout.height * scale) / 2 + pan[1],
  ]
  function client(e: PointerEvent): Point {
    const bounds = e.currentTarget.getBoundingClientRect()
    return [
      ((e.clientX - bounds.left) * 1080) / bounds.width,
      ((e.clientY - bounds.top) * 700) / bounds.height,
    ]
  }
  const world = ([x, y]: Point): Point => [
    (x - origin[0]) / scale,
    (y - origin[1]) / scale,
  ]
  useLayoutEffect(() => {
    const ctx = canvas.current!.getContext('2d')!
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.fillStyle = '#e7edf3'
    ctx.fillRect(0, 0, 1080, 700)
    ctx.setTransform(scale, 0, 0, scale, ...origin)
    const polygon = (points: Point[], fill: string, stroke?: string) => {
      if (!points.length) return
      ctx.beginPath()
      points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)))
      ctx.closePath()
      ctx.fillStyle = fill
      ctx.fill()
      if (stroke) {
        ctx.strokeStyle = stroke
        ctx.lineWidth = 2 / scale
        ctx.stroke()
      }
    }
    ctx.fillStyle = '#fcfdff'
    ctx.fillRect(0, 0, layout.width, layout.height)
    ctx.save()
    ctx.beginPath()
    ctx.rect(0, 0, layout.width, layout.height)
    ctx.clip()
    if (clearance) {
      ctx.fillStyle = '#df756030'
      for (const [x, y] of clearance.blocked)
        ctx.fillRect(x, y, clearance.pitch, clearance.pitch)
    }
    ctx.strokeStyle = '#e0e8ee'
    ctx.lineWidth = 1 / scale
    ctx.beginPath()
    for (let x = 0; x <= layout.width; x++) {
      ctx.moveTo(x, 0)
      ctx.lineTo(x, layout.height)
    }
    for (let y = 0; y <= layout.height; y++) {
      ctx.moveTo(0, y)
      ctx.lineTo(layout.width, y)
    }
    ctx.stroke()
    for (const a of layout.aisles ?? []) {
      const dx = a.end[0] - a.start[0],
        dy = a.end[1] - a.start[1],
        length = Math.hypot(dx, dy)
      if (!length) continue
      const nx = (-dy * a.width) / (2 * length),
        ny = (dx * a.width) / (2 * length)
      polygon(
        [
          [a.start[0] + nx, a.start[1] + ny],
          [a.end[0] + nx, a.end[1] + ny],
          [a.end[0] - nx, a.end[1] - ny],
          [a.start[0] - nx, a.start[1] - ny],
        ],
        '#86c1e02c',
        '#477fa3',
      )
    }
    for (const z of layout.intersections ?? [])
      polygon(z.vertices, '#f7b64345', '#b67803')
    for (const z of layout.zones ?? [])
      polygon(z.vertices, '#ba88fd35', '#8753bb')
    for (const z of layout.closures ?? [])
      if (time >= z.start && time < z.end)
        polygon(z.vertices, '#f26b5938', '#cf4333')
    layout.obstacles.forEach((o, i) => {
      const g = gesture.current
      const points = vertices(o).map(
        ([x, y]): Point =>
          tool === 'select' && g?.index === i && pointer
            ? [x + pointer[0] - g.start[0], y + pointer[1] - g.start[1]]
            : [x, y],
      )
      polygon(
        points,
        i === selected ? '#364f69' : '#243950',
        i === selected ? '#ffb628' : undefined,
      )
      if (points[0]) {
        ctx.fillStyle = '#fff'
        ctx.font = 14 / scale + 'px sans-serif'
        ctx.fillText(o.id, points[0][0] + 0.12, points[0][1] + 0.38)
      }
    })
    for (const [label, list, color] of [
      ['C', layout.chargers, '#17805d'],
      ['S', layout.services, '#945c06'],
    ] as const)
      for (const station of list)
        for (const [x, y] of station.cells) {
          ctx.fillStyle = color
          ctx.fillRect(x - 0.24, y - 0.24, 0.48, 0.48)
          ctx.fillStyle = 'white'
          ctx.font = 'bold ' + 14 / scale + 'px sans-serif'
          ctx.textAlign = 'center'
          ctx.fillText(label, x, y + 4 / scale)
        }
    for (const [[x, y], value] of frame?.heat ?? []) {
      const grad = ctx.createRadialGradient(x, y, 0, x, y, 1.15)
      grad.addColorStop(
        0,
        'rgba(229,59,24,' + Math.min(0.8, 0.15 + value * 0.12) + ')',
      )
      grad.addColorStop(1, 'rgba(229,59,24,0)')
      ctx.fillStyle = grad
      ctx.fillRect(x - 1.15, y - 1.15, 2.3, 2.3)
    }
    for (const {
      point: [x, y],
      empty,
    } of frame?.grants ?? []) {
      ctx.beginPath()
      ctx.arc(x, y, 0.58, 0, Math.PI * 2)
      ctx.strokeStyle = empty ? '#e9900c' : '#0a9663'
      ctx.lineWidth = 3 / scale
      ctx.stroke()
    }
    for (const [i, b] of layout.robots.entries()) {
      const r = frame?.robots.find((r) => r.id === b.id),
        p = b.profile
      const src = r?.cell ?? b.cell
      const end = r?.end ?? src
      const frac =
        r && r.due !== null
          ? Math.max(
              0,
              Math.min(
                1,
                (time - (frame?.tick ?? 0)) /
                  Math.min(1, r.due - (frame?.tick ?? 0)),
              ),
            )
          : 0
      const sample = poseAt(r?.samples, time)
      const [x, y] = sample?.xy ?? [
        src[0] + (end[0] - src[0]) * frac,
        src[1] + (end[1] - src[1]) * frac,
      ]
      if (sample && i === focused) {
        ctx.beginPath()
        for (const point of history) ctx.lineTo(...point.xy)
        ctx.strokeStyle = '#008078'
        ctx.lineWidth = 3 / scale
        ctx.stroke()
        if (sample.v > 0 || sample.omega !== 0) {
          const radius =
            p.footprint === 'circle'
              ? Math.max(p.width_m, p.length_m) / 2 + p.clearance
              : Math.hypot(
                  p.width_m / 2 + p.clearance,
                  p.length_m / 2 + p.clearance,
                )
          ctx.save()
          ctx.lineCap = 'round'
          ctx.strokeStyle = '#f28b2645'
          ctx.lineWidth = 2 * radius
          ctx.beginPath()
          ctx.moveTo(x, y)
          ctx.lineTo(...sample.stop)
          ctx.stroke()
          ctx.translate(...sample.stop)
          ctx.rotate(sample.stop_yaw)
          ctx.strokeStyle = '#c25700'
          ctx.lineWidth = 2 / scale
          ctx.beginPath()
          if (p.footprint === 'circle') ctx.arc(0, 0, radius, 0, 2 * Math.PI)
          else
            ctx.rect(
              -p.length_m / 2 - p.clearance,
              -p.width_m / 2 - p.clearance,
              p.length_m + 2 * p.clearance,
              p.width_m + 2 * p.clearance,
            )
          ctx.stroke()
          ctx.restore()
        }
      }
      if (r?.path.length && !sample?.braking && !sample?.down) {
        ctx.strokeStyle = '#326af280'
        ctx.lineWidth = 2 / scale
        ctx.setLineDash([5 / scale, 4 / scale])
        ctx.beginPath()
        ctx.moveTo(x, y)
        for (const [u, v] of r.path.slice(1)) ctx.lineTo(u, v)
        ctx.stroke()
        ctx.setLineDash([])
      }
      ctx.save()
      ctx.translate(x, y)
      ctx.rotate(sample?.yaw ?? r?.heading ?? b.heading)
      const blocked = r?.state.includes('blocked')
      const body = (margin: number) => {
        ctx.beginPath()
        if (p.footprint === 'circle')
          ctx.arc(
            0,
            0,
            Math.max(p.width_m, p.length_m) / 2 + margin,
            0,
            2 * Math.PI,
          )
        else
          ctx.rect(
            -p.length_m / 2 - margin,
            -p.width_m / 2 - margin,
            p.length_m + 2 * margin,
            p.width_m + 2 * margin,
          )
        ctx.fill()
      }
      ctx.fillStyle = blocked ? '#e490214e' : '#286ff335'
      body(p.clearance)
      ctx.fillStyle =
        sample?.down || r?.state === 'failed'
          ? '#be3434'
          : blocked
            ? '#9b590c'
            : '#245dde'
      body(0)
      ctx.strokeStyle = 'white'
      ctx.lineWidth = 2 / scale
      ctx.beginPath()
      ctx.moveTo(0, 0)
      ctx.lineTo(p.length_m * 0.43, 0)
      ctx.stroke()
      ctx.restore()
      ctx.fillStyle = '#14283b'
      ctx.font = 'bold ' + 16 / scale + 'px sans-serif'
      ctx.textAlign = 'left'
      const labelX = x + Math.max(p.length_m, p.width_m) / 2 + p.clearance + 0.1
      ctx.strokeStyle = '#ffffff'
      ctx.lineWidth = 3 / scale
      ctx.strokeText(b.id, labelX, y + 0.12)
      ctx.fillText(b.id, labelX, y + 0.12)
    }
    if (tool === 'polygon' && draft.length)
      polygon(pointer ? [...draft, pointer] : draft, '#326af240', '#3276e8')
    if (tool === 'shelf' && gesture.current && pointer) {
      const [x, y] = gesture.current.start
      polygon(
        [[x, y], [pointer[0], y], pointer, [x, pointer[1]]],
        '#326af240',
        '#3276e8',
      )
    }
    ctx.restore()
  }, [
    layout,
    history,
    focused,
    frame,
    time,
    tool,
    selected,
    zoom,
    pan,
    pointer,
    draft,
    scale,
    clearance,
  ])
  return (
    <canvas
      ref={canvas}
      width={1080}
      height={700}
      aria-label="Physical warehouse floor editor, meters"
      style={{ cursor: tool === 'pan' ? 'grab' : 'crosshair' }}
      onPointerDown={(e) => {
        const c = client(e),
          p = world(c)
        const index =
          tool === 'select'
            ? layout.obstacles.length -
              1 -
              [...layout.obstacles]
                .reverse()
                .findIndex((o) => inside(vertices(o), p))
            : -1
        const hit = index >= layout.obstacles.length ? -1 : index
        if (tool === 'select') onSelect(hit)
        gesture.current = { start: p, client: c, index: hit, pan }
        e.currentTarget.setPointerCapture(e.pointerId)
      }}
      onPointerMove={(e) => {
        const c = client(e),
          g = gesture.current
        if (tool === 'pan' && g)
          setPan([g.pan[0] + c[0] - g.client[0], g.pan[1] + c[1] - g.client[1]])
        else track(world(c))
      }}
      onPointerUp={(e) => {
        const g = gesture.current
        gesture.current = null
        if (!g) return
        const p = world(client(e))
        if (tool === 'select' && g.index >= 0)
          onMove(g.index, [p[0] - g.start[0], p[1] - g.start[1]])
        else if (tool !== 'pan') onDraw(g.start, p)
        track(null)
      }}
      onPointerCancel={() => {
        gesture.current = null
        track(null)
      }}
    />
  )
}
