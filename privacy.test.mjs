import {test} from 'node:test'
import assert from 'node:assert/strict'
import {mask,guarded,snippet,hidden,groupDate} from './privacy.mjs'
test('Sensitive previews, outbound masking and dates',()=>{
 for(const s of ['nvapi-'+'x'.repeat(20),'ghp_'+'s'.repeat(14),'sk_example_123456789','a'.repeat(64),'password = hello','-----BEGIN PRIVATE KEY-----\ntest\n-----END PRIVATE KEY-----']){
 const n={name:'Inbox.md',body:'title\n'+s+'\nend'}
 assert.equal(snippet(n),hidden)
 assert.equal(mask(n.body),'title\n'+hidden+'\nend')
 assert.ok(n.body.includes(s))
 }
 assert.ok(guarded({name:'Private/Note.md',body:'text'}))
 assert.equal(groupDate(Date.now()),'Today')
})
