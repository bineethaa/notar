import React,{useRef,useState,useMemo} from 'react'
import {forceCenter,forceCollide,forceLink,forceManyBody,forceSimulation} from 'd3-force'
import {Minus,Plus,RotateCcw,Heading2,Bold,Italic,ListChecks,Table,Link2,Quote,Code,Columns2,Maximize,Minimize} from 'lucide-react'
import {mask} from './privacy.mjs'
export function Graph({nodes,edges,go}){
 const [q,Q]=useState(''),[orphans,O]=useState(true),[labels,L]=useState(true),[hover,H]=useState(null)
 const [view,V]=useState({x:0,y:0,z:1}),drag=useRef(null)
 const {points,links}=useMemo(()=>{
 const connected=new Set(edges.flat()),points=nodes.filter(n=>(orphans||connected.has(n))&&mask(n).toLowerCase().includes(q.toLowerCase())).map(id=>({id,degree:0,label:mask(id.split('/').pop().replace(/\.md$/,''))}))
 const index=new Map(points.map(p=>[p.id,p]))
 const links=edges.filter(([a,b])=>index.has(a)&&index.has(b)&&a!==b).map(([a,b])=>{index.get(a).degree++;index.get(b).degree++;return{source:a,target:b}})
 forceSimulation(points).force('links',forceLink(links).id(p=>p.id).distance(108)).force('charge',forceManyBody().strength(-330)).force('avoid',forceCollide(44)).force('center',forceCenter()).stop().tick(90)
 return {points,links}
 },[q,orphans,nodes.join('|'),JSON.stringify(edges)])
 const near=new Set(links.filter(l=>l.source===hover||l.target===hover).flatMap(l=>[l.source,l.target]))
 const fit=points.reduce((v,p)=>Math.min(v,340/Math.abs(p.x),245/Math.abs(p.y)),1)
 function zoom(k){V(v=>k?{...v,z:Math.min(12,Math.max(.15,v.z*k))}:{x:0,y:0,z:1})}
 return <div className="network"><div className="graphTools"><input type="search" value={q} placeholder="Filter graph" onChange={e=>Q(e.target.value)}/><span>{points.length} notes</span><label><input type="checkbox" checked={orphans} onChange={()=>O(!orphans)}/>Unlinked</label><label><input type="checkbox" checked={labels} onChange={()=>L(!labels)}/>Labels</label><button title="Zoom out" onClick={()=>zoom(.8)}><Minus/></button><button title="Zoom in" onClick={()=>zoom(1.25)}><Plus/></button><button title="Reset view" onClick={()=>zoom(0)}><RotateCcw/></button></div>
 <svg viewBox="-425 -300 850 600" className="map" onWheel={e=>zoom(Math.exp(-e.deltaY*.002))} onPointerDown={e=>{if(e.target.closest('[role=button]'))return;e.currentTarget.setPointerCapture(e.pointerId);drag.current=[e.clientX,e.clientY]}} onPointerMove={e=>{if(!drag.current)return;const [x,y]=drag.current,k=1/e.currentTarget.getScreenCTM().a;drag.current=[e.clientX,e.clientY];V(v=>({...v,x:v.x+k*(e.clientX-x),y:v.y+k*(e.clientY-y)}))}} onPointerCancel={()=>drag.current=null} onPointerUp={()=>drag.current=null}>
 <g transform={'translate('+view.x+' '+view.y+') scale('+view.z*fit+')'}>
 {links.map(({source:a,target:b},i)=><line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} style={{opacity:hover?(hover===a||hover===b?1:.13):.65}}/>)}
 {points.map(p=><g key={p.id} tabIndex={0} role="button" aria-label={p.label} onKeyDown={e=>e.key==='Enter'&&go(p.id)} onMouseEnter={()=>H(p)} onMouseLeave={()=>H(null)} onClick={()=>go(p.id)} opacity={!hover||hover===p||near.has(p)?1:.22} transform={'translate('+p.x+' '+p.y+')'}><circle r={5+2*Math.sqrt(p.degree)} fill={p===hover||p.degree>2?'var(--accent)':'var(--sub)'}/>{(labels||p===hover)&&<text y="27" textAnchor="middle" fontSize="14">{p.label.length>23&&p!==hover?p.label.slice(0,21)+'…':p.label}</text>}</g>)}
 </g></svg></div>
}
export function Writer({body,change,preview,focus,toggle}){
 const ref=useRef(),[split,S]=useState(false)
 const format=(a,b='',hint='')=>{const t=ref.current,start=t.selectionStart,end=t.selectionEnd,sel=body.slice(start,end)||hint
 t.focus();t.setRangeText(a+sel+b,start,end,'end');change(t.value);t.setSelectionRange(start+a.length,start+a.length+sel.length)}
 const buttons=[[Heading2,'Heading','## ','','Heading'],[Bold,'Bold','**','**','bold'],[Italic,'Italic','*','*','italic'],[ListChecks,'Checklist','\n- [ ] ','','Task'],[Quote,'Quote','\n> ','','Quote'],[Link2,'Wiki link','[[',']]','Note'],[Table,'Table','\n| Item | Notes |\n| --- | --- |\n| ',' |  |\n','Example'],[Code,'Code block','\n```\n','\n```\n','Code']]
 return <div className="writer"><div className="format">{buttons.map(([I,label,...args])=><button key={label} title={label} onMouseDown={e=>e.preventDefault()} onClick={()=>format(...args)}><I/></button>)}<span className="grow"/><button className={split?'on':''} title="Split preview" onClick={()=>S(!split)}><Columns2/></button><button title={focus?'Exit focus':'Focus mode'} onClick={toggle}>{focus?<Minimize/>:<Maximize/>}</button></div>
 <div className="writing"><textarea ref={ref} autoFocus aria-label="Markdown editor" value={body} onChange={e=>change(e.target.value)} onKeyDown={e=>{if((e.metaKey||e.ctrlKey)&&['b','i'].includes(e.key)){e.preventDefault();const m=e.key==='b'?'**':'*';format(m,m,'text')}}}/>{split&&<div className="live">{preview}</div>}</div></div>
}
