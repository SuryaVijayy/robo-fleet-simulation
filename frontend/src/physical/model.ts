export type Clearance = { pitch: number; blocked: Point[]; robot: string }
import type { Point } from '../api'
export type Structure = {
  id: string
  kind: string
  rectangle?: [number, number, number, number]
  vertices?: Point[]
}
type Station = { cells: Point[]; capacity: number }
export type Drive = 'ideal' | 'omni' | 'differential'
export type Sample = {
  t: number
  xy: Point
  yaw: number
  v: number
  a: number
  omega: number
  stop: Point
  stop_yaw: number
  down: boolean
  braking: boolean
  progress: number
}
export const parameters = [
  ['reverse_m_s', 'Reverse (m/s)', 0.65],
  ['accel_m_s2', 'Acceleration (m/s²)', 0.8],
  ['brake_m_s2', 'Braking (m/s²)', 1],
  ['yaw_rad_s', 'Yaw rate (rad/s)', 1.6],
  ['yaw_accel_rad_s2', 'Yaw accel. (rad/s²)', 2],
  ['track_m', 'Track width (m)', 0.5],
  ['loaded_factor', 'Full-load limit ratio', 0.8],
  ['variability', 'Speed uncertainty', 0.1],
  ['emergency_factor', 'Emergency brake factor', 1],
] as const
export type Profile = Partial<
  Record<(typeof parameters)[number][0], number>
> & {
  motion?: Drive
  failure_mode?: 'lock' | 'brake'
  model: string
  footprint: 'circle' | 'rectangle'
  width_m: number
  length_m: number
  clearance: number
  speed_m_s: number
}
export type Access = {
  admission?: 'arrival' | 'scheduled' | 'progress' | 'fixed' | 'eta'
  lease_s?: number
  cooldown_s?: number
  aging?: number
  parking?: 'stay' | 'clear' | 'designated'
  staging?: 'hold' | 'designated'
  waiting_positions?: Point[]
  parking_positions?: Point[]
}
export type Layout = {
  access?: Access
  policy?: string
  charging?: string
  threshold?: number
  opportunity?: number
  strategy?: {
    routing?: string
    coordination?: string
    optimize?: boolean
    predictive?: boolean
    smart_parking?: boolean
    roster?: boolean
    dynamic?: boolean
    minimum?: number
    maximum?: number
    solver_ms?: number
    weights?: Record<string, number>
    wait_price?: number
    energy_price?: number
  }
  substeps?: number
  reservation?: 'timed' | 'whole'
  objective?: 'time' | 'energy'
  width: number
  height: number
  resolution: number
  ticks: number
  seed: number
  obstacles: Structure[]
  aisles: { start: Point; end: Point; width: number }[]
  intersections?: { vertices: Point[] }[]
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
  grants?: {
    robot: string
    point: Point
    until: number | null
    empty: boolean
  }[]
  active?: string[]
  heat?: [Point, number][]
  tick: number
  robots: {
    blockers?: string[]
    task?: string
    samples?: Sample[]
    plan?: { t: number; xy: Point; yaw: number }[]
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
  diagnostics?: {
    robot: string
    event: string
    tick: number
    order?: string
    reason?: string
    cost?: number
    seconds?: number
    required_wh?: number
    predicted_wait?: number
    factors?: Record<string, number>
  }[]
  capacity?: {
    stations: {
      station: string
      utilization: number
      access_delay_s: number
      peak_queue: number
    }[]
    series: { backlog: number; station_queue: number; charge_queue: number }[]
  }
  inputs: Layout
  frames: Frame[]
  events: {
    task?: string
    tick: number
    kind: string
    robot: string | null
    detail: string
  }[]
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
      motion: i === 2 ? 'omni' : 'differential',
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

// Hold the last observed pose. Never project through a disruption or a stop.
export function historyAt(frames: Frame[], index: number, time: number) {
  return frames
    .slice(Math.max(0, Math.floor(time) - 20), Math.floor(time) + 1)
    .flatMap((f) => f.robots[index]?.samples ?? [])
    .filter((s) => s.t <= time && s.t >= time - 20)
}
export function poseAt(samples: Sample[] | undefined, time: number) {
  if (samples)
    for (let i = samples.length - 1; i >= 0; i--)
      if (samples[i].t <= time) return samples[i]
}
