import sys, json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path('../Notar.app/Contents/Resources').resolve()))
from organizer import notar_ui,connections
class Vault:
    def __init__(self):
        self.prefs={'connection':dict(name='Ollama',model='fixture')}
    def pref(self,k,default=None):return self.prefs.get(k,default)
    def save(self,k,v):self.prefs[k]=v
d=Vault()
req=dict(op='ask',question='Which date?',provider='Ollama',model='fixture',approved=True,sources=[dict(name='Work.md',text='Friday')])
with patch.object(connections.Connection,'send',return_value='Friday [1]') as send:
    for bad in [dict(approved=False),dict(provider='OpenAI'),dict(model='other'),dict(sources=[]),dict(sources=req['sources']*6),dict(question=' '),dict(sources=[dict(name='a',text='x'*20001)])]:
        try:notar_ui.handle(d,{**req,**bad})
        except ValueError:continue
        raise AssertionError(list(bad))
    send.assert_not_called()
    assert notar_ui.handle(d,req)['answer']=='Friday [1]'
    assert json.loads(send.call_args.args[1])['sources']==req['sources']
    send.return_value='{"folder":"Unknown","tags":["work","work","projects/a","bad tag"]}'
    result=notar_ui.handle(d,{**req,'op':'analyze','text':'Note','folders':['Work']})
    assert result==dict(folder='',choices=['#work','#projects/a'])
print('PASS assistant scope, consent, size, model changes, dispatch and classification')
import tempfile
from types import SimpleNamespace
with tempfile.TemporaryDirectory() as tmp:
    vault=SimpleNamespace(vault=Path(tmp).resolve(),protected=[])
    for i in range(640):
        (vault.vault/f"{i:03}.md").write_text("example")
    snap=notar_ui.snapshot(vault,'639.md')
    assert snap['partial'] and len(snap['files'])<=600
    assert snap['files'][0]['name']=='639.md'
    assert len(set(f['name'] for f in snap['files']))==len(snap['files'])
    with patch.object(notar_ui.time,'monotonic',side_effect=[0,3]):
        assert notar_ui.snapshot(vault)['partial']
print('PASS large vault deadline, file cap and active note availability')
