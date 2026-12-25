"""Offline coverage of the desktop graph, paging and resumable search."""

import os
import sys
import tempfile
from pathlib import Path

home = Path(tempfile.mkdtemp()).resolve()
os.environ.update(HOME=str(home), ORGANIZER_CONFIG=str(home / "organizer.toml"))
sys.path.insert(
    0,
    str(Path(sys.argv[1]).resolve() / "Contents/Resources")
    if len(sys.argv) > 1
    else "src",
)
from organizer import atlas, catalog, desktop, full_index, workspace

v = home / "Test"
v.mkdir()
(home / "organizer.toml").write_text(f'[destinations]\nvault_root="{v}"\n')
d = desktop.Desk()
for i in range(250):
    (v / f"Memo {i}.md").write_text(f"[[Memo {(i + 1) % 250}]] #team{i % 10}")
(v / "09 Private").mkdir()
(v / "09 Private" / "Secret.md").write_text("#private")
(v / "picture.png").write_bytes(b"test")
(v / "Memo 1.md").write_text("[[Memo 2]] #team1 ![[picture.png]]")
catalog.build(d)
assert atlas.overview(d, {})["total"] == 250
full_index.run(d, print)
g = atlas.overview(d, {})
assert g["indexed"] == 250 and len(g["nodes"]) == 261 and len(g["edges"]) == 501, g[
    "indexed"
]
assert len(atlas.overview(d, {"tags": False, "attachments": False})["nodes"]) == 250
before = d.db.total_changes
full_index.run(d, print)
assert d.db.total_changes == before
(v / "Memo 2.md").write_text("#newest")
full_index.run(d, print)
assert workspace.search(d, "#newest") == ["Memo 2.md"]
(v / "Projects").mkdir()
(v / "Projects/package.json").write_text("{}")
for i in range(930):
    (v / f"Projects/A{i}.md").write_text("nested")
catalog.build(d)
g = atlas.overview(d, {})
assert g["total"] == 1180 and any(
    n["kind"] == "folder" and n["count"] == 930 for n in g["nodes"]
)
assert len(atlas.overview(d, {"branch": "Projects", "start": 900})["nodes"]) == 30
print("PASS", home)

from unittest.mock import patch

(v / "Memo 3.md").write_text("[[Missing note]]")
full_index.run(d, print)
g = atlas.overview(d, {"unresolved": True})
assert g["missing"] == 1
assert any(n["kind"] == "missing" for n in g["nodes"])
assert all(n.get("modified") for n in g["nodes"] if n["kind"] in {"note", "folder"})
d.save("connection", {"name": "TEST"})
with patch("organizer.connections.Connection") as model:
    model.return_value.send.return_value = '[[0,1,"same topic"],[0,99,"bad"]]'
    req = {
        "op": "suggest_links",
        "paths": ["Memo 1.md", "Memo 2.md", "09 Private/Secret.md"],
        "consent": True,
    }
    desktop.perform(d, req)
    assert len(d.extra["suggestions"]) == 1
    desktop.perform(d, req)
    assert model.return_value.send.call_count == 1
    desktop.perform(d, {"op": "tree", "path": "Projects"})
    assert d.extra["tree"]["more"]
print("PASS graph timeline, unresolved links, bounded model output, cache and tree")

import base64
import gzip
from array import array
import json


def unpack(g, key):
    return gzip.decompress(base64.b64decode(g[key]))


d.db.commit()
(v / "Projects/A929.md").write_text("[[A0]] [[Memo 1]] #extra")
(v / "Projects/A0.md").write_text(" ".join(f"#group{i}" for i in range(50)))
(v / "Projects/A1.md").write_text(" ".join(f"#another{i}" for i in range(50)))
full_index.run(d, print)
g = atlas.overview(d, {"individual": True, "unresolved": True})
names = json.loads(unpack(g, "names"))
links = array("I", unpack(g, "pairs"))
edges = {(names[a], names[b]) for a, b in zip(links[::2], links[1::2])}
assert len(names) == g["nodeCount"] == len(unpack(g, "kinds"))
assert len(links) == 2 * g["linkCount"]
assert sum(k == 0 for k in unpack(g, "kinds")) == 1180
assert ("Projects/A929.md", "Projects/A0.md") in edges
assert ("Projects/A929.md", "Memo 1.md") in edges
assert ("Memo 1.md", "picture.png") in edges
assert ("Memo 3.md", "\0missing/missing note") in edges
assert sum(k == 2 for k in unpack(g, "kinds")) > 100
assert "09 Private/Secret.md" not in names
print("PASS individual files, links across pages and folders, uncapped tag display")

# Once the cached root listing ages, keep it usable while requesting discovery.
cache = catalog.location(d)
assert not catalog.listing(d, {})["refresh"]
os.utime(cache, (1, 1))
assert catalog.listing(d, {})["refresh"]
assert not catalog.listing(d, {"folder": "Projects"})["refresh"]
# Simulate a concurrent edit between reading a note and committing a batch.
target = v / "Memo 1.md"
target.write_text("firstrevision")
original = workspace.safe
visits = 0


def changed(desk, rel, *args):
    global visits
    if rel == target.name:
        visits += 1
        if visits == 2:
            target.write_text("secondrevision with a different size")
    return original(desk, rel, *args)


with patch("organizer.workspace.safe", changed):
    full_index.run(d, print)
assert not workspace.search(d, "firstrevision")
full_index.run(d, print)
assert workspace.search(d, "secondrevision") == [target.name]
print("PASS stale catalog refresh and concurrent edit recovery")
