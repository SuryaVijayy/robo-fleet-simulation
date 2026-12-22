export type Point = [number, number]
export interface Layout {
  width: number
  height: number
  start: Point
  goal: Point
  obstacles: Point[]
}
export interface Run {
  status: 'found' | 'unreachable'
  path: Point[]
  path_length: number | null
  expanded_nodes: number
  computation_ms: number
}
export async function simulate(
  layout: Layout,
  signal: AbortSignal,
): Promise<Run> {
  const response = await fetch('/api/simulate', {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(layout),
  })
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail
    throw Error(
      typeof detail === 'string'
        ? detail
        : 'Simulation unavailable. Check the FastAPI server and retry.',
    )
  }
  return response.json()
}
