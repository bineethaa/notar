'use strict'
let vaultID='',roots=[],network=null,focusPath='',graphQuery='',agenda=[],connected=false,voices=null,simulation,day,depth=2
const localDate=(dt=new Date())=>new Date(dt-dt.getTimezoneOffset()*60000).toISOString().slice(0,10)
day=localDate()
const mark='<img src="mark.png" alt="">'
const glyph=path=>`<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${path}"/></svg>`
const tint=name=>[...name].reduce((n,c)=>(n*31+c.charCodeAt(0))%65536,0)%6||0
function chooser(paths){
 document.documentElement.classList.remove('focusNote','noSidebar')
 if(document.documentElement.classList.contains("graphScreen"))setGraphScreen(false)
 document.body.className='chooser'
 $('app').innerHTML=`<div class="gate">${mark}<h1>Notar</h1><p>Your thinking, connected.</p>
 <div class="vaults">${paths.map(p=>`<button data-op="open_vault" data-path="${esc(p)}"><span class="mini"></span><span class="fill">${esc(base(p))}<small>${esc(p)}</small></span>›</button>`).join('')}</div>
 <div class="line">${button('Open folder','chooseVault')}${button('Create vault','makeVault','primary')}</div>
 <small>Your notes stay in ordinary Markdown files on this Mac.</small></div>`
}
let expanded=new Map()
function treeRow(path){
 const entry=expanded.get(path)
 return `<div class="treeLine"><button class="twist" aria-expanded="${!!entry}" aria-label="Toggle ${esc(path)}" data-op="expandTree" data-path="${esc(path)}">${entry?'⌄':'›'}</button><button class="tree tone${tint(path.split('/')[0])}" data-op="shelf" data-path="${esc(path)}"><span class="mini"></span>${esc(base(path))}</button></div>`+(entry?`<div class="treeChildren">${entry.dirs.map(name=>treeRow(joinPath(path,name))).join('')}${entry.files.map(name=>button(name.replace(/\.md$/i,''),'read','treeNote',joinPath(path,name))).join('')}${entry.more?button('Browse all…','shelf','plain',path):''}</div>`:'')
}
function sidebar(d,count){
 const extra={14:['Organize vault',icons[1]],13:['Tags','M9 3L5 21M18 3l-4 18M3 9h18M2 15h18'],9:['Library',icons[0]],10:['Graph',icons[3]],11:['Calendar','M3 5h18v16H3z M3 10h18M8 3v4M16 3v4'],12:['Capture','M12 4v16 M4 12h16']}
 const nav=i=>`<button data-page="${i}" class="${page===i?'selected':''}">${glyph(extra[i]?.[1]||icons[i])}${extra[i]?.[0]||names[i]}${i===1&&count?'<small>'+count+'</small>':''}</button>`
 $('brand').innerHTML=`<button data-op="switchVault">${mark}<span class="fill">${esc(base(d.vault))}</span>⌄</button>`
 $('nav').innerHTML=`<button data-op="searchBox" class="searchBox">${glyph('M17 10a7 7 0 1 0-14 0 7 7 0 1 0 14 0M15 15l6 6')}Search <small>⌘ K</small></button>${[5,12,11,9,10,13,14].map(nav).join('')}
 <label>Folders</label>${roots.map(f=>treeRow(f)).join('')||'<small>New folders appear here</small>'}
 <label>Organize</label>${[0,1,2,3,4].map(nav).join('')}<label>Integrations</label>${[6,7,8].map(nav).join('')}`
}
function automation(d){
 return `<div class="row"><div class="fill">Include Downloads<div class="sub">Scan top-level files in Downloads alongside this vault’s inbox.</div></div>${toggle(d.downloads,'downloads','Include Downloads')}</div>
 <div class="row"><div class="fill">Auto File<div class="sub">Place Markdown in 01 Inbox/Auto File for conservative filing during daily runs.</div></div>${d.auto_file?button('Run now','sweep'):''}${toggle(d.auto_file,'auto_file','Auto File')}</div>`
}
function studioPage(n){
 if(n===15&&assetView){
  const a=assetView
  return `<div class="line trail">${button('‹ Files','backFiles')}<strong class="fill">${esc(a.path)}</strong>${button('Show in Finder','reveal','compact',data.vault+'/'+a.path)}</div>
  <div class="assetView">${a.jpeg?`<img alt="Local preview" src="data:image/jpeg;base64,${esc(a.jpeg)}">`:''}
  <p>${num(a.size)} bytes · ${a.jpeg?'First page or frame · ':''}${esc((a.labels||[]).join(' · '))}</p>
  <h2>${a.jpeg?'Text excerpt':'Text preview'}</h2><pre>${esc(a.text||(a.jpeg?'Analyze this folder locally to extract text.':'No text preview available.'))}</pre></div>`
 }
 if(n===14)return deepView()
 if(n===13)return `<div class="line"><h1 class="fill">Tags</h1></div>${indexBar()}<p>Choose a tag to open matching notes.</p><div class="tags">${(data.tags||[]).map(t=>button('#'+t.name+' · '+t.count,'tagSearch','',t.name)).join('')||'<p>No tags in the index yet.</p>'}</div>`
 if(n===9)return listing?.recursive?libraryView(listing):'<p>Reading files…</p>'
 if(n===10)return graphPage()
 if(n===11){
 const dt=new Date(day+'T12:00:00')
 return `<div class="line"><h1 class="fill">Calendar</h1>${button('Today','today')}${button('Open daily note','dayNote','primary')}</div><h2>${dt.toLocaleDateString(undefined,{month:'long',year:'numeric'})}</h2>
 <div class="week">${Array.from({length:7},(_,i)=>{const x=new Date(dt);x.setDate(x.getDate()+i-3);return button(x.toLocaleDateString(undefined,{weekday:'short',day:'numeric'}),'pickDay',i===3?'primary':'',localDate(x))}).join('')}</div>
 <div class="row"><input type="date" aria-label="Selected date" id="date" value="${day}"><span class="fill"></span>${button(connected?'Refresh events':'Connect Apple Calendar','events')}</div>
 ${agenda.map(e=>`<div class="row event"><small>${e.allDay?'All day':[e.start,e.end].map(t=>new Date(t*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})).join(' – ')}</small>${esc(e.title)}</div>`).join('')||'<p>'+(connected?'No events for this day.':'Calendar access is optional. Matching uses events on the selected day.')+'</p>'}`
 }
 return `<h1>Quick capture</h1><p>Type or dictate with Wispr Flow. A single matching event from the loaded calendar day supplies the heading.</p><textarea id="captureText" aria-label="Capture text" rows="8" placeholder="What’s on your mind?"></textarea><div class="line">${button('Save to inbox','captureNow','primary')}${button('Preview Wispr JSON','wisprPicker')}</div>
 ${voices?`<h2>${voices.count} new captures · ${voices.skipped} skipped</h2>${voices.sample.map(x=>`<div class="row"><small>${esc(x.date)} ${esc(x.event)}</small>${esc(x.text)}</div>`).join('')}${voices.count?button('Import into Voice','importVoices','primary'):''}`:''}`
}
let captureDraft=''
function setGraphScreen(on,notify=true){
 document.documentElement.classList.toggle('graphScreen',on)
 const toggle=$('screenToggle')
 if(toggle){
  toggle.textContent=on?'Exit full screen':'Full screen'
  toggle.setAttribute('aria-pressed',String(on))
 }
 if(notify)window.webkit.messageHandlers.desk.postMessage({op:'graphScreen',on})
}
window.leaveGraphScreen=()=>setGraphScreen(false,false)
document.addEventListener('keydown',e=>{
 if(window.NotarMac?.visible())return
 if(e.key==='Escape'&&document.documentElement.classList.contains('graphScreen')){
  e.preventDefault();e.stopPropagation();setGraphScreen(false)
 }
},true)
function mountStudio(){
 const full=document.documentElement.classList.contains('graphScreen')
 if($('universe')){
  const tools=document.createElement('div')
  tools.className='screenTools'
  tools.innerHTML='<button id="screenToggle" class="compact"></button><button id="screenFit" class="compact">Fit view</button>'
  $('universe').parentElement.append(tools)
  $('screenToggle').onclick=()=>setGraphScreen(!document.documentElement.classList.contains('graphScreen'))
  $('screenFit').onclick=()=>simulation?.fit()
  setGraphScreen(full,false)
 }else if(full)setGraphScreen(false)
 simulation?.stop();simulation=null
 if(quickFocus&&!busy&&pending==='library'&&$('fileQuery')){$('fileQuery').focus();quickFocus=false}
 if($('fileQuery'))$('fileQuery').onkeydown=e=>{if(e.key==='Enter')studioClick('filterFiles')}
 if($('graphFind'))$('graphFind').onkeydown=e=>{if(e.key==='Enter')studioClick('filterGraph')}
 if($('universe')&&network?.individual)drawIndividual(network).catch(()=>{if($('pointName'))$('pointName').textContent='Unable to draw files. Try Folder overview.'})
 else if($('universe')){mountMap();if(network?.nodes.length)drawNetwork();else $('timeline').parentElement.hidden=true}
 if($('date'))$('date').onchange=e=>{if(e.target.value)studioClick('pickDay',e.target.value)}
 if($('captureText')){
  $('captureText').value=captureDraft
  $('captureText').oninput=e=>{captureDraft=e.target.value;setDirty(dirty)}
  $('captureText').focus()
 }
}
let individual=false,branch='',graphStart=0,indexRunning=false,indexText='',flags={tags:true,attachments:true,orphans:true,unresolved:false}
function indexBar(){
 return `<div class="line"><small class="fill" id="indexState">${esc(indexText||num(data.indexedNotes)+' notes indexed · Local search and links')}</small>${button(indexRunning?'Pause indexing':'Index all notes','fullIndex','compact')}</div>`
}
function loadNetwork(){send('network',{individual,focus:focusPath,depth,query:graphQuery,branch,start:graphStart,...flags})}
const mapDefaults={size:100,fade:50,width:80,gravity:6,repel:135,distance:68,attract:40,arrows:false}
let tuning={...mapDefaults},rules=[],suggested=[],openSections=new Set(['Filters']),showPanel=true
function controls(local){
 const section=(name,html)=>`<details data-section="${name}" ${openSections.has(name)?'open':''}><summary>${name}</summary>${html}</details>`
 const slider=(key,label,min,max)=>`<label class="slider">${label}<input type="range" data-adjust="${key}" min="${min}" max="${max}" value="${tuning[key]}"></label>`
 return `<details class="graphSettings" ${showPanel?'open':''}><summary>Graph settings</summary>
 ${section('Filters',field('graphFind','Find a neighbourhood',graphQuery,'Topic or #tag')+`<div class="line"><label class="fill">Depth <select id="depth">${[1,2,3,4].map(i=>`<option ${depth===i?'selected':''}>${i}</option>`).join('')}</select></label>${button('Explore','filterGraph','compact')}</div>`+
 (local?button('Clear focus','globalGraph','compact'):Object.keys(flags).filter(k=>!branch||k!=='unresolved').map(k=>`<label class="mapCheck">${({tags:'Tags',attachments:'Attachments',orphans:'Unlinked notes',unresolved:'Unresolved links'})[k]}<input type="checkbox" data-flag="${k}" ${flags[k]?'checked':''}></label>`).join('')))}
 ${section('Groups',rules.map((r,i)=>`<div class="line"><input type="color" aria-label="Group colour" data-rule="${i}" value="${r.color}"><span class="fill">${esc(r.match)}</span>${button('Remove','removeGroup','compact',String(i))}</div>`).join('')+field('matchGroup','Match a path or tag','','e.g. Projects/')+button('Add group','addGroup','compact'))}
 ${section('Display',slider('size','Node size',40,180)+slider('fade','Label fade',0,100)+slider('width','Line width',10,240)+`<label class="mapCheck">Arrows<input id="arrows" type="checkbox" ${tuning.arrows?'checked':''}></label>`)}
 ${section('Forces',slider('gravity','Centre',1,25)+slider('repel','Repel',5,500)+slider('attract','Link strength',1,100)+slider('distance','Link distance',15,200))}
 ${button('Reset display','resetMap','plain')}</details>`
}
function mountMap(){
 document.querySelectorAll('[data-section]').forEach(d=>d.ontoggle=()=>d.open?openSections.add(d.dataset.section):openSections.delete(d.dataset.section))
 document.querySelectorAll('[data-flag]').forEach(b=>b.onchange=()=>studioClick('mapFlag',b.dataset.flag))
 document.querySelectorAll('[data-adjust]').forEach(b=>b.oninput=()=>{tuning[b.dataset.adjust]=+b.value;simulation?.adjust?.(b.dataset.adjust)})
 document.querySelectorAll('[data-rule]').forEach(b=>b.oninput=()=>{rules[+b.dataset.rule].color=b.value;simulation?.adjust?.('size')})
 $('arrows').onchange=e=>{tuning.arrows=e.target.checked;simulation?.adjust?.('size')}
}

