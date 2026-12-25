'use strict'
;(()=>{
 const host=document.createElement('div')
 host.id='notarReact'
 host.hidden=true
 document.body.append(host)
 const shadow=host.attachShadow({mode:'open'})
 const css=document.createElement('link')
 css.rel='stylesheet';css.href='notar.workspace.css'
 const mount=document.createElement('div')
 shadow.append(css,mount)
 const title=document.createElement('div')
 title.id='macTools';title.hidden=true
 document.querySelector('main').prepend(title)
 const pages=[[12,'Quick capture'],[11,'Calendar'],[9,'File library'],[14,'Organize vault'],[1,'Review'],[4,'History & undo'],[10,'Knowledge graph'],[13,'Tags'],[3,'Link repair'],[6,'AI connections'],[8,'Agents'],[7,'Folder sync'],[0,'Automation'],[-1,'Switch vault']]
 const post=m=>window.webkit.messageHandlers.desk.postMessage(m)
 let inflight=null, mounted=false, init=true, tail=Promise.resolve()
 const previous=window.receive
 const originalPalette=window.notarPalette
 const originalSidebar=window.notarSidebar
 const storage={
 get(k){try{return localStorage.getItem(k)}catch{return null}},
 set(k,v){try{localStorage.setItem(k,v)}catch{}},
 remove(k){try{localStorage.removeItem(k)}catch{}}
 }
 function notify(text){
  $('banner').textContent=text
  $('banner').className='error'
 }
 window.alert=msg=>notify(String(msg))
 function rpc(request){
  const id=vaultID
  const work=tail.then(()=>new Promise((resolve,reject)=>{
   if(!id||id!==vaultID||busy){reject(new Error('Wait for the current operation to finish.'));return}
   inflight={resolve,reject}
   post({op:'notar_ui',vaultID:id,request})
  }))
  tail=work.catch(()=>{})
  return work
 }
 const mac=window.NotarMac={
  pages,request:rpc,
  get indexed(){return data?.indexedNotes||0},
  index(){storage.set(mac.key+'pauseIndex',mac.indexing?'yes':'no');post({op:mac.indexing?'pauseIndex':'startIndex'})},
  reveal:path=>post({op:'reveal',path}),
  visible:()=>!host.hidden&&title.hidden,
  get key(){return 'notar.'+vaultID+'.'},
  get name(){return base(data?.vault||'Notes')},
  get connection(){return data?.connection},
  last:()=>storage.get(mac.key+'last'),
  remember:n=>storage.set(mac.key+'last',n),
  draft(d){storage.set(mac.key+'draft',JSON.stringify(d));post({op:'dirty',value:true})},
  saved(d){const k=mac.key+'draft';try{const prev=JSON.parse(storage.get(k));if(prev?.name===d.name&&prev?.body===d.body)storage.remove(k)}catch{}post({op:'dirty',value:!!captureDraft})},
  tools:async n=>{
    await tail
    if(busy||inflight)return
    if(n===-1){
      if(captureDraft||dirty)return studioClick('switchVault')
      init=false;send('vaults');return
    }
    if(n===5)return display()
    if(!data)return
    if(n===10&&mac.showGraph){if(!title.hidden)await display();mac.showGraph();return}
    if(n===9&&mac.inventory&&mac.showFiles){if(!title.hidden)await display();mac.showFiles();return}
    host.hidden=false;title.hidden=false
    host.inert=true
    title.innerHTML='<button id="backWorkspace">‹ Back to notes</button><select aria-label="Workspace tools">'+pages.filter(([id])=>id>=0).map(([id,label])=>'<option value="'+id+'">'+label+'</option>').join('')+'</select>'
    title.querySelector('select').value=String(n)
    title.querySelector('select').onchange=e=>{
      const target=Number(e.target.value)
      e.target.value=String(n)
      if(busy||inflight){notify('Please wait for this tool to finish loading.');return}
      mac.tools(target)
    }
    $('backWorkspace').onclick=()=>{if(!busy)display()}
    document.body.classList.remove('reactNotes')
    navigate(n)
    document.body.classList.add('nativeTool',...(localStorage.light==='false'?['darkMac']:[]))
  }
 }
 async function display(path){
  if(busy||!vaultID)return
  const id=vaultID
  try{
   $('banner').textContent='Opening notes…'
   const {files,skipped,partial,catalog}=await rpc({op:'list',preferred:path||mac.last()})
   if(id!==vaultID)return
   mac.inventory=catalog||null
   if(catalog?.Notes>0&&!mac.indexing&&data.indexedNotes<catalog.Notes&&storage.get(mac.key+'pauseIndex')!=='yes'){
     post({op:'startIndex'})
   }
   if(document.documentElement.classList.contains('graphScreen'))setGraphScreen(false)
   title.hidden=true
   document.body.className='reactNotes'
   host.hidden=false;host.inert=false
   $('app').replaceChildren()
   page=5
   storage.set("notar.lastVault",data.vault)
   if(!mounted){
    mounted=true;mac.mount(mount,files)
    const raw=storage.get(mac.key+'draft')
    if(raw){
     try{
      const draft=JSON.parse(raw)
      if(files.some(x=>x.name===draft.name&&x.body===draft.body))storage.remove(mac.key+'draft')
      else if(typeof draft.body==='string'){
       ask('Recover unsaved draft?',draft.name+' can be recovered as a separate note. Your original stays unchanged.',async()=>{
        try{const name='Recovered '+Date.now()+'.md';await rpc({op:'create',name,body:draft.body});storage.remove(mac.key+'draft');display(name)}catch(e){notify(e.message)}
       })
      }
     }catch{}
    }
   }else mac.refresh(files,path)
   $('banner').textContent=partial?'Discovering files in the background…':skipped?skipped+' notes outside editor limits. Use File library to browse.':''
  }catch(e){notify(e.message);if(!mounted)chooser([data?.vault].filter(Boolean))}
 }
 window.notarPalette=()=>mac.visible()?mac.palette?.():originalPalette()
 window.notarSidebar=()=>mac.visible()?mac.sidebar?.():originalSidebar()
 window.receive=r=>{
  if(r.quickCapture&&mac.visible()){mac.openTools?.(12);return}
  if(r.catalogDone&&r.catalogDone===vaultID&&mac.visible()){
   mac.catalogDone?.(r.success)
   $('banner').textContent=r.success?'':'Refresh failed. The previous inventory is still available.'
   return
  }
  if(r.indexUpdate&&r.indexUpdate===vaultID&&mac.visible()){
   mac.indexing=!!r.running;mac.progress=r.status;mac.indexStatus?.(r.status,r.running);return
  }
  if(inflight){
   if(r.progress)return
   if(r.error||r.notarResult){
    const waiter=inflight;inflight=null
    if(r.error){notify(r.error);waiter.reject(new Error(r.error))}
    else {data=r;waiter.resolve(r.notarResult)}
    return
   }
  }
  if(r.vaults){
   host.hidden=title.hidden=true
   mac.indexing=false;mac.progress=''
   if(mounted){mac.unmount();mounted=false}
   const auto=init&&!r.resume&&(storage.get('notar.lastVault')||r.projectVault)
   init=false
   previous({vaults:r.vaults})
   if(r.resume){vaultID=r.resume;busy=false;pending="";display();return}
   if(auto&&(r.vaults.includes(auto)||auto===r.projectVault))send('open_vault',{path:auto})
   return
  }
  if(r.opened||r.resume){
   vaultID=r.opened||r.resume;busy=false;pending=''
   display();return
  }
  if(mac.visible()&&r.error){notify(r.error);busy=false;return}
  if(mac.visible()&&r.counts){busy=false;data=r;pending='';if(r.message)$('banner').textContent=r.message;return}
  if(mac.visible()&&(r.indexUpdate||r.catalogDone||r.agenda||r.progress))return
  if(r.note&&mounted){
    if(pending==='capture'){captureDraft='';setDirty(false)}
    busy=false;pending='';data=r;note=null;display(r.note.path);return
  }
  previous(r)
  if(!title.hidden)document.body.classList.add('nativeTool',...(localStorage.light==='false'?['darkMac']:[]))
 }

 window.startNotar=()=>send('vaults')
})()
