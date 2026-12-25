import React,{useState,useEffect,useRef} from "react"
import {Folder,Layers,NotebookTabs,Image,Files,Search,ChevronLeft,ChevronRight,PanelLeftClose,RefreshCw,FileText,Network,Plus,Minus,LocateFixed,ArrowUp,Pin} from "lucide-react"
const mac=window.NotarMac
const fmt=n=>Number(n||0).toLocaleString("en-US")
const label=n=>n.split("/").pop().replace(/\.(md|markdown)$/i,"")
const parent=n=>n.split("/").slice(0,-1).join("/")
const kinds={All:Layers,Notes:NotebookTabs,Images:Image,Documents:Files,Other:FileText}
const blank={items:[],folders:[],counts:{},total:0,offset:0}
export function useVault(enabled){
 const [filter,setFilter]=useState({kind:"All",folder:"",q:"",offset:0,sort:"Recent"})
 const [result,setResult]=useState(blank),[busy,B]=useState(false),[error,E]=useState(""),[version,tick]=useState(0)
 const [progress,P]=useState(mac?.progress||""),[updating,U]=useState(false)
 function set(delta){setFilter(prev=>({...prev,offset:0,...("folder" in delta||"kind" in delta?{direct:false}:{}),...delta}))}
 useEffect(()=>{
  if(!enabled)return
  mac.catalogDone=ok=>{U(false);if(ok)tick(n=>n+1);else E("Could not refresh files. Try again.")}
  mac.indexStatus=(text,running)=>P(text||"")
  return ()=>{mac.catalogDone=null;mac.indexStatus=null}
 },[enabled])
 useEffect(()=>{
  if(!enabled)return
  let live=true
  B(true);E("")
  const timer=setTimeout(async()=>{
   try{
    let r=await mac.request({op:"browse",...filter})
    if(live){setResult(r);if(r.pending)U(true)}
   }catch(e){if(live)E(e.message)}
   finally{if(live)B(false)}
  },filter.q?380:10)
  return ()=>{live=false;clearTimeout(timer)}
 },[enabled,filter,version])
 async function refresh(){U(true);try{await mac.request({op:"refreshCatalog"})}catch(e){U(false);E(e.message)}}
 return {filter,result,busy,error,set,progress,refresh,updating,reload:()=>tick(n=>n+1)}
}
export function VaultPane({vault,active,open,close,newNote,newFolder,marks,graph}){
 const {filter:f,result:r,set,busy,error,refresh,updating,progress}=vault
 const [jump,J]=useState(""),[limit,more]=useState(80)
 const rows=useRef()
 useEffect(()=>{rows.current?.scrollTo(0,0);J("")},[r])
 const enter=folder=>{set({folder,q:""});more(80)}
 const sum=Object.values(r.counts).reduce((a,b)=>a+b,0)
 return <div className="library vaultPane">
 <aside><header><strong title={mac.name}>{mac.name}</strong><span className="grow"/><button title="Close library" onClick={close}><PanelLeftClose/></button></header>
 <section>
 {Object.entries(kinds).map(([k,I])=><button key={k} className={"row "+(k===f.kind&&!f.folder?"on":"")} onClick={()=>set({kind:k,folder:"",q:""})}><I/><span>{k==="All"?"All files":k}</span><small>{fmt(k==="All"?sum:r.counts[k])}</small></button>)}
 <button className="row" onClick={graph}><Network/>Vault graph</button>
 <h4>Folders <span className="grow"/><button title="Create folder" onClick={()=>newFolder(f.folder)}><Plus/></button></h4>
 {f.folder&&<button className="row on" title={f.folder} onClick={()=>enter(parent(f.folder))}><ArrowUp/><span>{f.folder.split("/").pop()}</span></button>}
 {r.folders.slice(0,limit).map(([n,num])=><button className="row" key={n} title={n} onClick={()=>enter(f.folder?f.folder+"/"+n:n)}><Folder/><span>{n}</span><small>{fmt(num)}</small></button>)}
 {r.folders.length>limit&&<button className="row" onClick={()=>more(n=>n+100)}>More folders</button>}
 {!!marks.length&&<h4>Pinned</h4>}{marks.map(n=><button className="row" key={n} title={n} onClick={()=>open(n)}><Pin/><span>{label(n)}</span></button>)}
 </section>
 <div className="vaultStatus"><button title="Refresh vault inventory" disabled={updating} onClick={refresh}><RefreshCw/>{updating?"Refreshing…":"Refresh files"}</button>
 <button onClick={()=>mac.index()}>{mac.indexing?"Pause link index":"Index text & links"}</button>
 <small>{progress||fmt(mac.indexed)+" notes indexed for links"}</small></div>
 </aside>
 <aside className="previews"><header><strong title={f.folder}>{f.folder?f.folder.split("/").pop():f.kind==="All"?"All files":f.kind}</strong><span className="grow"/><button title="New note here" onClick={()=>newNote(f.folder)}><Plus/></button></header>
 <section ref={rows}><label className="vaultSearch"><Search/><input aria-label="Search all paths" type="search" placeholder="Search file names or paths" value={f.q} onChange={e=>set({q:e.target.value})}/></label>
 <div className="order"><span>{busy?"Loading…":fmt(r.total)+" files"}</span><select className="sort" value={f.sort} aria-label="Sort files" onChange={e=>set({sort:e.target.value})}>{["Recent","Oldest","Path","Reverse"].map(s=><option key={s}>{s}</option>)}</select></div>
 {error&&<p role="alert">{error}</p>}
 {r.pending&&<p>Building your file list…</p>}
 {!busy&&!error&&!r.pending&&!r.total&&<p>No files match this view.</p>}
 {r.items.map(x=><button key={x.name} title={x.name} className={"preview "+(active===x.name?"on":"")} onClick={()=>open(x.name)}><strong>{label(x.name)}</strong><span>{parent(x.name)||mac.name}</span><small>{x.kind} · {new Date(x.modified).toLocaleDateString()}</small></button>)}
 </section>
 {r.total>80&&<div className="vaultPager"><button title="Previous files" disabled={busy||!r.offset} onClick={()=>set({offset:r.offset-80})}><ChevronLeft/></button><input aria-label="File page" inputMode="numeric" value={jump||String(1+r.offset/80)} onFocus={e=>e.target.select()} onChange={e=>J(e.target.value.replace(/\D/g,""))} onKeyDown={e=>{if(e.key==="Enter"&&jump)set({offset:Math.max(0,+jump-1)*80})}}/> / {fmt(Math.ceil(r.total/80))}<button title="Next files" disabled={busy||r.offset+80>=r.total} onClick={()=>set({offset:r.offset+80})}><ChevronRight/></button></div>}
 </aside></div>
}


