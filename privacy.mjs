export const hidden='[Sensitive content hidden]'
const secret=/(?:\b(?:api[ _-]?key|password|passphrase|access[ _-]?token|auth[ _-]?token|bearer|secret|private[ _-]?key|credentials?|gateway\.key|refresh[ _-]?token|authorization)\b|(?:gh[pousr]_|github_pat_|sk[-_]|nvapi-|nsec1|jv_|xox[baprs]-|AIza|AKIA|eyJ)[a-z0-9_.+/=-]{8,}|[a-z0-9_+/=-]{32,}|(?:token|key|passwd)\s*[:=])/i
export const mask=s=>String(s||'').replace(/-----BEGIN [^\n]*PRIVATE KEY-----[\s\S]*?(?:-----END [^\n]*PRIVATE KEY-----|$)/gi,hidden).split(/\r?\n/).map(l=>secret.test(l)?hidden:l.replace(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/gi,'[email hidden]')).join('\n')
export const guarded=n=>/(^|\/)(private|archive[d]?|secrets?|credentials?|node_modules|[^/]+\.app)(\/|$)/i.test(n.name)||mask(n.name+'\n'+n.body).includes(hidden)
export const snippet=n=>guarded(n)?hidden:mask(n.body).replace(/^---\s*\n[\s\S]*?\n---\s*\n/,'').replace(/^# .+$/m,'').replace(/[\[\]*`#>]/g,'').trim().slice(0,165)||'Empty note'
export function groupDate(t){
 if(!t)return 'Undated'
 const date=new Date(t),now=new Date(),days=Math.round((now.setHours(0,0,0,0)-date.setHours(0,0,0,0))/86400000)
 return days===0?'Today':days===1?'Yesterday':days<7?'Previous 7 days':days<30?'Previous 30 days':date.toLocaleDateString(undefined,{month:'long',year:'numeric'})
}
