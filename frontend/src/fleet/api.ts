import type { Point } from '../api'
export type Robot = {
  id: string
  cell: Point
  state: string
  task: string | null
  loaded: boolean
}
export type Job = {
  id: string
  pickup: Point
  delivery: Point
  release: number
}
export type Inputs = {
  width: number
  height: number
  obstacles: Point[]
  robots: { id: string; cell: Point }[]
  orders: Job[]
  ticks: number
  seed: number
  policy: string
}
export type Result = {
  inputs: Inputs
  elapsed: number
  stop: string
  searches: Record<string, number>
  limits: { search: number }
  frames: {
    tick: number
    robots: Robot[]
    metrics: Record<string, number | null>
  }[]
  events: {
    tick: number
    kind: string
    robot: string
    task: string
    detail: string
  }[]
  csv: Record<string, string>
}
export async function compute(
  input: unknown,
  signal: AbortSignal,
): Promise<Result> {
  const r = await fetch('/api/fleet/simulate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
    signal,
  })
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail
    throw Error(
      typeof detail === 'string'
        ? detail
        : (detail?.[0]?.msg ?? 'Check that FastAPI is running.'),
    )
  }
  return r.json()
}
export function download(result: Result, key: string) {
  const { csv, ...data } = result
  const json = key === 'json'
  const blob = new Blob([json ? JSON.stringify(data) : csv[key]], {
    type: json ? 'application/json' : 'text/csv',
  })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download =
    'fleet-' +
    data.inputs.policy +
    '-' +
    data.inputs.seed +
    '-' +
    (json ? 'experiment.json' : key + '.csv')
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 10000)
}