function graphPage(){
 if(network?.individual)return individualPage(network)
 const g=network,local=!!(focusPath||graphQuery),parts=branch.split('/').filter(Boolean)
 const summary=!g?'Loading graph…':local?'Local preview · 160 nodes max · up to 22 outgoing links, 20 backlinks and 5 tags per indexed note':g.total==null?'Loading vault…':num(g.total)+' notes · '+num(g.indexed)+' indexed · '+num(g.assets)+' attachments'+(!g.cached?' · Discovering files…':'')
 return `<div class="line wrap"><h1 class="fill">Graph</h1>${button('All files','individual','primary compact')}${local||branch?button('Folder overview','globalGraph','compact'):''}${button('Fit view','fitMap','compact')}${button('Suggest links','aiLinks','compact')}${button(indexRunning?'Pause indexing':'Index all notes','fullIndex','compact')}</div>
 <small id="indexState">${esc(indexText||'')}</small>
 <div class="line trail">${button(base(data.vault),'branch','plain')}${parts.map((f,i)=>' › '+button(f,'branch','plain',parts.slice(0,i+1).join('/'))).join('')}<span class="fill"></span><small>${esc(summary)}</small></div>
 <div class="universe"><canvas id="universe" tabindex="0" aria-label="Vault graph. Scroll to zoom, drag to pan."></canvas>
 ${controls(local)}
 <div class="mapPlay">${button('Play timeline','playMap','compact')}<input type="range" id="timeline" aria-label="Show files by modification date" min="0" max="100" value="100"><small id="mapDate">All dates</small></div>
 ${g&&!g.nodes.length?'<p>No matches. Check filters or index your notes.</p>':''}</div>
 <div class="line wrap"><small class="fill">${num(g?.nodes.length)} nodes · ${num(g?.edges.length)} connections ${!local&&g?.grouped?'· Folder summary only · Choose All files for individual nodes':''} ${g?.tagCount>80?'· Top 80 tags':''}</small>
 ${g?.missing>100?'Top 100 unresolved targets':''} ${g?.start?button('Previous','mapPage','compact',String(g.start-g.limit)):''}${g?.entries>g?.limit?num(g.start+1)+'–'+num(Math.min(g.start+g.limit,g.entries))+' of '+num(g.entries):''}${g?.start+g?.limit<g?.entries?button('Next','mapPage','compact',String(g.start+g.limit)):''}</div>${suggested.map(l=>`<div class="row">${button(base(l.source),'read','plain',l.source)} ↔ ${button(base(l.target),'read','plain',l.target)}<small>${esc(l.reason)}</small></div>`).join('')}`
}
function studioClick(op,path){
 if(op.startsWith('deep')){deepAction(op,path);return true}
 switch(op){
 case 'switchVault':{
  const close=()=>{setDirty(false);vaultID='';send('vaults')}
  if(dirty||captureDraft)ask('Leave this vault?', 'Unsaved note and capture drafts will be discarded.',close)
  else close()
  break
 }
 case 'expandTree':
  if(expanded.has(path)){expanded.delete(path);render()}else send('tree',{path})
  break
 case 'backFiles':page=9;render();break
 case 'shelf':page=9;loadFiles(path);break
 case 'refreshFiles':loadFiles(listing.folder,listing.type,listing.filter,listing.offset,true);break
 case 'fileType':case 'filterFiles':loadFiles(listing.folder,op==='fileType'?path:listing.type,$('fileQuery').value);break
 case 'compose':page=5;workspaceClick('newNote');break
 case 'searchBox':navigate(5);$('find').focus();break
 case 'downloads':case 'auto_file':
  if(data[op])send(op,{on:false})
  else ask('Enable this folder?',op==='downloads'?'Daily filing can move confident matches from Downloads.':'Create 01 Inbox/Auto File for automatic Markdown filing.',()=>send(op,{on:true}))
  break
 case 'fullIndex':window.webkit.messageHandlers.desk.postMessage({op:indexRunning?'pauseIndex':'startIndex'});break
 case 'aiLinks':{
  if(!data.connection){navigate(6);break}
  const paths=(network?.nodes||[]).filter(n=>['note','map','readme','daily'].includes(n.kind)).slice(0,20).map(n=>n.id)
  if(paths.length<2){$('banner').textContent='Open a folder or search until at least two notes are visible.';break}
  ask('Suggest links with '+data.connection.name+'?', 'Send titles and the first 450 characters of these notes to the selected model. Suggestions are temporary. '+paths.join(' · '),()=>send('suggest_links',{paths,consent:true}));break
 }
 case 'addGroup':{
  const match=$('matchGroup').value.trim()
  if(match){rules.unshift({match,color:['#ef9ab9','#85deb3','#edb86c','#a298ff'][rules.length%4]});render()}break
 }
 case 'removeGroup':rules.splice(+path,1);render();break
 case 'resetMap':tuning={...mapDefaults};render();break
 case 'playMap':simulation?.play?.();break
 case 'fitMap':simulation?.fit?.();break
 case 'branch':branch=path;focusPath=graphQuery='';graphStart=0;loadNetwork();break
 case 'mapPage':graphStart=+path;loadNetwork();break
 case 'mapFlag':flags[path]=!flags[path];loadNetwork();break
 case 'individual':individual=true;branch=focusPath=graphQuery='';graphStart=0;loadNetwork();break
 case 'globalGraph':case 'localGraph':individual=false;branch='';graphStart=0;focusPath=op==='localGraph'?note.path:'';graphQuery='';navigate(10);break
 case 'filterGraph':graphQuery=$('graphFind').value;depth=+$('depth').value;loadNetwork();break
 case 'today':case 'pickDay':day=op==='today'?localDate():path;agenda=[];voices=null;render();if(connected)send('calendar',{date:day});break
 case 'events':send('calendar',{date:day,connect:true});break
 case 'dayNote':guardDraft(()=>send('day',{date:day}));break
 case 'captureNow':guardDraft(()=>send('capture',{text:captureDraft,events:agenda}));break
 case 'importVoices':send('import_voices',{file:voices.file,digest:voices.digest,events:agenda});break
 default:return false
 }
 return true
}
function studioReceive(r){
 if(r.indexUpdate){
  if(r.indexUpdate!==vaultID)return true
  indexRunning=r.running;indexText=r.status||indexText
  if($('indexState'))$('indexState').textContent=indexText
  for(const b of document.querySelectorAll('[data-op="fullIndex"]'))b.textContent=indexRunning?'Pause indexing':'Index all notes'
  if(!indexRunning&&!busy&&page===10)loadNetwork()
  if(!indexRunning&&!busy&&page===13)send('tags')
  return true
 }
 if(r.catalogDone){
  if(r.catalogDone!==vaultID||!data)return true
  if(!r.success){$('banner').textContent='File list refresh failed. Use Refresh in Library to retry.';return true}
  if(!busy&&page===10)loadNetwork()
  if(!busy&&page===9&&listing&&!document.querySelector('dialog[open]')&&document.activeElement!==$('fileQuery')){
   loadFiles(listing.folder,listing.type,listing.filter,listing.offset)
  }else if(page===9)$('banner').textContent='File list updated. Open Library to see changes.'
  return true
 }
 if(r.tree)expanded.set(r.tree.path,r.tree)
 if(r.asset){assetView=r.asset;page=15}
 if(r.deep)reviewPlan=r.deep
 if(r.quickCapture){if(data&&!busy)navigate(12);return true}
 if(r.wisprFile){send('voices',{file:r.wisprFile,events:agenda});return true}
 if(r.calendarDenied){$('banner').textContent='Calendar unavailable. Check Privacy & Security in System Settings.';return true}
 if(r.agenda){if(r.eventDay===day&&data){voices=null;agenda=r.agenda;connected=true;if(page===11)render()}return true}
 if(r.vaults||r.opened){
  busy=false;$('banner').textContent=''
  if(r.vaults){
   setDirty(false)
   assetView=null;reviewPlan=null;reviewScope=''
   data=listing=matches=note=network=connectionForm=pairForm=syncPreview=voices=null
   individual=false;expanded.clear();suggested=[];rules=[];branch=indexText='';graphStart=0;indexRunning=false;roots=[];agenda=[];connected=false;captureDraft=query=question=answer=focusPath=graphQuery=''
   $('nav').innerHTML=$('foot').innerHTML=$('brand').innerHTML=''
   chooser(r.vaults)
  }
  if(r.opened||r.resume){vaultID=r.opened||r.resume;page=5;loadFiles('','Notes','',0,false)}
  return true
 }
 if(r.deep&&pending==='deep_apply'&&!dirty){note=null;matches=null}
 if(r.listing&&!r.listing.folder&&!r.listing.offset)roots=(r.listing.folders||r.listing.items).filter(x=>x.dir).map(x=>x.name)
 if(r.network){network=r.network;suggested=[]}
 if(r.suggestions)suggested=r.suggestions
 if(r.voices)voices=r.voices
 if(r.counts&&pending==='import_voices')voices=null
 if(r.note){page=5;if(pending==='capture'){captureDraft='';setDirty(false)}}
 if(r.counts&&pending==='downloads')setTimeout(()=>send('status'),50)
 if(r.counts&&pending==='index'&&page===13)setTimeout(()=>send('tags'),50)
 if(r.counts&&pending==='index'&&page===10)setTimeout(loadNetwork,50)
 return false
}
document.addEventListener('keydown',e=>{
 if(window.NotarMac?.visible())return
 if(data&&!busy&&e.metaKey&&e.key==='o'&&!document.querySelector('dialog[open]')){e.preventDefault();quickFocus=true;navigate(9)}
 if(data&&!busy&&e.metaKey&&e.key==='k'&&!document.querySelector('dialog[open]')){e.preventDefault();studioClick('searchBox')}
})

