import type { Setup } from './model'
import type { Point } from '../api'
export function resize(s: Setup, n: number) {
  const occupied = new Set(
    [
      ...s.obstacles,
      ...s.robots.map((r) => r.cell),
      ...s.chargers.flatMap((st) => st.cells),
    ].map(String),
  )
  const robots = s.robots.slice(0, n)
  for (let j = 0; j < s.width * s.height && robots.length < n; j++) {
    const cell: Point = [j % s.width, Math.floor(j / s.width)]
    if (occupied.has(String(cell))) continue
    let i = robots.length + 1
    while (robots.some((r) => r.id === 'R' + i)) i++
    robots.push({
      id: 'R' + i,
      cell,
      profile: { ...s.robots[0].profile },
      initial_soc: 1,
    })
  }
  if (robots.length < n)
    throw Error('Insufficient open starts outside charging bays')
  return { ...s, robots }
}
