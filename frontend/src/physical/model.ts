export type Clearance = { pitch: number; blocked: Point[]; robot: string }
import type { Point } from '../api'
export type Structure = {
  id: string
  kind: string
  rectangle?: [number, number, number, number]
  vertices?: Point[]
}
type Station = { cells: Point[]; capacity: number }
type Profile = {
  model: string
  footprint: 'circle' | 'rectangle'
  width_m: number
  length_m: number
  clearance: number
  speed_m_s: number
}
export type Layout = {
  width: number
  height: number
  resolution: number
  ticks: number
  seed: number
  obstacles: Structure[]
  aisles: { start: Point; end: Point; width: number }[]
  zones: {
    vertices: Point[]
    direction?: Point | null
    allowed_models?: string[] | null
  }[]
  closures?: { vertices: Point[]; start: number; end: number }[]
  robots: { id: string; cell: Point; heading: number; profile: Profile }[]
  chargers: Station[]
  services: Station[]
  demand: { per_minute: number; pickups: Point[]; deliveries: Point[] }
}
export type Frame = {
  tick: number
  robots: {
    id: string
    cell: Point
    end: Point
    move: Point | null
    due: number | null
    heading: number
    path: Point[]
    state: string
    after_wh: number
  }[]
  metrics: Record<string, number | null>
}
export type Run = {
  inputs: Layout
  frames: Frame[]
  events: { tick: number; kind: string; robot: string | null; detail: string }[]
  metrics: Record<string, number | null>
  planning_ms: number
  wall_ms: number
  csv: Record<string, string>
}
export const demo: Layout = {
  width: 20,
  height: 14,
  resolution: 0.65,
  ticks: 75,
  seed: 42,
  obstacles: [
    { id: 'Shelf A', kind: 'shelf', rectangle: [6, 3, 2, 7] },
    { id: 'Shelf B', kind: 'shelf', rectangle: [12, 3, 2, 7] },
    {
      id: 'Corner',
      kind: 'wall',
      vertices: [
        [18, 11],
        [20, 11],
        [20, 14],
        [16, 14],
      ],
    },
  ],
  aisles: [],
  zones: [],
  robots: [
    [2, 2],
    [3.5, 9],
    [17, 3],
  ].map((cell, i) => ({
    id: 'R' + (i + 1),
    cell: cell as Point,
    heading: 0,
    profile: {
      model: i === 2 ? 'Compact' : 'Carrier',
      footprint: i === 2 ? 'circle' : 'rectangle',
      width_m: i === 2 ? 0.6 : 0.75,
      length_m: i === 2 ? 0.6 : 1.1,
      clearance: 0.12,
      speed_m_s: i === 2 ? 1.5 : 1,
    },
  })),
  chargers: [
    {
      cells: [
        [2, 12],
        [4, 12],
      ],
      capacity: 2,
    },
  ],
  services: [
    {
      cells: [
        [3, 3],
        [10, 6],
        [17, 8],
      ],
      capacity: 2,
    },
  ],
  demand: {
    per_minute: 15,
    pickups: [
      [3, 3],
      [10, 6],
    ],
    deliveries: [
      [17, 8],
      [3, 3],
    ],
  },
}
export const vertices = (o: Structure): Point[] => {
  if (o.rectangle) {
    const [x, y, w, h] = o.rectangle
    return [
      [x, y],
      [x + w, y],
      [x + w, y + h],
      [x, y + h],
    ]
  }
  return o.vertices ?? []
}
export async function request<T>(
  kind: string,
  body: unknown,
  signal: AbortSignal,
): Promise<T> {
  const response = await fetch('/api/physical/' + kind, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw Error(
      typeof body.detail === 'string'
        ? body.detail
        : (body.detail?.[0]?.msg ?? 'Check that the API server is running.'),
    )
  }
  return response.json()
}
export function download(
  name: string,
  contents: string,
  type = 'application/json',
) {
  const url = URL.createObjectURL(new Blob([contents], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}