let quickFocus=false
function drawNetwork(){
 const canvas=$('universe'),ctx=canvas.getContext('2d'),nodes=network.nodes.map(n=>({...n})),links=[...network.edges,...suggested].map(l=>({...l}))
 const colors=['#a699ff','#ff879e','#76dbc0','#7bbdfa','#ffb783','#dc92ed']
 let zoom=1,x=0,y=0,hover=null,drag=null,w,h,ratio
 const byId=new Map(nodes.map(n=>[n.id,n]))
 for(const n of nodes){
  n.r=n.kind==='folder'?8+Math.log2(n.count+1):nodes.length>250?3:6
  n.color=n.kind==='tag'?'#ffcf78':n.kind==='asset'?'#8b94a8':colors[tint(n.id.split('/')[0])]
  n.near=new Set()
 }
 for(const l of links){
  l.source=byId.get(l.source);l.target=byId.get(l.target)
  l.source.near.add(l.target);l.target.near.add(l.source)
 }
 const dated=nodes.filter(n=>n.modified).sort((a,b)=>a.modified-b.modified)
 let cutoff=Infinity,frame=0
 const shown=n=>!n.modified||n.modified<=cutoff
 for(const n of nodes)if(!['tag','folder','asset','missing'].includes(n.kind))n.r=3.5+Math.min(14,Math.sqrt(n.near.size)*1.6)
 const radius=n=>n.r*tuning.size/100
 const order=[...nodes].sort((a,b)=>b.r-a.r||b.near.size-a.near.size)
 const draw=()=>{
  ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,w,h)
  ctx.save();ctx.translate(x,y);ctx.scale(zoom,zoom)
  for(const active of hover?[false,true]:[false]){
   ctx.beginPath()
   for(const l of links){
    if(!shown(l.source)||!shown(l.target)||l.reason)continue
    if(!!(hover&&(l.source===hover||l.target===hover))!==active)continue
    ctx.moveTo(l.source.x,l.source.y);ctx.lineTo(l.target.x,l.target.y)
    if(tuning.arrows){
     const a=Math.atan2(l.target.y-l.source.y,l.target.x-l.source.x),r=radius(l.target),u=l.target.x-r*Math.cos(a),v=l.target.y-r*Math.sin(a)
     for(const t of [a-.5,a+.5]){ctx.moveTo(u,v);ctx.lineTo(u-6*Math.cos(t),v-6*Math.sin(t))}
    }
   }
   ctx.strokeStyle=active?'#ffdba4':hover?'#ffffff0c':'#afbad047';ctx.lineWidth=(active?2:1)*tuning.width/100/zoom;ctx.stroke()
  }
  ctx.setLineDash([5/zoom,4/zoom]);ctx.strokeStyle='#f9b567'
  for(const l of links)if(l.reason&&shown(l.source)&&shown(l.target)){ctx.beginPath();ctx.moveTo(l.source.x,l.source.y);ctx.lineTo(l.target.x,l.target.y);ctx.stroke()}
  ctx.setLineDash([])
  for(const n of nodes){
   if(!shown(n))continue
   ctx.globalAlpha=!hover||n===hover||hover.near.has(n)?1:.25
   ctx.fillStyle=rules.find(r=>(n.kind==='tag'?n.name:n.id).toLowerCase().includes(r.match.toLowerCase()))?.color||n.color;ctx.beginPath();ctx.arc(n.x,n.y,radius(n),0,2*Math.PI);ctx.fill()
   if(n.kind==='missing'){ctx.fillStyle='#18181b';ctx.beginPath();ctx.arc(n.x,n.y,radius(n)*.7,0,2*Math.PI);ctx.fill()}
   if(n===hover){ctx.strokeStyle='white';ctx.lineWidth=2/zoom;ctx.stroke()}
  }
  ctx.restore();ctx.font='12px -apple-system, sans-serif';ctx.textAlign='center';ctx.lineWidth=4;ctx.strokeStyle='#18181b'
  const used=[]
  for(const n of hover?[hover,...hover.near]:order){
   if(!shown(n))continue
   ctx.globalAlpha=hover?1:Math.min(1,Math.max(.1,zoom*1.5+Math.log2(n.near.size+1)*.16-tuning.fade/85))
   if(used.length>=Math.min(120,Math.max(8,Math.floor(w*h/14500*zoom))))break
   const label=(n.name.length>30?n.name.slice(0,28)+'…':n.name)+(n.kind==='folder'?' · '+num(n.count):'')
   const a=n.x*zoom+x,b=(n.y+radius(n))*zoom+y+15,m=ctx.measureText(label).width/2
   if(a<m||a>w-m||b<12||b>h||used.some(([u,v,r])=>Math.abs(u-a)<r+m+9&&Math.abs(b-v)<17))continue
   used.push([a,b,m]);ctx.fillStyle=n===hover?'white':'#d9d9df';ctx.strokeText(label,a,b);ctx.fillText(label,a,b)
  }
 }
 const fit=()=>{
  w=canvas.clientWidth;h=canvas.clientHeight;ratio=window.devicePixelRatio||1
  canvas.width=w*ratio;canvas.height=h*ratio
  const left=Math.min(...nodes.map(n=>n.x)),right=Math.max(...nodes.map(n=>n.x)),top=Math.min(...nodes.map(n=>n.y)),bottom=Math.max(...nodes.map(n=>n.y))
  const room=w-(w>670&&document.querySelector('.graphSettings')?.open?230:0)
  zoom=Math.min(2,Math.max(.03,Math.min((room-50)/(right-left+80),(h-52)/(bottom-top+80))))
  x=room/2-(left+right)*zoom/2;y=h/2-(top+bottom)*zoom/2;draw()
 }
 document.querySelector('.graphSettings').ontoggle=e=>{showPanel=e.target.open;fit()}
 const force=d3.forceSimulation(nodes).force('link',d3.forceLink(links).distance(nodes.length<40?112:45)).force('push',d3.forceManyBody().strength(-135)).force('x',d3.forceX(0).strength(.055)).force('y',d3.forceY(0).strength(.09)).force('collide',d3.forceCollide(n=>n.r+5)).stop()
 const adjust=key=>{
  if(!['size','width','fade'].includes(key)){
   force.force('link').distance(tuning.distance).strength(tuning.attract/100)
   force.force('push').strength(-tuning.repel)
   for(const axis of ['x','y'])force.force(axis).strength(tuning.gravity/100)
   force.alpha(.7).tick(24)
  }
  draw()
 }
 fit();force.tick(32);adjust('all');fit()
 const time=$('timeline'),playBtn=document.querySelector('[data-op="playMap"]')
 const stop=()=>{cancelAnimationFrame(frame);frame=0;playBtn.textContent='Play timeline'}
 const scrub=()=>{
  cutoff=+time.value===100?Infinity:dated[Math.floor((dated.length-1)*time.value/100)].modified
  $('mapDate').textContent=isFinite(cutoff)?new Date(cutoff*1000).toLocaleDateString():'All dates'
  draw()
 }
 time.oninput=()=>{stop();scrub()}
 if(!dated.length){time.parentElement.hidden=true;playBtn.disabled=true}
 const play=()=>{
  if(!dated.length)return
  if(frame){stop();return}
  if(+time.value===100)time.value=0
  const start=performance.now()-time.value*85
  playBtn.textContent='Pause'
  const tick=t=>{time.value=Math.min(100,(t-start)/85);scrub();if(+time.value<100)frame=requestAnimationFrame(tick);else stop()}
  frame=requestAnimationFrame(tick)
 }
 const resize=new ResizeObserver(fit);resize.observe(canvas);simulation={fit,adjust,play,stop:()=>{resize.disconnect();stop()}}
 const hit=e=>nodes.find(n=>shown(n)&&Math.hypot(n.x*zoom+x-e.offsetX,n.y*zoom+y-e.offsetY)<Math.max(5,radius(n)*zoom+2))
 canvas.onkeydown=e=>{
  if(e.key==='Enter'&&hover){openNode(hover);return}
  if(!['ArrowRight','ArrowLeft','ArrowDown','ArrowUp'].includes(e.key))return
  e.preventDefault()
  const list=order.filter(shown)
  hover=list[(list.indexOf(hover)+(e.key==='ArrowLeft'||e.key==='ArrowUp'?-1:1)+list.length)%list.length]
  canvas.setAttribute('aria-label',hover.name);draw()
 }
 canvas.onwheel=e=>{e.preventDefault();const k=Math.max(.01,Math.min(14,zoom*Math.exp(-e.deltaY*.005)));x=e.offsetX-(e.offsetX-x)*k/zoom;y=e.offsetY-(e.offsetY-y)*k/zoom;zoom=k;draw()}
 canvas.onpointerdown=e=>{hover=hit(e);drag=[e.clientX,e.clientY,x,y];canvas.setPointerCapture(e.pointerId)}
 canvas.onpointermove=e=>{
  if(drag&&hover){hover.x=(e.offsetX-x)/zoom;hover.y=(e.offsetY-y)/zoom;draw();return}
  if(drag){x=drag[2]+e.clientX-drag[0];y=drag[3]+e.clientY-drag[1];draw();return}
  const n=hit(e);if(n!==hover){hover=n;canvas.title=n?.kind==='tag'?n.name:n?.id||'';canvas.style.cursor=n?'pointer':'grab';draw()}
 }
 canvas.onpointerleave=()=>{hover=null;draw()}
 canvas.onpointercancel=()=>drag=null
 canvas.onpointerup=e=>{
  const n=hit(e),clicked=drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<5;drag=null
  if(!clicked||!n||busy)return
  openNode(n)
 }
 const openNode=n=>{
  if(n.kind==='missing'){$('banner').textContent='Unresolved link · '+n.name;return}
  if(n.kind==='folder')studioClick('branch',n.id)
  else if(n.kind==='asset')send('inspect_file',{path:n.id})
  else workspaceClick(n.kind==='tag'?'tagSearch':'read',{dataset:{path:n.kind==='tag'?n.name.slice(1):n.id}})
 }
}

