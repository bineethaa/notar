import React,{useEffect,useRef,useState} from 'react'
import {forceCenter,forceCollide,forceLink,forceManyBody,forceSimulation} from 'd3-force'
import {Minus,Plus,RotateCcw} from 'lucide-react'
import {mask as redact} from './privacy.mjs'
export function Graph({nodes,edges,go}){
 const canvas=useRef(),[q,Q]=useState(''),[orphans,O]=useState(true),[labels,L]=useState(true),[count,C]=useState(0)
 const view=useRef({x:0,y:0,z:1}),paint=useRef(()=>{})
 function zoom(k){const v=view.current;view.current=k?{...v,z:Math.min(6,Math.max(.12,v.z*k))}:{x:0,y:0,z:1};paint.current()}
 useEffect(()=>{
 const el=canvas.current,ctx=el.getContext('2d')
 if(!ctx)return
 const connected=new Set(edges.flat()),points=nodes.filter(n=>(orphans||connected.has(n))&&redact(n).toLowerCase().includes(q.toLowerCase())).map(id=>({id,degree:0,label:redact(id.split('/').pop().replace(/\.md$/,''))}))
 C(points.length)
 const index=new Map(points.map(p=>[p.id,p]))
 const links=edges.filter(([a,b])=>index.has(a)&&index.has(b)&&a!==b).map(([a,b])=>{index.get(a).degree++;index.get(b).degree++;return{source:a,target:b}})
 const sim=forceSimulation(points).force('links',forceLink(links).id(p=>p.id).distance(102)).force('charge',forceManyBody().strength(-310)).force('avoid',forceCollide(39)).force('center',forceCenter())
 let hover=null,drag=null,w,h
 const draw=paint.current=()=>{
 const {x,y,z}=view.current
 const style=getComputedStyle(el)
 ctx.clearRect(0,0,w,h);ctx.save();ctx.translate(w/2+x,h/2+y);ctx.scale(z,z)
 const near=new Set([hover])
 for(const {source:a,target:b} of links){
 const hot=a===hover||b===hover
 if(hot){near.add(a);near.add(b)}
 ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.strokeStyle=hot?'#909dff':'#8b8da855';ctx.lineWidth=(hot?1.8:1)/z;ctx.stroke()
 }
 for(const p of points){
 const r=4+Math.sqrt(p.degree)*2
 ctx.globalAlpha=hover&&!near.has(p)?.24:1
 ctx.fillStyle=style.getPropertyValue(p===hover||p.degree>2?'--accent':'--sub')
 ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);ctx.fill()
 if(p===hover||(labels&&z>.53)){
 ctx.font='12px -apple-system, sans-serif';ctx.textAlign='center';ctx.fillText(p.label.length>28&&p!==hover?p.label.slice(0,26)+'…':p.label,p.x,p.y+r+15)}
 }
 ctx.restore()
 }
 const resize=new ResizeObserver(()=>{w=el.clientWidth;h=el.clientHeight;const d=window.devicePixelRatio||1;el.width=w*d;el.height=h*d;ctx.setTransform(d,0,0,d,0,0);draw()})
 resize.observe(el);sim.on('tick',draw)
 function loc(e){const v=view.current;return [(e.offsetX-w/2-v.x)/v.z,(e.offsetY-h/2-v.y)/v.z]}
 el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);drag={p:sim.find(...loc(e),14),x:e.clientX,y:e.clientY,moved:false}}
 el.onpointermove=e=>{
 if(drag){const dx=e.clientX-drag.x,dy=e.clientY-drag.y
 if(!drag.moved&&Math.hypot(dx,dy)<4)return
 drag.moved=true;drag.x=e.clientX;drag.y=e.clientY
 if(drag.p){[drag.p.fx,drag.p.fy]=loc(e);sim.alpha(.2).restart()}else{view.current.x+=dx;view.current.y+=dy}}
 hover=sim.find(...loc(e),14);el.style.cursor=hover?'pointer':'grab';draw()}
 el.onpointerup=()=>{if(drag?.p&&!drag.moved)go(drag.p.id);drag=null}
 el.onpointercancel=()=>{drag=null}
 el.onpointerleave=()=>{hover=null;draw()}
 el.onwheel=e=>{e.preventDefault();zoom(Math.exp(-e.deltaY*.002))}
 return ()=>{sim.stop();resize.disconnect();el.onwheel=el.onpointermove=el.onpointerdown=el.onpointerleave=el.onpointerup=el.onpointercancel=null}
 },[q,orphans,labels,nodes.join('|'),JSON.stringify(edges)])
 return <div className="network"><div className="graphTools"><input type="search" value={q} placeholder="Filter graph" onChange={e=>Q(e.target.value)}/><span>{count} notes</span><label><input type="checkbox" checked={orphans} onChange={()=>O(!orphans)}/>Unlinked</label><label><input type="checkbox" checked={labels} onChange={()=>L(!labels)}/>Labels</label><button title="Zoom out" onClick={()=>zoom(.8)}><Minus/></button><button title="Zoom in" onClick={()=>zoom(1.25)}><Plus/></button><button title="Reset view" onClick={()=>zoom(0)}><RotateCcw/></button></div><canvas ref={canvas} aria-label="Note graph"/><details><summary>Browse graph by name</summary>{nodes.filter(n=>redact(n).toLowerCase().includes(q.toLowerCase())).map(n=><button key={n} onClick={()=>go(n)}>{redact(n)}</button>)}</details></div>
}
