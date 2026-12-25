import sys,sqlite3,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path('../Notar.app/Contents/Resources').resolve()))
from organizer import vault_view as v, catalog,workspace
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp).resolve()
    folder=root/'vault'
    folder.mkdir()
    d=SimpleNamespace(vault=folder,protected=[],extra={},db=sqlite3.connect(':memory:'))
    d.db.executescript(workspace.SCHEMA)
    with patch.object(catalog,'location',return_value=root/'inventory.sqlite'):
        for i in range(670):
            f=folder/f'{i:03}'
            f.mkdir()
        for i in range(705):
            p=folder/'669'/f'Note {i}.md'
            p.write_text(f'# Item {i}')
        (folder/'669'/'cover.png').write_bytes(b'image')
        (folder/'Secret.md').symlink_to(folder/'669'/'Note 0.md')
        catalog.build(d)
        a=v.initial(d,None)
        assert a['catalog']['Notes']==705 and a['files']
        assert v.browse(d,{})['total']==706
        assert v.browse(d,dict(folder='669',offset=640,kind='Notes'))['total']==705
        assert v.browse(d,dict(q='Note 700'))['items'][0]['name']=='669/Note 700.md'
        assert v.resolve(d,dict(target='Note 700'))['body']=='# Item 700'
        assert v.load(d,'669/cover.png')['reveal'].endswith('cover.png')
        for bad in ['Secret.md','../inventory.sqlite']:
            try:v.load(d,bad)
            except ValueError:continue
            raise AssertionError(bad)
        pt=v.points(d,dict(op='points'))
        assert pt['count']==706
        assert v.points(d,dict(op='point',row=706,stamp=pt['stamp']))['name']
        print("PASS 670 folders, 706 graph nodes, deep search, file opening and safe paths")