function libraryView(l){
 const parts=l.folder.split('/').filter(Boolean),folders=l.folders||[],counts=l.counts||{}
 const types=['All','Notes','Images','Documents','Other']
 const strip=folders.map(({name,count})=>`<button class="tile tone${tint(name)}" data-op="shelf" data-path="${esc(joinPath(l.folder,name))}"><span class="folderArt"><i></i><b></b><em></em><strong>${esc(name.replace(/^\d+\s*/,'').slice(0,1).toUpperCase())}</strong></span>${esc(name)}<small>${count==null?'Browse':num(count)+' file'+(count===1?'':'s')}</small></button>`).join('')
 return `<div class="line trail">${button(base(data.vault),'shelf','plain')}${parts.map((f,i)=>' › '+button(f,'shelf','plain',parts.slice(0,i+1).join('/'))).join('')}<span class="fill"></span>${button('Refresh','refreshFiles','compact')}${button('Organize…','deepHome')}${button('+ New note','compose','primary')}</div>
 ${strip?`<details class="folderShelf" open><summary>Folders · ${folders.length}</summary><div class="shelf">${strip}</div></details>`:''}
 <div class="line wrap"><h2 class="fill">Files <small>${l.partial?'Indexed notes and current folder · Finding more files…':l.refresh?'Refreshing in the background…':'Including subfolders'}</small></h2><input type="search" id="fileQuery" aria-label="Filter filenames and paths" value="${esc(l.filter)}" placeholder="Filter names or paths">${button('Find','filterFiles','compact')}</div>
 <div class="line wrap types">${types.map(t=>button(t+'  '+num(t==='All'?Object.values(counts).reduce((a,b)=>a+b,0):counts[t]),'fileType',t===l.type?'compact primary':'compact',t)).join('')}</div>
 ${l.unreadable?`<p>${l.unreadable} locations could not be read. Check folder permissions.</p>`:''}
 ${l.items.map(({name,type})=>{
  const path=joinPath(l.folder,name),md=type==='Notes'
  return `<button class="fileLine" data-op="${md?'read':'inspect_file'}" data-path="${esc(path)}">${glyph(icons[5])}<span class="fill">${esc(base(name))}<small>${esc(path.split('/').slice(0,-1).join(' / ')||base(data.vault))}</small></span><small>${md?'Markdown':esc(type)+' · Preview'}</small></button>`
 }).join('')||'<p>No matching files. Hidden and protected locations are excluded.</p>'}
 <div class="line pager"><small class="fill">${l.total?num(l.offset+1)+'–'+num(l.offset+l.items.length)+' of ':''}${num(l.total)} files${l.partial?'':' · Recently modified first'}</small>${l.offset?button('Previous','prevFolder'):''}${l.offset+100<l.total?button('Next','nextFolder'):''}</div>`
}
function loadFiles(folder='',type='All',filter='',offset=0,refresh=false){send('library',{folder,type,filter,offset,background:true,refresh})}


