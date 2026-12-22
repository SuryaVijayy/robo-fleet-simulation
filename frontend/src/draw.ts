import type { Layout, Point } from './api'
import { position } from './playback'

export const pad = 1.1
export function draw(c:CanvasRenderingContext2D, layout:Layout, path:Point[], tick:number, hover:Point|null) {
  const {width:w,height:h,start,goal,obstacles} = layout
  const size = c.canvas.width / (w+pad*2)
  c.setTransform(size,0,0,size,0,0)
  c.clearRect(0,0,w+3,h+3)
  c.translate(pad,pad)
  const rect = (x:number,y:number,a:number,b:number,color:string,r=0) => {
    c.fillStyle=color
    c.beginPath()
    c.roundRect(x,y,a,b,r)
    c.fill()
  }
  const circle = (x:number,y:number,r:number,color:string) => {
    c.beginPath()
    c.arc(x,y,r,0,Math.PI*2)
    c.fillStyle=color
    c.fill()
  }
  rect(0,0,w,h,'#fafbfd')
  c.textAlign='center'
  c.textBaseline='middle'
  c.font=Math.min(.56, Math.max(.4, w/48))+'px monospace'
  c.fillStyle='#637187'
  c.lineWidth=.03
  c.strokeStyle='#d9e0e9'
  c.beginPath()
  const step = Math.ceil(Math.max(w,h)/26)
  for(let x=0;x<=w;x++){
    c.moveTo(x,0); c.lineTo(x,h)
    if(x<w && !(x%step)) c.fillText(String(x),x+.5,-.49)
  }
  for(let y=0;y<=h;y++){
    c.moveTo(0,y); c.lineTo(w,y)
    if(y<h && !(y%step)) c.fillText(String(y),-.58,y+.5)
  }
  c.stroke()
  for(const [x,y] of obstacles) {
    rect(x+.035,y+.04,.93,.94,'#29384d',.09)
    rect(x+.09,y+.09,.82,.74,'#52647b',.045)
    rect(x+.12,y+.11,.76,.055,'#8796a9')
    rect(x+.17,y+.3,.66,.36,'#45576d',.04)
    rect(x+.37,y+.38,.26,.075,'#96a5b7')
  }
  if(hover) rect(...hover,1,1,'#2863fc38')
  if(path.length>1) {
    c.strokeStyle='#316aff'
    c.lineCap='round'; c.lineJoin='round'
    c.lineWidth=.13
    c.setLineDash([.18,.25])
    c.beginPath()
    for(const [x,y] of path) c.lineTo(x+.5,y+.5)
    c.stroke()
    c.setLineDash([])
    c.beginPath()
    for(let i=0;i<=tick;i++) c.lineTo(path[i][0]+.5,path[i][1]+.5)
    const [a,b]=position(path,tick)
    c.lineTo(a+.5,b+.5)
    c.stroke()
  }
  circle(start[0]+.5,start[1]+.5,.23,'#2964ee')
  circle(start[0]+.5,start[1]+.5,.11,'white')
  const [gx,gy]=goal
  circle(gx+.5,gy+.5,.59,'#ffbc2b')
  circle(gx+.5,gy+.5,.39,'#fff')
  circle(gx+.5,gy+.5,.23,'#ec9500')
  const [x,y]=path.length ? position(path,tick) : start
  circle(x+.5,y+.5,.71,'#2666ff24')
  rect(x-.02,y+.21,1.04,.62,'#122744',.13)
  rect(x+.06,y+.04,.88,.92,'#1b56e6',.22)
  rect(x+.12,y+.09,.76,.72,'#3679ff',.16)
  rect(x+.21,y+.29,.58,.31,'#102955',.12)
  for(const offset of [.35,.65]) circle(x+offset,y+.44,.066,'white')
  rect(x+.37,y+.7,.26,.05,'white')
}
