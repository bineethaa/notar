'use strict'
const rootUI=document.documentElement
window.notarSidebar=()=>{if(data)rootUI.classList.toggle('noSidebar')}
const commands=document.createElement('dialog')
commands.id='commands'
commands.innerHTML='<input type="search" aria-label="Search commands" placeholder="Find a command…" autocomplete="off"><div></div>'
document.body.append(commands)
const searchCommands=commands.querySelector('input')
function commandList(){
 const choices=[['New note',()=>{navigate(5);workspaceClick('newNote')}],['Find a note',()=>{navigate(5);$('find')?.focus()}],['Toggle sidebar',notarSidebar],...Array.from(document.querySelectorAll('nav [data-page]'),b=>[b.innerText.trim(),()=>b.click()])]
 if(note&&page===5)choices.unshift(['Focus writing',()=>rootUI.classList.toggle('focusNote')],['Split preview',()=>{mode='split';render()}],['Read note',()=>{mode='preview';render()}])
 const results=commands.querySelector('div')
 results.replaceChildren()
 for(const [name,fn] of choices.filter(([label])=>label.toLowerCase().includes(searchCommands.value.toLowerCase()))){
  const b=document.createElement('button')
  b.textContent=name
  b.onclick=()=>{commands.close();fn()}
  results.append(b)
 }
 if(!results.children.length)results.textContent='No matching commands'
}
window.notarPalette=()=>{
 if(!data||busy||document.querySelector('dialog[open]')||document.body.classList.contains('chooser'))return
 searchCommands.value=''
 commandList();commands.showModal();searchCommands.focus()
}
searchCommands.oninput=commandList
searchCommands.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();commands.querySelector('button')?.click()} if(e.key==='ArrowDown'){e.preventDefault();commands.querySelector('button')?.focus()}}
commands.addEventListener('keydown',e=>{
 if(!e.target.matches('button'))return
 if(e.key==='ArrowDown')e.target.nextElementSibling?.focus()
 if(e.key==='ArrowUp')(e.target.previousElementSibling||searchCommands).focus()
})
document.addEventListener('keydown',e=>{
 if(window.NotarMac?.visible())return
 if(e.key==='Escape'&&!document.querySelector('dialog[open]'))rootUI.classList.remove('focusNote','noSidebar')
 if(e.metaKey&&e.key==='p'){e.preventDefault();notarPalette()}

})
const tools=[['Heading','H','# '],['Subheading','H₂','## '],['Bold','B','**','**'],['Italic','I','_','_'],['Checklist','☑','- [ ] '],['Bullets','•','- '],['Blockquote','❝','> '],['Code','‹›',String.fromCharCode(96),String.fromCharCode(96)],['Wiki link','[[ ]]','[[',']]'],['Tag','#','#','']]
function enhanceWriter(){
 const writer=document.querySelector('.writer')
 if(!writer)return
 const focus=document.createElement('button')
 focus.textContent=rootUI.classList.contains('focusNote')?'Exit focus':'Focus'
 focus.className='compact'
 focus.onclick=()=>{rootUI.classList.toggle('focusNote');focus.textContent=rootUI.classList.contains('focusNote')?'Exit focus':'Focus'}
 writer.querySelector('.line').append(focus)
 const editor=$('editor')
 if(!editor)return
 const bar=document.createElement('div')
 bar.className='formatting'
 bar.setAttribute('aria-label','Format note')
 bar.setAttribute('role','group')
 for(const [title,label,left,right] of tools){
  const b=document.createElement('button')
  b.title=title;b.setAttribute('aria-label',title);b.textContent=label
  b.onmousedown=e=>e.preventDefault()
  b.onclick=()=>{
   if(editor.disabled||busy)return
   editor.focus()
   let a=editor.selectionStart,z=editor.selectionEnd
   if(right===undefined)a=a?editor.value.lastIndexOf('\n',a-1)+1:0
   const original=editor.value.slice(a,z)
   const insert=right===undefined?original.split('\n').map(line=>left+line).join('\n'):left+original+right
   editor.setSelectionRange(a,z)
   if(!document.execCommand?.('insertText',false,insert)){
    editor.setRangeText(insert,a,z,'end');editor.dispatchEvent(new Event('input',{bubbles:true}))
   }
   editor.setSelectionRange(a+left.length,a+insert.length-(right||'').length)
  }
  bar.append(b)
 }
 const count=document.createElement('small');bar.append(count)
 const update=()=>{
  count.textContent=(editor.value.match(/\S+/g)||[]).length+' words · '+editor.value.length+' characters'
  if($('liveNote'))$('liveNote').innerHTML=markdown(editor.value)
 }
 editor.addEventListener('input',update)

 writer.insertBefore(bar,writer.children[2])
 update()
}


const trailByVault=new Map()
function setupTabs(){
 const notebook=document.querySelector('.notebook')
 if(!notebook||!vaultID)return
 let paths=trailByVault.get(vaultID)||[]
 if(note?.sha&&!paths.includes(note.path))paths=[...paths.slice(-7),note.path]
 trailByVault.set(vaultID,paths)
 const bar=document.createElement('div');bar.className='noteTabs'
 const tab=(label,fn,title=label)=>{
  const b=document.createElement('button');b.type='button';b.textContent=label;b.title=title;b.onclick=fn;bar.append(b);return b
 }
 for(const path of paths){
  const b=tab(base(path).replace(/\.md$/i,''),()=>{if(!busy&&note?.path!==path)workspaceClick('read',{dataset:{path}})},path)
  if(note?.path===path)b.setAttribute('aria-current','page')
  if(note?.path!==path)tab('×',()=>{trailByVault.set(vaultID,paths.filter(p=>p!==path));bar.remove();setupTabs()},'Close '+path)
 }
 if(paths.length)notebook.before(bar)
}
let draftTimer
function draftKey(){return 'notar.draft.'+vaultID}
function backupDraft(){
 if(!vaultID||!note||!dirty)return
 try{
  localStorage.setItem(draftKey(),JSON.stringify({text:note.text,path:note.path,sha:note.sha,time:Date.now()}))
  if($('dirty'))$('dirty').textContent='Draft saved locally'
 }catch{if($('dirty'))$('dirty').textContent='Unsaved · use ⌘S'}
}
function discardDraft(){
 clearTimeout(draftTimer)
 if(!vaultID)return
 try{localStorage.removeItem(draftKey())}catch{}
}
function recoverDraft(){
 if(!vaultID||note||!data)return
 let item
 try{item=JSON.parse(localStorage.getItem(draftKey()))}catch{return}
 if(!item||typeof item.text!=='string'||typeof item.path!=='string')return
 const area=document.querySelector('.welcome>div')
 if(!area)return
 const recover=document.createElement('button')
 recover.textContent='Recover draft · '+base(item.path)
 recover.onclick=()=>{
  if(busy)return
  note={path:item.path,sha:item.sha||'',text:item.text,links:[],tags:[],back:[]}
  mode='edit';setDirty(true);render()
 }
 const dismiss=document.createElement('button')
 dismiss.textContent='Discard draft'
 dismiss.onclick=()=>ask('Discard recovered draft?','This removes the local draft only. Your Markdown file will stay unchanged.',()=>{discardDraft();render()})
 area.prepend(recover,dismiss)
}
document.addEventListener('input',e=>{
 if(!['editor','newPath'].includes(e.target.id))return
 clearTimeout(draftTimer)
 const current=note,scope=vaultID
 draftTimer=setTimeout(()=>{if(note===current&&scope===vaultID)backupDraft()},450)
})
window.addEventListener('blur',backupDraft)

