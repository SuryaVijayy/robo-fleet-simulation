import { useLayoutEffect, useRef, useState } from 'react'
import type { MouseEvent } from 'react'
import type { Layout, Point } from './api'
import { draw, pad } from './draw'

export default function WarehouseCanvas({
  layout,
  path,
  tick,
  edit,
  locked,
}: {
  layout: Layout
  path: Point[]
  tick: number
  edit: (point: Point) => void
  locked: boolean
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  const [hover, setHover] = useState<Point | null>(null)
  const w = layout.width + pad * 2,
    h = layout.height + pad * 2
  const scale = Math.min(150, 1500 / Math.max(w, h))
  useLayoutEffect(() => {
    draw(
      ref.current!.getContext('2d')!,
      layout,
      path,
      tick,
      locked ? null : hover,
    )
  }, [layout, path, tick, locked, hover])
  function point(e: MouseEvent<HTMLCanvasElement>): Point | null {
    const box = e.currentTarget.getBoundingClientRect()
    const x = Math.floor(((e.clientX - box.left) * w) / box.width - pad)
    const y = Math.floor(((e.clientY - box.top) * h) / box.height - pad)
    return x >= 0 && x < layout.width && y >= 0 && y < layout.height
      ? [x, y]
      : null
  }
  return (
    <div className="floor">
      <canvas
        ref={ref}
        width={Math.round(w * scale)}
        height={Math.round(h * scale)}
        aria-label={
          layout.width +
          ' by ' +
          layout.height +
          ' warehouse, ' +
          layout.obstacles.length +
          ' shelf cells'
        }
        onMouseMove={(e) => setHover(point(e))}
        onMouseLeave={() => setHover(null)}
        onClick={(e) => {
          const p = point(e)
          if (p && !locked) edit(p)
        }}
        style={{ cursor: locked ? 'default' : 'crosshair' }}
      />
    </div>
  )
}