// At vault scale a branch represents its complete subtree. Expand a branch
// before requesting file paths so rendering never depends on vault size.
export function VaultMap({vault,open}){
 const {result:r,filter:f,set,busy,error}=vault
 const [scale,Z]=useState(1),[pos,move]=useState([0,0]),[page,pageTo]=useState(0)
 const drag=useRef(),view=useRef()
 const [mode,M]=useState("Folders")
 useEffect(()=>{Z(1);move([0,0]);pageTo(0)},[r,mode])
 if(mode==="All points")return <AllPoints vault={vault} open={open} back={()=>M("Folders")}/>
 const root=f.folder?f.folder.split("/").pop():mac.name
 const groups=r.folders.filter(x=>x[1])
 const folders=mode==="Folders"&&groups.length>0&&r.total>80
 const direct=r.total-groups.reduce((n,x)=>n+x[1],0)
 const list=folders?[...groups.sort((a,b)=>b[1]-a[1]).map(([name,count])=>({name,count,folder:true})),...(direct>0?[{name:"Loose files",count:direct,direct:true}]:[])]:r.items
 const offset=folders?page*80:r.offset,total=folders?list.length:r.total
 const visible=folders?list.slice(offset,offset+80):list
 const palette=["#85974a","#b58a49","#578f87","#9383b7","#c37759","#5984a8"]
 function choose(x){
  if(x.direct){M("Files");set({direct:true})}
  else if(x.folder)set({folder:[f.folder,x.name].filter(Boolean).join("/")})
  else open(x.name)
 }
 function zoom(n){Z(z=>Math.min(12,Math.max(.45,z*n)))}
 function reset(){Z(1);move([0,0])}
 const points=visible.map((x,i)=>{
   const a=i*2.399963-1.12,t=Math.sqrt((i+.9)/visible.length),dist=85+201*t
   return {...x,x:dist*Math.cos(a)*1.19,y:dist*Math.sin(a),radius:folders?Math.min(37,8+32*Math.sqrt(x.count/Math.max(1,r.total))):6}
 })
 const positions=new Map(points.map(p=>[p.name,p]))
 return <div className="vaultMap">
 <div className="mapHead"><strong title={f.folder}>{root}</strong><span>{fmt(r.total)} files</span>
 {f.folder&&<button onClick={()=>set({folder:parent(f.folder),direct:false})}><ArrowUp/>Up</button>}
 <button onClick={()=>{set({folder:"",kind:"All",q:"",direct:false});M("Folders")}}>Whole vault</button>
 <button onClick={()=>M("All points")}>All file nodes</button><button onClick={()=>{M(folders?"Files":"Folders");set({direct:false})}}>{folders?"File nodes":"Folders"}</button></div>
 <div className="mapSpace">
 <svg ref={view} aria-label="Vault graph" viewBox="-430 -340 860 680" onWheel={e=>zoom(Math.exp(-e.deltaY*.002))}
 onPointerDown={e=>{if(e.target!==view.current)return;e.currentTarget.setPointerCapture(e.pointerId);drag.current=[e.clientX,e.clientY,...pos]}}
 onPointerMove={e=>{const d=drag.current;if(!d)return;const k=Math.max(860/view.current.clientWidth,680/view.current.clientHeight);move([d[2]+k*(e.clientX-d[0]),d[3]+k*(e.clientY-d[1])])}} onPointerUp={()=>drag.current=null} onPointerCancel={()=>drag.current=null}>
 <g transform={"translate("+pos.join(" ")+") scale("+scale+")"}>
 {points.map(p=><line key={p.name} x2={p.x} y2={p.y} stroke="currentColor" opacity={folders?.2:.08}/>)}
 {!folders&&r.links?.map(([a,b],i)=>{let m=positions.get(a),n=positions.get(b);return m&&n?<line key={i} x1={m.x} y1={m.y} x2={n.x} y2={n.y} stroke="var(--accent)" strokeWidth="2"/>:null})}
 <circle r="18" fill="var(--action)" stroke="var(--accent)"/><text y="40">{root.slice(0,25)}</text>
 {points.map((p,i)=><g key={p.name} transform={"translate("+p.x+" "+p.y+")"} tabIndex="0" role="button" aria-label={p.name} onKeyDown={e=>{if(e.key==="Enter")choose(p)}} onClick={()=>choose(p)}>
 <title>{p.name}{p.count?" · "+fmt(p.count):""}</title>
 {folders&&<circle r={p.radius+7} fill={palette[i%6]} opacity=".12"/>}
 <circle r={p.radius} fill={palette[i%6]}/>
 {folders&&Array.from({length:Math.min(42,Math.ceil(Math.log2(p.count+1)*3))},(_,j)=><circle key={j} cx={Math.sin(j*2.4)*Math.sqrt(j)*p.radius/7} cy={Math.cos(j*2.4)*Math.sqrt(j)*p.radius/7} r="1.2" fill="white" opacity=".68"/>)}
 <text className={points.length>19&&scale<1.6?"zoomLabel":""} y={p.radius+20}>{label(p.name).slice(0,23)}{p.count&&<tspan x="0" dy="16">{fmt(p.count)}</tspan>}</text>
 </g>)}</g></svg>
 {(!points.length||busy)&&<div className="mapNotice">{busy?"Loading graph…":error||"No matches in this view"}</div>}
 <div className="mapZoom"><button title="Zoom out" onClick={()=>zoom(.8)}><Minus/></button><button title="Fit graph" onClick={reset}><LocateFixed/></button><button title="Zoom in" onClick={()=>zoom(1.25)}><Plus/></button></div></div>
 <div className="mapHead"><span>{folders?"Folder totals · Select a group to explore":"Folder spokes · Indexed links on this page"}</span>
 {total>80&&<><button disabled={!offset||busy} onClick={()=>folders?pageTo(page-1):set({offset:offset-80})}><ChevronLeft/></button>{fmt(offset+1)}–{fmt(offset+points.length)} of {fmt(total)}<button disabled={offset+80>=total||busy} onClick={()=>folders?pageTo(page+1):set({offset:offset+80})}><ChevronRight/></button></>}</div>
 </div>
}


