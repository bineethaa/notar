'use strict'
let listing=null,matches=null,query='',note=null,mode='edit',dirty=false,answer='',question='',syncPreview=null
let connectionForm=null,pairForm=null
function setDirty(value){
 dirty=value
 window.webkit.messageHandlers.desk.postMessage({op:'dirty',value:value||!!captureDraft})
}
function navigate(next){
 if(busy||!data)return
 if(next===14)send('deep_queue')
 if(next===10)loadNetwork()
 if(next===13)send('tags')
 page=next
 if(next===9)loadFiles()
 render()
 document.querySelector('main').scrollTop=0
 if(next===5&&(!listing||listing.type!=='Notes'))loadFiles(listing?.folder||'','Notes')
 if(next===8)send('status')
}
function updateWorkspace(result){
 if(result.listing){listing=result.listing;matches=null;query='';document.querySelector('main').scrollTop=0}
 if(result.matches)matches=result.matches
 if(result.note&&pending==='save'&&listing){
  const parts=result.note.path.split('/')
  const name=parts.pop()
  if(listing.folder===parts.join('/')&&!listing.items.some(i=>i.name===name)){
   listing.items.unshift({name,dir:false});listing.total++
  }
 }
 if(result.note){if(pending==='save')discardDraft();note=result.note;setDirty(false);answer='';question='';mode=note.sha&&pending==='read'?'preview':'edit'}
 if(result.answer)answer=result.answer
 if(result.preview){syncPreview=result.preview;pairForm=result.preview.pair}
 if(result.message?.includes('synced'))syncPreview=null
 if(result.message?.startsWith('Undone')){
   if(!dirty)note=null
   listing=null;matches=null;syncPreview=null
 }
 if(result.message?.startsWith('Connection saved')||result.message==='Disconnected')connectionForm=null
}
function guardDraft(fn){
 if(dirty)ask('Discard unsaved edits?','Save the current note before opening another to keep your changes.',()=>{discardDraft();fn()})
 else fn()
}
function joinPath(a,b){return a?a+'/'+b:b}
function field(id,label,value='',hint='',type='text'){
 return `<label class="field">${esc(label)}<input id="${id}" type="${type}" value="${esc(value)}" autocomplete="off" placeholder="${esc(hint)}"></label>`
}
function workspacePage(d,n){
 if(n===5)return notesPage()
 if(n===6)return connectionsPage(d)
 if(n===7)return syncPage(d)
 if(n===8)return agentsPage(d)
}
function notesPage(){
 const l=listing||{folder:'',items:[],offset:0,total:0}
 const items=matches?matches.map(x=>({name:x,dir:false})):l.items.filter(i=>!i.type||i.type==='Notes')
 const list=items.map(item=>{
   const path=matches?item.name:joinPath(l.folder,item.name)
   return `<button class="entryLink ${note?.path===path?'current':''}" data-op="${item.dir?'folder':'read'}" data-path="${esc(path)}"><span>${item.dir?'▸':'◇'}</span><span>${esc(item.name.replace(/\.md$/i,''))}${item.snippet?'<small>'+esc(item.snippet)+'</small>':''}</span></button>`
 }).join('')
 const trail=l.folder.split('/').filter(Boolean)
 let pane=`<div class="library"><div class="line">${field('find','Search notes',query,'Title, topic or #tag')}${button('Find','find','compact')}</div><div class="line wrap crumb">${button('Vault','folder','plain','')}${trail.map((part,i)=>' / '+button(part,'folder','plain',trail.slice(0,i+1).join('/'))).join('')}</div>
 <div class="list">${list||'<p class="sub">No matches. In Graph, choose Index all notes to include unindexed text.</p>'}</div>
 <div class="line"><small class="fill">${matches?matches.length+' results':num(l.total)+' items'}</small>${!matches&&l.offset?button('←','prevFolder','compact'):''}${!matches&&l.offset+100<l.total?button('→','nextFolder','compact'):''}</div></div>`
 if(!note)pane+=`<div class="welcome"><div>${mark}<h2>What’s on your mind?</h2><p>Choose a note or capture a thought. Use [[links]] to connect ideas across your vault.</p><div class="line"><button data-page="12">Quick capture</button><button data-page="11">Calendar</button></div><br>${button('New Markdown note','newNote','primary')}</div></div>`
 else{
 const modes=[['edit','Write'],['split','Split'],['preview','Read'],['ask','Ask AI']]
 const bar=modes.map(([key,name])=>button(name,'mode',mode===key?'compact primary':'compact',key)).join('')
 let body=''
 if(mode==='edit')body=`<textarea id="editor" aria-label="Markdown" placeholder="Write in Markdown…"></textarea>`
 if(mode==='split')body='<div class="duo"><textarea id="editor" aria-label="Markdown"></textarea><div class="prose" id="liveNote" aria-label="Live preview"></div></div>'
 if(mode==='preview')body=`<div class="prose">${markdown(note.text)}</div>`

 if(mode==='ask')body=`<div class="prose"><h2>Ask about this note</h2><p>${esc(data.connection?.name||'Choose a provider in Connections')}. Sends your question and up to 16,000 characters of this note with basic redaction. Sensitive details can remain.</p>${field('askText','Question',question,'What are the main decisions?')}${data.connection?button('Ask provider','ask','primary'):button('Set up connection','goConnect','primary')}<div class="response">${esc(answer)}</div></div>`
 pane+=`<div class="writer"><div class="line">${note.sha?`<strong class="fill">${esc(note.path)}</strong>`:field('newPath','Vault path',note.path,'01 Inbox/New note.md')}${button('Save','save','primary')}</div>
 <div class="line wrap">${bar}${note.sha?button('Graph','localGraph','compact'):''}<small class="fill" id="dirty">${dirty?'Unsaved':note.sha?'Saved':'New note'}</small></div>${body}
 <div class="relations"><b>Linked notes</b> ${note.links.map(x=>x.path?button(x.key,'read','plain',x.path):`<small>${esc(x.key)} (?)</small>`).join(' · ')||'—'}<br><b>Backlinks</b> ${note.back.map(p=>button(base(p),'read','plain',p)).join(' · ')||'—'}<br>${note.tags.map(t=>button('#'+t,'tagSearch','plain',t)).join(' ')}</div></div>`
 }
 return `<div class="line"><h1 class="fill">Notes</h1><button id="paletteBtn" title="Command palette">Commands　⌘P</button>${button('New note','newNote','primary')}</div>${indexBar()}<div class="notebook">${pane}</div>`
}
function mountNotes(){
 setupTabs();recoverDraft()
 $('paletteBtn').onclick=()=>window.notarPalette()
 if($('editor')){
   $('editor').value=note.text
   enhanceWriter()
   $('editor').oninput=e=>{note.text=e.target.value;setDirty(true);$('dirty').textContent='Unsaved'}
 }
 if(!$('editor'))enhanceWriter()
 if($('newPath'))$('newPath').oninput=e=>{note.path=e.target.value;setDirty(true)}
 if($('askText'))$('askText').oninput=e=>question=e.target.value
 $('find').oninput=e=>query=e.target.value
 $('find').onkeydown=e=>{if(e.key==='Enter')workspaceClick('find')}
}
function markdown(text){
 const md=window.markdownit({html:false,breaks:true})
 const illustrations=note.inline||[]
 illustrations.forEach((item,i)=>{text=text.replaceAll(item.markup,'![Local image](organizer-image-'+i+')')})
 md.renderer.rules.image=(tokens,i)=>{
   const key=/^organizer-image-([0-9]+)$/.exec(tokens[i].attrGet('src'))
   const item=key&&illustrations[+key[1]]
   return item?'<img class="inlineAsset" alt="'+esc(item.name)+'" src="'+esc(item.src)+'">':esc(tokens[i].content)
 }
 md.renderer.rules.link_open=()=>'<span class="external">'
 md.renderer.rules.link_close=()=>'</span>'
 md.renderer.rules.text=(tokens,i)=>tokens[i].content.split(/(\[\[[^\]]+\]\])/g).map(s=>{
   if(!s.startsWith('[['))return esc(s)
   const [key,label]=s.slice(2,-2).split('|')
   const link=note.links.find(x=>x.key===key.split('#')[0])
   return link?.path?button(label||key,'read','plain',link.path):esc(s)
 }).join('')
 return md.render(text)
}
function connectionsPage(d){
 const p=connectionForm||d.connection||{name:'ChatGPT via Codex',model:''}
 const options=Object.keys(d.presets).map(name=>`<option ${name===p.name?'selected':''}>${esc(name)}</option>`).join('')
 return `<h1>Connections</h1><p>Choose a model for note questions and optional filing suggestions.</p>
 <div class="hero"><div class="fill"><h3>${esc(d.connection?.name||'Local rules')}</h3><div>${esc(d.connection?.model|| (d.connection?'Default model':'No provider selected'))}</div></div>${d.connection?button('Test connection','test')+button('Disconnect','disconnect'):''}</div>
 <div class="panel"><label class="field">Provider<select id="providerSelect">${options}</select></label>
 ${p.name==='Custom'?field('endpoint','OpenAI-compatible base URL',p.base,'https://provider.example/v1'):''}
 ${field('model','Model ID',p.model,p.name==='ChatGPT via Codex'?'Use Codex default':'Provider model ID')}
 ${p.name==='ChatGPT via Codex'?`<p>${d.codex?'Codex CLI detected. Your existing ChatGPT login stays with Codex.':'Install Codex CLI first.'} If needed, run <code>codex login</code> in Terminal. Requests count toward your plan.</p>`:field('secret','API key','','Leave blank to reuse the saved key','password')+'<p>Keys stay in macOS Keychain. Local servers may accept an empty key. Claude requires an Anthropic API key for direct calls.</p>'}
 ${button('Save connection','provider','primary')}</div>
 <div class="row"><div class="fill"><strong>Use AI for uncertain files</strong><p>Optional. May use paid credits. Runs only after local rules and prior decisions.</p></div>${d.provider!=='none'?toggle(d.ai,'ai','Use AI for suggestions'):''}</div>`
}
function syncPage(d){
 const p=pairForm||d.pair||{}
 return `<h1>Folder sync</h1><p>Keep a Markdown subfolder in sync with another local or cloud-backed folder. Existing files are compared by content. Deletions stay local.</p>
 <div class="panel">${field('local','Vault subfolder',p.folder,'Projects/Research')}<div class="line">${field('peer','Second folder',p.peer,'Choose a folder on this Mac')}${button('Choose…','pick')}</div>${button('Preview changes','preview_sync','primary')}</div>
 ${syncPreview?`<h2>${num(syncPreview.total)} changes · ${num(syncPreview.conflicts)} conflicts</h2><p>Both copies are kept for conflicts. Only the first 150 paths are shown.</p>${button('Sync all non-conflicting notes','sync','primary')}${syncPreview.changes.map(c=>`<div class="row"><span class="badge">${esc(c.direction)}</span><span class="fill">${esc(c.path)}</span></div>`).join('')}`:''}
 ${d.pair?`<h2>Saved pair</h2><p>${esc(d.pair.folder)} ↔ ${esc(d.pair.peer)}</p><div class="row"><div class="fill"><strong>Sync after daily organization</strong><p>${d.daily?'Daily filing is on.':'Turn on daily organization in Overview to schedule sync.'} ${esc(d.sync_last)}</p></div>${toggle(d.sync_daily,'sync_daily','Daily sync')}</div>`:''}`
}
function agentsPage(d){
 const command=JSON.stringify({mcpServers:{organizer:{command:d.server,args:['--vault',vaultID]}}},null,2)
 return `<h1>Agents</h1><p>Connect Codex, Claude Code or another MCP client over local standard input and output. Share one folder for reading, search and new note proposals.</p>
 <div class="panel">${field('shared','Shared vault subfolder',d.shared,'Projects/Research')}<div class="line">${button('Share folder','share','primary')}${d.shared?button('Turn off access','unshare'):''}${button('Refresh','status')}</div></div>
 <h2>Client setup</h2><p>${d.shared?'Sharing '+esc(d.shared):'Access is off.'} Add this server in your client and index the vault for search. The client may send shared content to its AI provider.</p><pre id="mcp">${esc(command)}</pre>
 ${button('Copy JSON','copy')}${button('Copy Codex command','copyCodex')}${button('Copy Claude command','copyClaude')}
 <h2>Proposed notes</h2>${d.drafts.map(x=>`<details><summary>${esc(x.path)}</summary><pre>${esc(x.body)}</pre>${button('Create note','accept','primary',x.id)}${button('Dismiss','reject','',x.id)}</details>`).join('')||'<p>No proposals waiting for approval.</p>'}`
}
document.addEventListener('change',e=>{
 if(e.target.id==='providerSelect'){
  const name=e.target.value
  connectionForm=data.profiles[name]||{name,base:data.presets[name][0],model:data.presets[name][1]}
  render()
 }
})
document.addEventListener('keydown',e=>{
 if(window.NotarMac?.visible())return
 if(!document.querySelector('dialog[open]')&&e.metaKey&&e.key==='s'&&page===5&&note){e.preventDefault();workspaceClick('save')}
 if(!document.querySelector('dialog[open]')&&data&&e.metaKey&&e.key==='n'&&!busy){e.preventDefault();navigate(5);workspaceClick('newNote')}
 if(e.key==='Enter'&&e.target.matches('g[data-op]'))workspaceClick(e.target.dataset.op,e.target)
})
document.addEventListener('click',e=>{
 const g=e.target.closest('g[data-op]')
 if(g)workspaceClick(g.dataset.op,g)
})
function workspaceClick(op,b){
 const path=b?.dataset.path
 const d=data
 switch(op){
 case 'notesHome':navigate(5);break
 case 'goConnect':navigate(6);break
 case 'folder':loadFiles(path,'Notes');break
 case 'prevFolder':case 'nextFolder':loadFiles(listing.folder,listing.type,listing.filter,listing.offset+(op==='nextFolder'?100:-100));break
 case 'read':guardDraft(()=>{page=5;send('read',{path})});break
 case 'find':case 'tagSearch':
  page=5;query=op==='find'?$('find').value:'#'+path
  if(!query.trim())loadFiles(listing?.folder||'','Notes')
  else send('search',{query})
  break
 case 'newNote':
  guardDraft(()=>{
   note={path:joinPath(listing?.folder||'01 Inbox','Untitled.md'),sha:'',text:'',links:[],tags:[],back:[]}
   setDirty(false);mode='edit';answer='';question='';render();$('newPath').select()
  })
  break
 case 'mode':mode=path;render();break
 case 'save':
  if(!note.path.trim())break
  send('save',{path:note.path,sha:note.sha,text:note.text});break
 case 'ask':
  ask('Send this question and note excerpt?',d.connection.name+' will receive the question and up to 16,000 characters from this note. Usage limits or fees may apply.',()=>send('ask',{question,text:note.text}));break
 case 'provider':{
  const params={name:$('providerSelect').value,model:$('model').value,base:$('endpoint')?.value||'',secret:$('secret')?.value||''}
  if($('secret'))$('secret').value=''
  send('provider',params);break
 }
 case 'test':send('test');break
 case 'disconnect':ask('Disconnect provider?','This deletes the saved key for this endpoint. Codex sign-in stays unchanged.',()=>send('disconnect'));break
 case 'pick':send('pick');break
 case 'preview_sync':
  pairForm={folder:$('local').value,peer:$('peer').value}
  send('preview_sync',pairForm);break
 case 'sync':
  if(!syncPreview||$('local').value.trim()!==syncPreview.pair.folder||$('peer').value.trim()!==syncPreview.pair.peer){$('banner').textContent='Preview the updated pair first.';break}
  ask('Sync these folders?',`Copy ${syncPreview.total-syncPreview.conflicts} notes between ${syncPreview.pair.folder} and ${syncPreview.pair.peer}. Cloud-backed folders may upload these files.`,()=>send('sync',{...syncPreview.pair,token:syncPreview.token}));break
 case 'sync_daily':
  if(d.sync_daily)send('sync_daily',{on:false})
  else ask('Enable daily sync?', 'Future changes to the saved folders will sync automatically after daily organization.',()=>send('sync_daily',{on:true}))
  break
 case 'share':{
  const folder=$('shared').value.trim()
  ask('Share this folder with MCP clients?',folder+' will be readable to local clients using this server. Agents can only propose new notes.',()=>send('share',{folder}));break
 }
 case 'unshare':send('share',{folder:''});break
 case 'accept':case 'reject':send(op,{id:Number(path)});break
 case 'copy':case 'copyClaude':case 'copyCodex':{
  const command=op==='copy'?$('mcp').textContent:(op==='copyClaude'?'claude mcp add --transport stdio organizer -- ':'codex mcp add organizer -- ')+"'"+d.server.replaceAll("'","'\\''")+"'"
  send('copy',{content:command+(op==='copy'?'':' --vault '+vaultID)});break
 }
 default:return false
 }
 return true
}
