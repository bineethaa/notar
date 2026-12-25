const fs=require('node:fs'),assert=require('node:assert/strict'),{JSDOM}=require('jsdom')
const base="macos/"
const dom=new JSDOM(fs.readFileSync(base+'index.html','utf8'),{runScripts:'dangerously',beforeParse(w){w.webkit={messageHandlers:{desk:{postMessage:m=>{}}}};w.HTMLDialogElement.prototype.showModal=function(){this.open=true};w.HTMLDialogElement.prototype.close=function(){this.open=false}}})
const w=dom.window,d=w.document
for(const script of [...d.scripts]){
 const s=d.createElement('script');s.textContent=fs.readFileSync(base+script.getAttribute('src'),'utf8');d.body.append(s)
}
w.eval("chooser(['/tmp/Notebook'])")
assert.equal(d.querySelector('.gate h1').textContent,'Notar')
w.eval("data={counts:{},folders:[],vault:'/tmp/Test',graph:{},sources:[]};page=5;document.body.className='page5';listing={items:[{name:'Example.md'}],folder:'',total:1};note={path:'Example.md',sha:'sample',text:'Hello',links:[],tags:[],back:[]};mode='split';$('app').innerHTML=notesPage();mountNotes()")
const edit=d.querySelector('#editor')
assert.ok(edit)
edit.setSelectionRange(0,5);d.querySelector('[title=Bold]').click()
assert.equal(edit.value,'**Hello**')
assert.equal(d.querySelector('#liveNote strong').textContent,'Hello')
assert.equal(w.eval('dirty'),true)
w.notarPalette();assert.ok(d.querySelector('#commands').open)
w.notarSidebar();assert.ok(d.documentElement.classList.contains('noSidebar'))
dom.window.close()
console.log('PASS chooser, Markdown editing, split preview, command palette and focus controls')
