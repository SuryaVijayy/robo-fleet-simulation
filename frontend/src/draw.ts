import type { Layout, Point } from './api'
import { position } from './playback'

export const pad = 1.1
export function draw(
  c: CanvasRenderingContext2D,
  layout: Layout,
  path: Point[],
  tick: number,
  hover: Point | null,
) {
  const { start, goal } = layout
  const { rect, circle } = floor(c, layout, hover)
  if (path.length > 1) {
    c.strokeStyle = '#316aff'
    c.lineCap = 'round'
    c.lineJoin = 'round'
    c.lineWidth = 0.13
    c.setLineDash([0.18, 0.25])
    c.beginPath()
    for (const [x, y] of path) c.lineTo(x + 0.5, y + 0.5)
    c.stroke()
    c.setLineDash([])
    c.beginPath()
    for (let i = 0; i <= tick; i++) c.lineTo(path[i][0] + 0.5, path[i][1] + 0.5)
    const [a, b] = position(path, tick)
    c.lineTo(a + 0.5, b + 0.5)
    c.stroke()
  }
  circle(start[0] + 0.5, start[1] + 0.5, 0.23, '#2964ee')
  circle(start[0] + 0.5, start[1] + 0.5, 0.11, 'white')
  const [gx, gy] = goal
  circle(gx + 0.5, gy + 0.5, 0.59, '#ffbc2b')
  circle(gx + 0.5, gy + 0.5, 0.39, '#fff')
  circle(gx + 0.5, gy + 0.5, 0.23, '#ec9500')
  const [x, y] = path.length ? position(path, tick) : start
  circle(x + 0.5, y + 0.5, 0.71, '#2666ff24')
  rect(x - 0.02, y + 0.21, 1.04, 0.62, '#122744', 0.13)
  rect(x + 0.06, y + 0.04, 0.88, 0.92, '#1b56e6', 0.22)
  rect(x + 0.12, y + 0.09, 0.76, 0.72, '#3679ff', 0.16)
  rect(x + 0.21, y + 0.29, 0.58, 0.31, '#102955', 0.12)
  for (const offset of [0.35, 0.65])
    circle(x + offset, y + 0.44, 0.066, 'white')
  rect(x + 0.37, y + 0.7, 0.26, 0.05, 'white')
}

export function floor(
  c: CanvasRenderingContext2D,
  layout: Pick<Layout, 'width' | 'height' | 'obstacles'>,
  hover: Point | null = null,
) {
  const { width: w, height: h, obstacles } = layout
  const size = c.canvas.width / (w + pad * 2)
  c.setTransform(size, 0, 0, size, 0, 0)
  c.clearRect(0, 0, w + 3, h + 3)
  c.translate(pad, pad)
  const rect = (
    x: number,
    y: number,
    a: number,
    b: number,
    color: string,
    r = 0,
  ) => {
    c.fillStyle = color
    c.beginPath()
    c.roundRect(x, y, a, b, r)
    c.fill()
  }
  const circle = (x: number, y: number, r: number, color: string) => {
    c.beginPath()
    c.arc(x, y, r, 0, Math.PI * 2)
    c.fillStyle = color
    c.fill()
  }
  rect(0, 0, w, h, '#fafbfd')
  c.textAlign = 'center'
  c.textBaseline = 'middle'
  c.font = Math.min(0.56, Math.max(0.4, w / 48)) + 'px monospace'
  c.fillStyle = '#637187'
  c.lineWidth = 0.03
  c.strokeStyle = '#d9e0e9'
  c.beginPath()
  const step = Math.ceil(Math.max(w, h) / 26)
  for (let x = 0; x <= w; x++) {
    c.moveTo(x, 0)
    c.lineTo(x, h)
    if (x < w && !(x % step)) c.fillText(String(x), x + 0.5, -0.49)
  }
  for (let y = 0; y <= h; y++) {
    c.moveTo(0, y)
    c.lineTo(w, y)
    if (y < h && !(y % step)) c.fillText(String(y), -0.58, y + 0.5)
  }
  c.stroke()
  for (const [x, y] of obstacles) {
    rect(x + 0.035, y + 0.04, 0.93, 0.94, '#29384d', 0.09)
    rect(x + 0.09, y + 0.09, 0.82, 0.74, '#52647b', 0.045)
    rect(x + 0.12, y + 0.11, 0.76, 0.055, '#8796a9')
    rect(x + 0.17, y + 0.3, 0.66, 0.36, '#45576d', 0.04)
    rect(x + 0.37, y + 0.38, 0.26, 0.075, '#96a5b7')
  }
  if (hover) rect(...hover, 1, 1, '#2863fc38')
  return { rect, circle }
}
