import { obstacles } from '../App'
import type { Point } from '../api'
export const profile = {
  model: 'Lift 100',
  width_m: 0.65,
  length_m: 0.9,
  speed_m_s: 1,
  variability: 0.1,
  payload_kg: 100,
  capacity_wh: 120,
  move_wh_s: 0.45,
  idle_wh_s: 0.04,
  charge_wh_s: 3,
  mtbf_s: 180,
  mttr_s: 12,
  repair: 'exponential',
}
export type Profile = typeof profile
type Unit = { id: string; cell: Point; profile: Profile; initial_soc: number }
export type Setup = {
  width: number
  height: number
  obstacles: Point[]
  robots: Unit[]
  ticks: number
  seed: number
  policy: string
  threshold: number
  charging: string
  chargers: { cells: Point[]; capacity: number }[]
  demand: { per_minute: number }
  closures: { cell: Point; start: number; end: number }[]
}
export type Result = {
  inputs: Setup
  wall_ms: number
  events: {
    tick: number
    kind: string
    robot: string
    task: string
    detail: string
  }[]
  frames: {
    tick: number
    event_count: number
    metrics: Record<string, number | null>
    robots: {
      id: string
      cell: Point
      end: Point
      move: Point | null
      began: number
      due: number
      task: string
      state: string
      after_wh: number
    }[]
  }[]
  csv: Record<string, string>
}
export type Batch = {
  summary: {
    scenario: string
    metric: string
    mean: number | null
    sd: number | null
    low95: number | null
    high95: number | null
    n: number
  }[]
  csv: Record<string, string>
}
export {resize} from './config'
const starts: Point[] = [
  [1, 17],
  [18, 3],
  [6, 6],
  [13, 12],
  [10, 1],
  [18, 17],
]
export const initial: Setup = {
  width: 20,
  height: 20,
  obstacles,
  robots: starts.map((cell, i) => ({
    cell,
    id: 'R' + (i + 1),
    initial_soc: i === 0 ? 0.18 : 0.85,
    profile:
      i % 2
        ? { ...profile, model: 'Swift 60', speed_m_s: 1.35, payload_kg: 60 }
        : { ...profile },
  })),
  ticks: 180,
  seed: 42,
  policy: 'nearest',
  threshold: 0.25,
  charging: 'fixed',
  chargers: [
    {
      cells: [
        [0, 18],
        [0, 19],
      ],
      capacity: 2,
    },
    {
      cells: [
        [19, 1],
        [19, 0],
      ],
      capacity: 2,
    },
  ],
  demand: { per_minute: 15 },
  closures: [],
}
export async function request<T>(
  mode: string,
  body: unknown,
  signal: AbortSignal,
): Promise<T> {
  const res = await fetch('/api/operations/' + mode, {
    signal,
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const d = (await res.json().catch(() => ({}))).detail
    throw Error(
      typeof d === 'string'
        ? d
        : (d?.[0]?.msg ?? 'Operations service unavailable'),
    )
  }
  return res.json()
}
export function save(data: Result | Batch, k: string) {
  const { csv, ...rest } = data
  const json = k === 'json'
  const url = URL.createObjectURL(
    new Blob([json ? JSON.stringify(rest) : csv[k]], {
      type: json ? 'application/json' : 'text/csv',
    }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = 'operations-' + (json ? 'results.json' : k + '.csv')
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}
