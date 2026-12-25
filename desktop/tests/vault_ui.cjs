const fs=require('node:fs'),assert=require('node:assert/strict'),{JSDOM}=require('jsdom')
const base='../Notar.app/Contents/Resources/'
const messages=[]
const dom=new JSDOM(fs.readFileSync(base+'index.html','utf8'),{url:'https://notar.test/',runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.webkit={messageHandlers:{desk:{postMessage:m=>{messages.push(m)}}}};w.alert=console.error;w.HTMLElement.prototype.scrollTo=()=>{};w.HTMLDialogElement.prototype.showModal=function(){this.open=true};w.HTMLDialogElement.prototype.close=function(){this.open=false}}})
const w=dom.window,d=w.document
for(const script of [...d.scripts]){
 const s=d.createElement('script');s.textContent=fs.readFileSync(base+script.getAttribute('src'),'utf8');d.body.append(s)
}
const wait=ms=>new Promise(r=>setTimeout(r,ms))
;(async()=>{
 assert.equal(messages.at(-1).op,'vaults')
 w.receive({vaults:['/tmp/Vesper Vault'],projectVault:'/tmp/Vesper Vault'})
 assert.equal(messages.at(-1).op,'open_vault')
 w.receive({opened:'abc'})
 await wait(40)
 assert.equal(messages.at(-1).op,'notar_ui')
 const snap={vault:'/tmp/Vesper Vault',counts:{},graph:{},sources:[],profiles:{},presets:{},notarResult:{catalog:{Notes:248514,Other:926287},files:[{name:'Welcome to Notar.md',body:'# Welcome to Notar\n\nHello [[Idea]]'},{name:'Idea.md',body:'# Idea\n\n#notes'}]}}
 w.receive(snap)
 await wait(500)
 const host=d.querySelector('#notarReact'),sh=host.shadowRoot,el=q=>sh.querySelector(q)
 assert.ok(!host.hidden)
 await wait(150)
 assert.equal(messages.at(-1).request.op,'browse')
 w.receive({...snap,notarResult:{counts:{Notes:248514,Other:926287},total:1174801,offset:0,items:[{name:'Past/Hidden.md',kind:'Notes',modified:1}],folders:[['Past',1174801]],errors:0}})
 await wait(250)
 assert.match(el('.vaultPane').textContent,/1,174,801/)
 assert.match(el('.vaultPane').textContent,/248,514/)
 el('.preview').click();await wait(120)
 assert.equal(messages.at(-1).request.name,'Past/Hidden.md')
 w.receive({...snap,notarResult:{name:'Past/Hidden.md',body:'# Deep link'}});await wait(200)
 assert.equal(el('h1').textContent,'Deep link')
 el('[title="Graph view"]').click();await wait(150)
 assert.match(el('.vaultMap').textContent,/1,174,801/)
 assert.ok(el('g[aria-label="Past"]'))
 assert.match(el('.vaultMap').textContent,/All file nodes/)
 console.log('PASS packaged large-vault UI, full counts, opening a deep note and folder graph')
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>dom.window.close())