let assetView=null,reviewPlan=null,reviewScope=''
function deepView(){
 const q=reviewPlan||{rows:[],counts:{},state:'pending',total:0,start:0},s=q.summary
 const options=[...new Set(['',listing?.folder||'',reviewScope,...roots])]
 const target=cat=>(data.folders[cat]||'').replace(data.vault+'/','')
 const ready=q.rows.filter(r=>r.state==='ready')
 return `<h1>Organize vault</h1><p>Read notes, documents and pictures together. Preview changes here before filing. The queue covers the whole vault.</p>
 <div class="line wrap deepControls"><label class="field">Analyze inside<select id="analysisScope">${options.map(f=>`<option value="${esc(f)}" ${f===reviewScope?'selected':''}>${esc(f||'Entire vault')}</option>`).join('')}</select></label>
 ${button('Analyze locally','deepLocal','primary')}${data.connection?button('Analyze with AI…','deepAI'):button('Connect AI','goConnect')}</div>
 <div class="row"><div class="fill">Daily local analysis<div class="sub">${data.daily?'Checks the entire vault during daily filing.':'Enable daily organization in Overview to run this every day.'}</div></div>${toggle(!!q.daily,'deepAuto','Daily local analysis')}</div>
 ${q.daily?`<div class="row"><div class="fill">File new confident matches<div class="sub">Only files modified after you enable this. Linked files, split proposals and uncertain matches stay in review.</div></div>${toggle(q.automatic,'deepAutomatic','File new confident matches')}</div>`:''}
 ${s?`<p>Last scan · ${esc(s.folder||'Entire vault')} · ${num(s.checked)} eligible files · ${num(s.changed)} analyzed · ${num(s.skipped)} unchanged · ${num(s.errors)} unavailable · ${num(s.calls)} AI calls</p>${s.providerFailed?'<p class="warning">The provider failed. Later files used local rules. Check your model’s vision support and connection.</p>':''}`:''}
 <div class="line wrap types">${[['pending','All'],['ready','Ready'],['review','Review'],['error','Unavailable']].map(([key,label])=>button(label+(key==='pending'?'':' '+num(q.counts[key])),'deepTab',q.state===key?'compact primary':'compact',key)).join('')}<span class="fill"></span>${ready.length?button('File '+ready.length+' ready on this page','deepBatch','compact'):''}</div>
 ${q.rows.map((r,i)=>`<div class="decision" data-slot="${i}"><div class="line"><strong class="fill">${esc(r.path)}</strong><small>${r.ai?'AI · ':''}${esc(r.state)}</small>${button('Show','reveal','compact',data.vault+'/'+r.path)}</div>
 <p>${esc(r.why)}${r.words!=null?' · '+num(r.words)+' words':''}${r.pages?' · '+num(r.pages)+' pages or frames':''}${r.images?' · '+num(r.images)+' linked images':''}</p>
 ${r.warnings.length?`<small class="warning">${esc(r.warnings.join(' · '))}</small>`:''}
 ${r.sample||r.description?`<details><summary>Source excerpt</summary><p>${esc(r.sample)} ${esc(r.description)}</p></details>`:''}
 ${r.sections.map(x=>`<div class="part"><b>${esc(x.title)}</b> · ${num(x.words)} words<div class="sub">→ ${esc(target(x.cat))}</div><small>${esc(x.sample)}</small></div>`).join('')}
 ${r.tags.length?`<p class="labelText">${esc(r.tags.map(t=>'#'+t).join('  '))}</p>`:''}
 ${r.state==='error'?'':r.sections.length?'<p>The source stays in place. New notes link back to it and copy resolved images into Assets.</p>':`<label class="field">${r.linked?'Keep source here and add a reference in':'Destination'}<select id="cat${i}"><option value="">Choose a category</option>${data.cats.map(c=>`<option ${r.cat===c?'selected':''} value="${esc(c)}">${esc(c)} → ${esc(target(c))}</option>`).join('')}</select></label><details><summary>New category</summary><input id="custom${i}" aria-label="New category" placeholder="Folder under Files"></details>`}
 <div class="line">${r.state!=='error'?button(r.sections.length?'Create '+r.sections.length+' notes':r.linked?'Tag and link':'File and tag','deepOne','compact primary',i):''}${button('Keep here','deepKeep','compact',i)}</div></div>`).join('')||'<p class="empty">No pending items here. Choose a folder and run an analysis to see suggestions.</p>'}
 <div class="line"><small class="fill">${q.total?num(q.start+1)+'–'+num(q.start+q.rows.length)+' of ':''}${num(q.total)} items</small>${q.start?button('Previous','deepPrev'):''}${q.start+30<q.total?button('Next','deepNext'):''}</div>`
}
function deepAction(op,path){
 const q=reviewPlan,at={state:q?.state,start:q?.start}
 if(op==='deepHome'){reviewScope=listing?.folder||'';navigate(14);return}
 if(op==='deepAutomatic'){
  if(q.automatic)return send('deep_auto',{...at,on:false})
  return ask('Automatically file future matches?', 'Daily runs can move and tag up to 30 qualifying new or changed files across the vault. Unchanged files stay in place. Undo is available in History.',()=>send('deep_auto',{...at,on:true}))
 }
 if(op==='deepAuto'){send('deep_daily',{...at,on:!q.daily});return}
 if(op==='deepLocal'||op==='deepAI'){
  reviewScope=$('analysisScope').value
  if(op==='deepLocal')return send('deep_scan',{folder:reviewScope})
  return ask('Send full content to '+data.connection.name+'?',`${reviewScope||'The entire vault'} will be analyzed in chunks, including document text, PDF pages, images and referenced images elsewhere in the vault. Identifiers are masked where detected, but private details may remain. This can use many paid requests. No files move during analysis.`,()=>send('deep_scan',{folder:reviewScope,ai:true,consent:true}))
 }
 if(op==='deepTab'||op==='deepPrev'||op==='deepNext')return send('deep_queue',{state:op==='deepTab'?path:q.state,start:op==='deepTab'?0:q.start+(op==='deepNext'?30:-30)})
 const r=q.rows[+path]
 if(op==='deepKeep')return send('deep_keep',{...at,tokens:[r.token]})
 if(dirty){$('banner').textContent='Save your open draft before applying changes.';return}
 const batch=op==='deepBatch'
 const tokens=batch?q.rows.filter(x=>x.state==='ready').map(x=>x.token):[r.token]
 const category=batch?'':$('custom'+path)?.value.trim()||$('cat'+path)?.value||''
 if(!batch&&!category&&!r.sections.length){$('banner').textContent='Choose a category first.';return}
 ask(batch?'File these '+tokens.length+' items?':'Apply this decision?',(batch?'Only the ready items on this page will be filed.':r.path+(category?' → '+(data.folders[category]||data.vault+'/Files/'+category):' · original retained'))+' Notes may gain tags and related links. Attachments get a reference note. Undo is available in History.',()=>send('deep_apply',{...at,tokens,category}))
}


