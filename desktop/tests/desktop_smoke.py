"""Integration check for the installed Mac app. Runs only inside a disposable HOME."""

import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

bundle = Path(sys.argv[1]).expanduser().absolute() / "Contents"
python = plistlib.loads((bundle / "Info.plist").read_bytes())["OrganizerPython"]
python = str(bundle / "Resources" / python)
root = Path(tempfile.mkdtemp()).resolve()
vault = root / "vault"
src = root / "incoming"
private = src / "protected"
target = vault / "Files/Finance"
for folder in (private, target, vault / "01 Inbox", vault / ".obsidian"):
    folder.mkdir(parents=True)
cfg = root / "test.toml"
cfg.write_text(f"""
[sources]
incoming={{path="{src}",recursive=true}}
[destinations]
vault_root="{vault}"
files_root="{vault}/Files"
[protected_paths]
paths=["{private}"]
[categories.finance]
folder="{target}"
match_keywords=["opening balance","bank statement"]
tags=["finance"]
""")
env = dict(
    os.environ,
    HOME=str(root),
    ORGANIZER_CONFIG=str(cfg),
    PYTHONPATH=str(bundle / "Resources"),
)


def invoke(op, **args):
    run = subprocess.run(
        [python, "-B", "-m", "organizer.desktop"],
        input=json.dumps(dict(op=op, **args)),
        env=env,
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    )
    result = json.loads(run.stdout.splitlines()[-1])
    print(op, result.get("counts"), result.get("message"), flush=True)
    if result.get("error"):
        raise AssertionError(result["error"])
    return result


def undo(d):
    return invoke("undo", id=d["runs"][0]["id"])


def put(p, text):
    p.write_text(text)
    os.utime(p, (time.time() - 180,) * 2)


def tree():
    return {
        str(p): p.read_bytes() if p.is_file() else None
        for folder in (src, vault)
        for p in folder.rglob("*")
    }


put(private / "secret.md", "personal branding")
put(src / "incoming.md", "personal branding and creator identity")
put(src / "multi.md", "# One\nPersonal branding\n# Two\nRobotics and servo motor")
put(src / "unrecognized.md", "unknown material")
put(src / "a.txt", "bank statement")
put(src / "b.txt", "bank statement")
put(src / "report.txt", "opening balance")
put(target / "report.txt", "other")
put(vault / "Home.md", "[[old/Intro|My intro]]")
put(vault / "Intro.md", "personal brand and storytelling")
put(vault / ".obsidian/graph.json", '{"colorGroups":[]}')
if len(sys.argv) > 2:
    shutil.copyfile(sys.argv[2], src / "shot.png")
    os.utime(src / "shot.png", (time.time() - 180,) * 2)
before = tree()
d = invoke("scan")
assert tree() == before
print([(r["path"].split("/")[-1], r["state"], r["detail"]) for r in d["rows"]])
assert d["counts"]["ready"] == 2 and d["counts"]["duplicate"] == 2
assert d["counts"]["split"] == 1 + (len(sys.argv) > 2)
assert invoke("scan")["last"]["changed"] == 0
d = invoke("apply")
assert (target / "report (2).txt").read_text() == "opening balance"
assert "#brand/personal" in next(vault.rglob("incoming.md")).read_text()
undo(d)
assert tree() == before
for r in d["rows"]:
    if r["state"] == "split":
        d2 = invoke("file", path=r["path"], cat=r["cat"])
        assert len(list(vault.rglob("*.md"))) == 4 and Path(r["path"]).exists()
        assert any("tech/robotics" in p.read_text() for p in vault.rglob("*.md"))
        undo(d2)
        assert tree() == before
d = invoke("index")
assert d["graph"]["total"] == 1 and len(d["graph"]["brand"]) == 1
undo(invoke("repair", **d["graph"]["samples"][0]))
assert tree() == before
invoke("index")
undo(invoke("brand"))
undo(invoke("colors"))
assert tree() == before
invoke("split_auto", on=True)
invoke("daily", on=True)
d = invoke("tick")
assert d["counts"].get("kept") == 1 + (len(sys.argv) > 2), d
assert d["due"] > time.time() and not (src / "incoming.md").exists()
undo(d)
invoke("daily", on=False)
assert invoke("scan")["counts"]["split"] == 1 + (len(sys.argv) > 2)
assert tree() == before
print("PASS", root)
