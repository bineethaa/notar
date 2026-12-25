'use strict'
const $=id=>document.getElementById(id)
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const num=n=>(n||0).toLocaleString()
const base=p=>p.split('/').pop()
const names=['Overview','Review','Personal brand','Graph tools','History','Notes','Connections','Folder sync','Agents']
const icons=['M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z','M3 13l4-9h10l4 9v6H3z M3 13h6l1 3h4l1-3h6','M8 8a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M5 21v-2a7 5 0 0 1 14 0v2','M10 5a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M3 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M17 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M11 7L6 16 M13 7l5 9M7 18h10','M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v6l4 2']
icons.push('M5 3h14v18H5z M8 8h8M8 12h8M8 16h5','M4 10h16v9H4zM8 10V7a4 4 0 0 1 8 0v3M12 14v2','M4 10a8 8 0 0 1 14-4l2 3M20 4v5h-5M20 14a8 8 0 0 1-14 4l-2-3M4 20v-5h5','M4 7h16v12H4zM12 3v4M8 12v2M16 12v2M1 11v5M23 11v5')
let data,page=5,busy=false,confirmAction
let pending=''
const send=(op,extra={})=>{if(!busy||op==='reveal'){pending=op;window.webkit.messageHandlers.desk.postMessage({op,vaultID,...extra})}}
const button=(label,op,cls='',path='')=>`<button class="${cls}" data-op="${op}" data-path="${esc(path)}">${esc(label)}</button>`
const reveal=p=>button(base(p),'reveal','plain',p)
const stats=entries=>'<div class="stats">'+entries.map(([k,n])=>`<div class="stat"><b>${num(n)}</b>${k}</div>`).join('')+'</div>'
const toggle=(on,op,label)=>`<button class="toggle ${on?'on':''}" role="switch" aria-checked="${on}" aria-label="${label}" data-op="${op}"></button>`
function ask(title,body,fn){
 $('question').textContent=title;$('explanation').textContent=body;confirmAction=fn
 document.querySelector('dialog').showModal()
}
$('cancel').onclick=()=>document.querySelector('dialog').close()
$('yes').onclick=()=>{document.querySelector('dialog').close();confirmAction()}
function report(last){
 return last?`<p>Last scan · ${esc(last.date)} · ${num(last.changed)} new or changed · ${num(last.errors)} errors</p>`+last.details.map(e=>`<p>${esc(e)}</p>`).join(''):''
}
function render(){
 if(page!==5||!note)document.documentElement.classList.remove('focusNote')
 const d=data,c=d.counts,g=d.graph,total=(c.review||0)+(c.duplicate||0)+(c.ready||0)+(c.split||0)
 sidebar(d,total)
 document.body.className='page'+page
  $('foot').innerHTML=`<span class="dot ${d.daily?'on':''}"></span>${d.daily?'Daily filing on':'Daily filing off'}<br><small>${d.ai?'AI suggestions enabled':'On-device processing'}</small>`
 let s=`<h1>${names[page]}</h1>`
 if(page===0){
 s+=`<p>Read documents, recognize text in images and sort files into your vault.</p>
 <div class="hero"><div class="fill"><h2>Daily organization</h2><p>${d.daily?'Runs in the menu bar. Next check '+(d.due?new Date(d.due*1000).toLocaleString():'shortly')+'.':'Turn on to run now and every 24 hours. Only confident matches in top-level folders move automatically.'}</p></div>${toggle(d.daily,'daily','Daily organization')}</div>
 <div class="line">${button('Scan without moving','scan','primary')}${button('Organize now','now')}${button('Review files','review')}</div>
 ${stats([['Files checked',d.last?.checked],['Ready to file',c.ready],['Need review',c.review],['Split suggestions',c.split],['Duplicates',c.duplicate]])}
 ${report(d.last)}<h2>Watched folders</h2>`+d.sources.map(p=>`<div class="row"><div class="fill"><strong>${esc(base(p))}</strong><div class="sub">${esc(p)}</div></div>${button('Show in Finder','reveal','compact',p)}</div>`).join('')
 s+=`<h2>Reading & filing</h2><p>Apple Vision reads images and scanned pages locally. Weak OCR and nested files wait for your decision. Original files are retained when splitting.</p>
 <div class="row"><div class="fill"><strong>Automatically split verified sections</strong><div class="sub">When organizing, create tagged notes from distinct topics in top-level files. Keep the original.</div></div>${toggle(d.split_auto,'split_auto','Automatic splits')}</div>
 <div class="row"><div class="fill"><strong>AI suggestions</strong><div class="sub">${d.provider==='none'?'Offline rules and your past choices are active. No AI provider configured.':'Configured provider · '+esc(d.provider)}</div></div>${d.provider==='none'?'':toggle(d.ai,'ai','AI suggestions')}</div>`
 }
 if(page===1){
 s+=`<p>Inspect the matches, change a category or type a new one to create it in Files. Click a filename to reveal the original.</p>
 <div class="line">${button('Scan again','scan')}${c.ready?button('File '+num(c.ready)+' ready','apply','primary'):''}<span class="fill"></span>${d.offset?button('Previous','prev'):''}${d.offset+60<total?button('Next','next'):''}</div>
 <datalist id="cats">${d.cats.map(x=>`<option value="${esc(x)}"></option>`).join('')}</datalist>`
 if(!d.rows.length)s+='<div class="empty">No files on this page. Run a scan to check for new files.</div>'
 s+=d.rows.map((r,i)=>`<article class="entry" data-index="${i}"><div class="line"><span class="badge ${r.state}">${esc(r.state)}</span>${reveal(r.path)}</div><div class="sub">${esc(r.path)} · ${esc(r.detail)}</div>
 <p>${esc(r.reason)}</p><code>${esc(JSON.parse(r.labels).map(t=>'#'+t).join(' '))}</code>
 ${r.state==='split'?r.parts.map(x=>`<p>${esc(x.title)} · ${x.words} words → <b>${esc(x.category)}</b></p>`).join(''):''}
 <div class="line"><input list="cats" aria-label="Category" value="${esc(r.cat)}" placeholder="Choose or create">${button(r.state==='split'?'Create notes':'File','file','primary compact')}${button('Keep here','keep','compact')}</div><div class="sub dest">${esc(d.folders[r.cat]||'')}</div></article>`).join('')
 }
 if(page===2){
 s+=`<p>Build a linked home for your identity, content pillars, platform strategy, visual references, stories and growth experiments.</p>
 <div class="hero"><div class="fill"><h2>Personal Brand Home</h2><p>Seven editable guides in 04 Areas / Personal Brand, with links to matching vault notes.</p></div>${button('Build or refresh','brand','primary')}</div>
 <div class="line">${button('Find brand notes','index')}${button('Show folder','reveal','',d.vault+'/04 Areas/Personal Brand')}</div>
 <h2>Suggested references</h2><p>Up to 40 matches from your vault index. Check each note before adding topic tags.</p>`
 s+=(g.brand||[]).map(p=>`<div class="row"><div class="fill">${reveal(p)}</div>${button('Add tags','tag','compact',p)}</div>`).join('')
 }
 if(page===3){
 s+=`<div class="hero"><div class="fill"><h3>Explore a note’s connections</h3><p>Follow wiki links, backlinks and tags in the local graph.</p></div>${button('Open notes','notesHome','primary')}</div>`
 s+=`<p>Index Markdown notes outside watched, private and archived folders. This can take a while on a large vault.</p>
 <div class="line">${button('Audit links','index','primary')}${button('Add graph colors','colors')}${button('Show vault','reveal','',d.vault)}</div>
 ${stats([['Notes indexed',d.indexedNotes],['Possible repairs',g.total],['Unresolved targets',g.missing]])}${report(d.index)}
 <h2>Link repairs</h2><p>Up to 30 suggestions with a unique matching filename. Verify the context before replacing a path.</p>`
 s+=(g.samples||[]).map((r,i)=>`<div class="row" data-index="${i}"><div class="fill">${reveal(r.path)}<div class="sub">${esc(r.old)} → ${esc(r.new)}</div></div>${button('Repair','repair','compact')}</div>`).join('')
 s+='<h2>Identical files</h2><p>Examples from up to 25 groups of byte-identical files. Both copies stay in place.</p>'
 s+=(g.dupes||[]).map(r=>`<div class="row wrap">${r.copies} copies · ${reveal(r.path)}${reveal(r.other)}</div>`).join('')
 }
 if(page===4){
 s+='<p>Undo the most recent change first. If a file has changed since filing, Notar stops to protect your edits.</p>'
 if(!d.runs.length)s+='<div class="empty">No changes to undo yet.</div>'
 s+=d.runs.map((r,i)=>`<div class="row"><div class="fill"><strong>${esc(r.summary)}</strong><div class="sub">${esc(r.id)}</div></div>${i?'':button('Undo','undo')}</div>`).join('')
 }
 if(page===0)s+=automation(d)
 if(page>=5)s=page<9?workspacePage(d,page):studioPage(page)
 
 $('app').innerHTML=s
 mountStudio()
 if(page===5)mountNotes()
 document.querySelectorAll('[data-op]').forEach(b=>b.disabled=busy)
}
document.oninput=e=>{
 const article=e.target.closest('article')
 if(!article)return
 const v=e.target.value,r=data.rows[+article.dataset.index]
 article.querySelector('.dest').textContent=data.folders[v]||data.vault+'/Files/'+v
 article.querySelector('[data-op=file]').textContent=r.state==='split'&&v===r.cat?'Create notes':'File'
}
document.onclick=e=>{
 const b=e.target.closest('button')
 if(!b)return
 if(b.dataset.page!==undefined){navigate(+b.dataset.page);return}
 const op=b.dataset.op,path=b.dataset.path,d=data
 if(!op)return
 if(studioClick(op,path))return
 if(workspaceClick(op,b))return
 const i=+(b.closest('[data-index]')?.dataset.index)
 if(op==='review'){navigate(1);return}
 if(op==='split_auto')return send(op,{on:!d.split_auto})
 if(op==='daily'&&!d.daily)return ask('Turn on daily organization?','Start now, open at login and file confident matches every 24 hours. Closing the window keeps Notar running. Quit stops it until it reopens.',()=>send(op,{on:true}))
 if(op==='daily')return send(op,{on:false})
 if(op==='ai'&&!d.ai)return ask('Use AI suggestions?', 'Up to 1,200 characters from uncertain files, including recognized text, may go to your configured provider. Basic redaction cannot remove every private detail.',()=>send(op,{on:true}))
 if(op==='ai')return send(op,{on:false})
 if(op==='now'||op==='apply')return ask('File ready items?', 'Move confident matches and add tags. Conflicts get unique names. You can reverse this run in History.',()=>send(op))
 if(op==='undo')return ask('Undo the latest changes?',d.runs[0].summary,()=>send(op,{id:d.runs[0].id}))
 if(op==='next'||op==='prev')return send('status',{offset:Math.max(0,d.offset+(op==='next'?60:-60))})
 if(op==='file'||op==='keep')return send(op,{path:d.rows[i].path,cat:b.closest('article').querySelector('input').value,offset:d.offset})
 if(op==='repair')return send(op,d.graph.samples[i])
 if(op==='colors')return ask('Add eight graph color groups?', 'Close Obsidian first so it does not overwrite the changes. Existing groups are kept.',()=>send(op))
 send(op,{path})
}
window.receive=result=>{
 if(studioReceive(result))return
 if(result.picked){$('peer').value=result.picked;syncPreview=null;return}
 if(result.copied){$('banner').textContent='Copied';return}
 busy=!!result.progress
 $('banner').textContent=result.progress||result.error||result.message||''
 $('banner').className=result.error?'error':''
 if(result.progress&&['scan','index','deep_scan'].includes(pending)){
  const stop=document.createElement('button')
  stop.className='compact';stop.textContent='Stop scan'
  stop.onclick=()=>window.webkit.messageHandlers.desk.postMessage({op:'stop'})
  $('banner').append(' ',stop)
 }
 if(result.counts){data=result;updateWorkspace(result)}
 if(data&&!busy&&!result.error)render()
 document.querySelectorAll('[data-op], #editor, #newPath').forEach(b=>b.disabled=busy)
 if(!busy)pending=''
 if(result.error&&!data&&!$('app').children.length)$('app').innerHTML=button('Back to vaults','switchVault')
}

