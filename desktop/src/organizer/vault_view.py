"""Paged views over the atomically published native file inventory."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from . import catalog, workspace, library
from .journal import check

def connect(d):
    return sqlite3.connect(catalog.location(d).as_uri()+"?mode=ro&immutable=1",uri=True)

def summary(db):
    return json.loads(db.execute("select data from summary").fetchone()[0])

def checked(d,name):
    path=workspace.safe(d,name,True)
    if not path.is_file():
        raise ValueError("File moved or unavailable. Refresh the vault.")
    return path

def load(d,name):
    path=checked(d,name)
    kind=library.kind(path)
    if kind!="Notes" or path.stat().st_size>4_000_000:
        return dict(reveal=str(path))
    workspace.safe(d,name)
    return dict(name=name,body=path.read_bytes().decode("utf8"),modified=path.stat().st_mtime_ns//1000000)

def browse(d,req):
    folder=req.get("folder","")
    root=workspace.safe(d,folder,True)
    if not root.is_dir(): raise ValueError("Folder no longer exists")
    prefix=folder+"/" if folder else ""
    kind=req.get("kind","All")
    q=req.get("q","").strip()[:256]
    start=max(0,int(req.get("offset",0)))
    where=[]; args=[]
    def clause(sql,*params):
        where.append(sql);args.extend(params)
    if prefix: clause("path>=? and path<?",prefix,folder+"0")
    if req.get("direct"):clause("instr(substr(path,?),'/')=0",len(prefix)+1)
    if kind!="All": clause("kind=?",kind)
    if q: clause("instr(lower(path),lower(?))>0",q)
    if not catalog.location(d).exists():
        d.extra["listing"]={"refresh":True}
        return dict(pending=True,items=[],folders=[],counts={},total=0,offset=0)
    with closing(connect(d)) as db:
        meta=summary(db)
        groups=meta["groups"] if not prefix else {}
        condition=" and ".join(where) or "1"
        if not prefix and not q and not req.get("direct"):
            total=sum(meta["counts"].values()) if kind=="All" else meta["counts"].get(kind,0)
        else: total=db.execute("select count(*) from inventory where "+condition,args).fetchone()[0]
        start=min(start,max(0,(total-1)//80*80))
        if req.get("groups",True):
            if req.get("direct"):groups={}
            elif prefix or kind!="All" or q:
                groups=dict(db.execute(f"""select substr(path,?,instr(substr(path,?),'/')-1),count(*)
                    from inventory not indexed where {condition} and instr(substr(path,?),'/')>0 group by 1""",
                    [len(prefix)+1,len(prefix)+1,*args,len(prefix)+1]))
            if not q and kind=="All" and not req.get("direct"):
                for entry in catalog.visible_children(d,root):
                    if entry.is_dir(follow_symlinks=False): groups.setdefault(entry.name,0)
        else: groups={}
        sort={"Recent":"modified desc","Oldest":"modified","Path":"path","Reverse":"path desc"}.get(req.get("sort"),"modified desc")
        hint=" indexed by by_path" if prefix and (sort.startswith("path") or total<15000) else (" not indexed" if q or prefix else "")
        rows=db.execute(f"select path,kind,modified from inventory{hint} where {condition} order by {sort} limit 80 offset ?",[*args,start])
        items=[dict(name=n,kind=k,modified=m//1000000) for n,k,m in rows]
        if req.get("refresh"):d.extra["listing"]={"refresh":True}
        links=[]
        by_name={}
        for x in items:
            name=x["name"]
            for alias in [name,Path(name).name,str(Path(name).with_suffix("")),Path(name).stem]:
                by_name[alias.casefold()]=name
        if items and hasattr(d,"db"):
            for src,target in d.db.execute("select source,target from edges where source in ("+",".join("?" for _ in items)+")",[x["name"] for x in items]):
                dest=by_name.get(target.casefold())
                if dest and dest!=src:links.append([src,dest])
        return dict(links=links,counts=meta["counts"],folders=sorted(groups.items(),key=lambda x:x[0].casefold()),total=total,items=items,offset=start,errors=meta["errors"],stamp=int(catalog.location(d).stat().st_mtime*1000))

def resolve(d,req):
    value=req["target"].split("#")[0].strip()
    if not value:return {}
    source=req.get("source","")
    options=[value] if Path(value).suffix.lower() in (".md",".markdown") else [value+".md",value+".markdown",value]
    for opt in options:
        for candidate in (str(Path(source).parent/opt),opt):
            try:return load(d,candidate)
            except (ValueError,OSError):pass
    with closing(connect(d)) as db:
        suffixes=["/"+x.lower() for x in options]
        condition=" or ".join("substr(lower('/'||path),-length(?))=?" for _ in options)
        rows=db.execute("select path from inventory where "+condition+" limit 2",[v for v in suffixes for _ in (0,1)]).fetchall()
        if len(rows)==1:return load(d,rows[0][0])
        return {"ambiguous":len(rows)>1}

def initial(d,preferred):
    if not catalog.location(d).exists():return
    with closing(connect(d)) as db:
        meta=summary(db)
        if sum(meta["counts"].values())<400:return
        files=[]
        candidates=[preferred] if preferred and preferred!="Graph view" else []
        candidates.extend(row[0] for row in db.execute("select path from inventory where kind='Notes' order by modified desc limit 20"))
        for name in candidates:
            try:
                item=load(d,name)
                if "body" in item:
                    files.append(item)
                    break
            except (ValueError,OSError):pass
        return dict(files=files,catalog=meta["counts"])


def points(d,req):
    with closing(connect(d)) as db:
        stamp=str(catalog.location(d).stat().st_mtime_ns)
        if req["op"]=="point":
            if stamp!=req["stamp"]:raise ValueError("Inventory refreshed. Reopen All files.")
            row=db.execute("select path,kind from inventory where rowid=?",(int(req["row"]),)).fetchone()
            if not row:raise ValueError("File no longer listed")
            checked(d,row[0])
            return dict(name=row[0],kind=row[1])
        total=sum(summary(db)["counts"].values())
        if total!=db.execute("select coalesce(max(rowid),0) from inventory").fetchone()[0]:
            raise ValueError("Refresh files to rebuild this graph.")
        links=[]
        # Keep line drawing bounded independently of the number of file nodes.
        for src,dest in d.db.execute("""select e.source,n.path from edges e join notes n on n.stem=e.target
            where e.source<>n.path and (select count(*) from notes m where m.stem=e.target)=1 limit 3000"""):
            pair=db.execute("select rowid-1 from inventory where path in (?,?)",(src,dest)).fetchall()
            if len(pair)==2:links.append([pair[0][0],pair[1][0]])
        return dict(count=total,stamp=stamp,links=links)
