import os,sys,tempfile,json,subprocess
from pathlib import Path
root=Path(tempfile.mkdtemp()).resolve()
res=Path('../Notar.app/Contents/Resources').resolve()
env=dict(os.environ,HOME=str(root),ORGANIZER_CONFIG=str(root/'test.toml'),PYTHONPATH=str(res))
def run(**req):
 r=subprocess.run([res/'runtime/bin/python3','-B','-m','organizer.desktop'],input=json.dumps(req),text=True,capture_output=True,env=env,cwd=res)
 if not r.stdout:raise AssertionError(r.stderr)
 return json.loads(r.stdout.splitlines()[-1])
k=run(op='create_vault',path=str(root/'notes'))['opened']
def ui(op='list',**kw):
 r=run(op='notar_ui',vaultID=k,request=dict(op=op,**kw))
 assert 'notarResult' in r,r.get('error',str(list(r)))
 return r['notarResult']
ui('folder',name='Work')
ui('create',name='Work/A.md',body='First')
ui('save',name='Work/A.md',body='Changed',previous='First')
assert 'error' in run(op='notar_ui',vaultID=k,request=dict(op='save',name='Work/A.md',previous='First',body='Oops'))
ui('move',name='Work/A.md',to='B.md',previous='Changed')
assert any(f.get('body')=='Changed' and f['name']=='B.md' for f in ui()['files'])
ui('trash',name='B.md',previous='Changed')
assert not any(f.get('body') for f in ui()['files'])
assert list((root/'notes/.trash').glob('*B.md'))
print('PASS native editor CRUD, stale writes and trash')