function individualPage(g){
 const filters=Object.entries({tags:'Tags',attachments:'Attachments',orphans:'Unlinked files',unresolved:'Unresolved links'}).map(([key,label])=>`<label class="mapCheck">${label}<input type="checkbox" data-flag="${key}" ${flags[key]?'checked':''}></label>`).join('')
 return `<div class="line wrap"><h1 class="fill">All files</h1>${button('Folder overview','globalGraph','compact')}${button('Fit view','fitMap','compact')}${button('Refresh links','individual','compact')}${button(indexRunning?'Pause indexing':'Index all notes','fullIndex','compact')}</div>
 <div class="line trail"><small class="fill">${num(g.indexed)} of ${num(g.total)} notes indexed · ${num(g.assets)} attachments · ${num(g.unresolvedCount)} unresolved · ${num(g.ambiguous)} ambiguous</small><small id="indexState">${esc(indexText)}</small></div>
 <div class="line mapFind"><input type="search" id="findPoint" placeholder="Find a path or #tag" aria-label="Find a path or tag"><button id="prevPoint" disabled>Previous</button><button id="nextPoint" disabled>Next</button><button id="openPoint" disabled>Open</button><small id="pointResult" role="status"></small></div>
 <div class="universe"><canvas id="universe" tabindex="0" aria-label="All files. Zoom to separate notes. Select a note to open its local graph."></canvas>
 <details class="graphSettings"><summary>Filters</summary>${filters}</details>
 <div class="mapPlay"><small id="pointName">Drawing individual files…</small></div></div>
 <small id="mapTotals">${num(g.nodeCount)} nodes · ${num(g.linkCount)} connections</small>`
}
async function unpackMap(encoded){
 const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0))
 return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
}
async function drawIndividual(g){
 const canvas=$('universe'),ctx=canvas.getContext('2d')
 document.querySelectorAll('[data-flag]').forEach(b=>b.onchange=()=>studioClick('mapFlag',b.dataset.flag))
 const [raw,types,links]=await Promise.all([g.names,g.kinds,g.pairs].map(unpackMap))
 if(!canvas.isConnected)return
 const names=JSON.parse(new TextDecoder().decode(raw)),kind=new Uint8Array(types),edges=new Uint32Array(links),n=names.length
 const degree=new Uint32Array(n),x=new Float32Array(n),y=new Float32Array(n),color=new Uint8Array(n)
 const palette=['#85baff','#eb98b8','#87debf','#b4a0fa','#77cddb','#ffa983','#888d9f','#ffd57a','#ef8181']
 for(const i of edges)degree[i]++
 let connected=0,isolated=0
 for(let i=0;i<n;i++){
  color[i]=kind[i]?5+kind[i]:tint(names[i].split('/',1)[0])
  if(degree[i])connected++;else isolated++
 }
 // Keep disconnected files outside the connected core, in catalog order.
 let a=0,b=0
 for(let i=0;i<n;i++){
  const j=degree[i]?++a:++b,angle=2.39996323*j
  const r=degree[i]?Math.sqrt(j/connected)*.77:Math.sqrt((connected?.61:0)+(connected?.39:1)*j/isolated)
  x[i]=r*Math.cos(angle);y[i]=r*Math.sin(angle)
 }
 const sx=new Float32Array(n),sy=new Float32Array(n)
 for(let t=0;t<5;t++){
  sx.fill(0);sy.fill(0)
  for(let j=0;j<edges.length;j+=2){
   const i=edges[j],k=edges[j+1]
   sx[i]+=x[k];sy[i]+=y[k];sx[k]+=x[i];sy[k]+=y[i]
  }
  for(let i=0;i<n;i++)if(degree[i]){
   x[i]=.66*x[i]+.34*sx[i]/degree[i];y[i]=.66*y[i]+.34*sy[i]/degree[i]
  }
 }
 let extent=.001
 for(let i=0;i<n;i++)if(degree[i])extent=Math.max(extent,Math.hypot(x[i],y[i]))
 for(let i=0;i<n;i++)if(degree[i]){
  const scale=(g.orphans&&isolated?.75:.97)/extent
  x[i]*=scale;y[i]*=scale
 }
 const visible=g.orphans?n:connected
 $('mapTotals').textContent=num(visible)+' nodes · '+num(edges.length/2)+' connections · '+num(isolated)+' files without indexed links'+(g.orphans?'':' hidden')
 const tip=$('pointName'),hint='Scroll to zoom · Drag to pan · Select a note for its local graph'
 tip.textContent=visible?hint:'No matching files'
 let zoom,cx,cy,w,h,drag,frame=0,hover=-1
 function paint(){
  frame=0
  ctx.setTransform(canvas.width/w,0,0,canvas.height/h,0,0)
  ctx.clearRect(0,0,w,h)
  ctx.strokeStyle=edges.length>50000?'#adbbd215':'#adbbd24a';ctx.lineWidth=.65
  ctx.beginPath()
  for(let j=0;j<edges.length;j+=2){
   const i=edges[j],k=edges[j+1],u=cx+x[i]*zoom,v=cy+y[i]*zoom,p=cx+x[k]*zoom,q=cy+y[k]*zoom
   if((u<0&&p<0)||(u>w&&p>w)||(v<0&&q<0)||(v>h&&q>h))continue
   ctx.moveTo(u,v);ctx.lineTo(p,q)
   if(j%8192===8190){ctx.stroke();ctx.beginPath()}
  }
  ctx.stroke()
  const size=Math.min(4,Math.max(.8,zoom/Math.sqrt(visible+1)*.45))
  for(let i=0;i<n;i++){
   if(!g.orphans&&!degree[i])continue
   const u=cx+x[i]*zoom,v=cy+y[i]*zoom
   if(u<0||u>w||v<0||v>h)continue
   const s=degree[i]?size+Math.min(7,Math.log2(degree[i])*.6):size
   ctx.fillStyle=palette[color[i]]
   if(s<2)ctx.fillRect(u-s/2,v-s/2,s,s)
   else{ctx.beginPath();ctx.arc(u,v,s*.7,0,Math.PI*2);ctx.fill()}
  }
  if(hover>=0){
   ctx.strokeStyle='#fff';ctx.beginPath()
   for(let j=0;j<edges.length;j+=2)if(edges[j]===hover||edges[j+1]===hover){
    const k=edges[j]===hover?edges[j+1]:edges[j]
    ctx.moveTo(cx+x[hover]*zoom,cy+y[hover]*zoom);ctx.lineTo(cx+x[k]*zoom,cy+y[k]*zoom)
   }
   ctx.stroke();ctx.beginPath();ctx.arc(cx+x[hover]*zoom,cy+y[hover]*zoom,5,0,Math.PI*2);ctx.stroke()
  }
 }
 function redraw(){if(!frame)frame=requestAnimationFrame(paint)}
 function fit(){
  const ratio=n>100000?1:window.devicePixelRatio||1
  w=canvas.clientWidth;h=canvas.clientHeight;if(!w||!h)return
  canvas.width=w*ratio;canvas.height=h*ratio
  ctx.setTransform(ratio,0,0,ratio,0,0);cx=w/2;cy=h/2;zoom=Math.max(1,Math.min(w,h)/2-25);redraw()
 }
 function hit(e){
  let best=49,id=-1
  for(let i=0;i<n;i++){
   if(!degree[i]&&!g.orphans)continue
   const dx=x[i]*zoom+cx-e.offsetX,dy=y[i]*zoom+cy-e.offsetY,d=dx*dx+dy*dy
   if(d<best){best=d;id=i}
  }
  return id
 }
 canvas.onwheel=e=>{
  e.preventDefault();const next=Math.min(1e7,Math.max(12,zoom*Math.exp(-e.deltaY*.005)))
  cx=e.offsetX-(e.offsetX-cx)*next/zoom;cy=e.offsetY-(e.offsetY-cy)*next/zoom;zoom=next;redraw()
 }
 canvas.onpointerdown=e=>{drag=[e.offsetX,e.offsetY,cx,cy];canvas.setPointerCapture(e.pointerId)}
 canvas.onpointermove=e=>{
  if(drag){cx=drag[2]+e.offsetX-drag[0];cy=drag[3]+e.offsetY-drag[1];redraw();return}
  const id=hit(e)
  if(id===hover)return
  hover=id;canvas.style.cursor=id<0?'grab':'pointer'
  tip.textContent=id<0?(hits.length?label(hits[cursor]):hint):names[id].replace(/^\0missing\//,'Missing · ').replace(/^\0/,'#')+' · '+num(degree[id])+' connections'
  redraw()
 }
 canvas.onpointercancel=()=>drag=null
 canvas.onpointerup=e=>{
  const click=drag&&Math.hypot(e.offsetX-drag[0],e.offsetY-drag[1])<5;drag=null
  if(!click||busy)return
  const id=hit(e);if(id<0)return
  activate(id)
 }
 function activate(id){
  if(busy||id<0)return
  if(kind[id]===0){focusPath=names[id];graphQuery='';individual=false;loadNetwork()}
  if(kind[id]===1)send('inspect_file',{path:names[id]})
  if(kind[id]===2)workspaceClick('tagSearch',{dataset:{path:names[id].slice(1)}})
 }
 const find=$('findPoint'),result=$('pointResult')
 let hits=[],cursor=0,timer
 function locate(step){
  if(!hits.length)return
  cursor=(cursor+step+hits.length)%hits.length
  hover=hits[cursor]
  zoom=Math.max(zoom,Math.min(w,h)*6)
  cx=w/2-x[hover]*zoom;cy=h/2-y[hover]*zoom
  result.textContent=num(cursor+1)+' of '+num(hits.length)
  tip.textContent=label(hover)+' · '+num(degree[hover])+' connections'
  $('openPoint').disabled=kind[hover]===3
  redraw()
 }
 function label(i){return kind[i]===2?'#'+names[i].slice(1):kind[i]===3?'Missing · '+names[i].slice(9):names[i]}
 function search(){
  clearTimeout(timer)
  if(!canvas.isConnected)return
  const q=find.value.trim().toLowerCase()
  hits=[];cursor=0
  if(q)for(let i=0;i<n;i++)if((degree[i]||g.orphans)&&label(i).toLowerCase().includes(q))hits.push(i)
  $('prevPoint').disabled=$('nextPoint').disabled=hits.length<2
  $('openPoint').disabled=true
  if(hits.length)locate(0)
  else{result.textContent=q?'No matches':'';hover=-1;tip.textContent=hint;fit()}
 }
 find.oninput=()=>{clearTimeout(timer);hits=[];$('openPoint').disabled=true;timer=setTimeout(search,180)}
 find.onkeydown=e=>{
  if(e.key==='Escape'){find.value='';search()}
  if(e.key==='Enter'){e.preventDefault();if(!hits.length)search();else locate(e.shiftKey?-1:1)}
 }
 $('prevPoint').onclick=()=>locate(-1)
 $('nextPoint').onclick=()=>locate(1)
 $('openPoint').onclick=()=>activate(hits[cursor]??-1)
 canvas.onkeydown=e=>{
  if(e.key==='Enter')activate(hover)
  if(e.key==='Escape')fit()
 }
 const resize=new ResizeObserver(fit);resize.observe(canvas)
 simulation={fit,stop:()=>{resize.disconnect();cancelAnimationFrame(frame)}}
 fit()
}