// Inventory row IDs are contiguous within each atomic catalog build. Render
// one point per row without transferring a million path strings to WebKit.
function AllPoints({vault,open,back}){
 const ref=useRef(),change=useRef(()=>{}),[selected,S]=useState(null),[count,N]=useState(0),[err,E]=useState(""),[linkCount,C]=useState(0)
 useEffect(()=>{
  let live=true,dispose=()=>{}
  mac.request({op:"points"}).then(({count,stamp,links})=>{
   if(!live)return
   N(count);C(links.length)
   const c=ref.current,ctx=c.getContext("2d"),side=1600
   const bitmap=document.createElement("canvas")
   bitmap.width=bitmap.height=side
   const pixels=bitmap.getContext("2d"),image=pixels.createImageData(side,side)
   const pts=new Float32Array(2*count)
   const colors=[[114,143,73],[143,128,178],[65,140,140],[181,138,73],[99,136,167]]
   for(let i=0;i<count;i++){
    const a=i*2.399963229728653,r=Math.sqrt((i+.5)/count)*.493
    const x=pts[2*i]=.5+r*Math.cos(a),y=pts[2*i+1]=.5+r*Math.sin(a)
    const t=4*(Math.floor(x*side)+side*Math.floor(y*side)),color=colors[Math.floor(i/count*colors.length)]
    image.data[t]=color[0];image.data[t+1]=color[1];image.data[t+2]=color[2];image.data[t+3]=255
   }
   pixels.putImageData(image,0,0)
   let z=1,x=0,y=0,w,h,drag,frame,chosen=-1,seq=0
   const span=()=>Math.min(w,h)*z
   function draw(){
    const size=span(),a=w/2+x-size/2,b=h/2+y-size/2
    ctx.clearRect(0,0,w,h)
    if(z<5&&count>15000){ctx.drawImage(bitmap,a,b,size,size)}
    else{
     const radius=Math.min(5,Math.max(1.1,size/Math.sqrt(count)*.25))
     ctx.fillStyle=getComputedStyle(c).getPropertyValue("--accent")
     for(let i=0;i<pts.length;i+=2){
      const px=a+pts[i]*size,py=b+pts[i+1]*size
      if(px<0||px>w||py<0||py>h)continue
      ctx.beginPath();ctx.arc(px,py,radius,0,Math.PI*2);ctx.fill()
     }
    }
    ctx.strokeStyle="#8b8da890";ctx.beginPath()
    for(const [u,v] of links){ctx.moveTo(a+size*pts[2*u],b+size*pts[2*u+1]);ctx.lineTo(a+size*pts[2*v],b+size*pts[2*v+1])}
    ctx.stroke()
    if(chosen>=0){ctx.strokeStyle="#f39a20";ctx.lineWidth=2;ctx.beginPath();ctx.arc(a+pts[chosen]*size,b+pts[chosen+1]*size,8,0,7);ctx.stroke();ctx.lineWidth=1}
   }
   function paint(){cancelAnimationFrame(frame);frame=requestAnimationFrame(draw)}
   change.current=(factor,px=0,py=0)=>{
    if(!factor){z=1;x=y=0}
    else{let next=Math.max(.6,Math.min(128,z*factor));x=px+(x-px)*next/z;y=py+(y-py)*next/z;z=next}
    paint()
   }
   const resize=new ResizeObserver(()=>{
    w=c.clientWidth;h=c.clientHeight
    const d=window.devicePixelRatio||1;c.width=w*d;c.height=h*d;ctx.setTransform(d,0,0,d,0,0);paint()
   })
   resize.observe(c)
   c.onwheel=e=>{e.preventDefault();change.current(Math.exp(-e.deltaY*.003),e.offsetX-w/2,e.offsetY-h/2)}
   c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,x,y]}
   c.onpointermove=e=>{if(drag){x=drag[2]+e.clientX-drag[0];y=drag[3]+e.clientY-drag[1];paint()}}
   c.onpointercancel=()=>drag=null
   c.onpointerup=async e=>{
    const d=drag;drag=null
    if(!d||Math.hypot(d[0]-e.clientX,d[1]-e.clientY)>4)return
    const u=.5+(e.offsetX-w/2-x)/span(),v=.5+(e.offsetY-h/2-y)/span()
    let best=(12/span())**2;chosen=-1
    for(let i=0;i<pts.length;i+=2){const dist=(pts[i]-u)**2+(pts[i+1]-v)**2;if(dist<best){best=dist;chosen=i}}
    paint();S(null);E("");let token=++seq
    if(chosen<0)return
    try{const item=await mac.request({op:"point",stamp,row:1+chosen/2});if(live&&seq===token)S(item)}
    catch(e){if(live)E(e.message)}
   }
   dispose=()=>{resize.disconnect();cancelAnimationFrame(frame);c.onpointerdown=c.onpointerup=c.onpointermove=c.onwheel=null}
  }).catch(e=>{if(live)E(e.message)})
  return ()=>{live=false;dispose()}
 },[mac.indexing])
 return <div className="vaultMap"><div className="mapHead"><strong>All files</strong><span>{fmt(count)} nodes · {fmt(linkCount)} indexed links shown</span><button onClick={back}>Folder view</button></div>
 <div className="mapSpace"><canvas style={{width:"100%",height:"100%",position:"absolute",cursor:"crosshair",touchAction:"none"}} ref={ref} aria-label="All vault files"/>
 {(!count||err)&&<div className="mapNotice">{err||"Preparing file positions…"}</div>}
 <div className="mapZoom"><button onClick={()=>change.current(.6)}><Minus/></button><button onClick={()=>change.current(0)}><LocateFixed/></button><button onClick={()=>change.current(1.6)}><Plus/></button></div></div>
 <div className="mapHead">{selected?<><span style={{overflowWrap:"anywhere"}}>{selected.name}</span><button onClick={()=>open(selected.name)}>{selected.kind==="Notes"?"Open note":"Show in Finder"}</button></>:<span>{vault.progress||"Zoom to separate files. Click a point to see its path."}</span>}</div></div>
}
