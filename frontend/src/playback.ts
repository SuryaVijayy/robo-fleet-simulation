import type { Point } from './api'

export function position(path: Point[], tick: number): Point {
  const i = Math.floor(tick)
  const [x, y] = path[i]
  const [a, b] = path[i + 1] ?? path[i]
  return [x + (a - x) * (tick - i), y + (b - y) * (tick - i)]
}

export function play(
  from: number,
  end: number,
  speed: number,
  update: (t: number) => void,
) {
  let frame: number
  const start = performance.now()
  function advance(now: number) {
    const tick = Math.min(end, from + (Math.max(0, now - start) * speed) / 250)
    update(tick)
    if (tick < end) frame = requestAnimationFrame(advance)
  }
  frame = requestAnimationFrame(advance)
  return () => cancelAnimationFrame(frame)
}
