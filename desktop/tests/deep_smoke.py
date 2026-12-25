"""Scratch-only integration for recursive Library and reversible whole-vault review."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

home = Path(tempfile.mkdtemp()).resolve()
os.environ.update(HOME=str(home), ORGANIZER_CONFIG=str(home / "organizer.toml"))
sys.path.insert(
    0,
    str(Path(sys.argv[1]).resolve() / "Contents/Resources")
    if len(sys.argv) > 1
    else "src",
)
from organizer import desktop, connections, deep

vault = home / "Lab"
vault.mkdir()
(home / "organizer.toml").write_text(f'[destinations]\nvault_root="{vault}"\n')


def put(path, txt):
    p = vault / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(txt)
    return p


def tree():
    return {
        str(p.relative_to(vault)): p.read_bytes() if p.is_file() else None
        for p in vault.rglob("*")
        if not p.is_symlink()
    }


def run(op, **kw):
    return desktop.main(dict(op=op, **kw))


def undo(r):
    run("undo", id=r["runs"][0]["id"])


def rows(r):
    return {item["path"]: item for item in r["deep"]["rows"]}


def apply(r, name, **kw):
    return run("deep_apply", tokens=[rows(r)[name]["token"]], **kw)


def fails(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Unexpected success")


for i in range(105):
    (vault / f"folder{i}").mkdir()
    put(f"folder{i}/file.bin", "data")
put("09 Private/Secret.md", "classified")
put("99 Archive/Old.md", "classified")
put(".hidden/Hidden.md", "classified")
(vault / "escape").symlink_to(home)
put("Research/Home.md", "Read [[Linked]]")
put("Research/Linked.md", "Robotics and servo motor")
put("Research/Sort.md", "Robotics and servo motor")
put(
    "Research/Mixed.md",
    "---\nowner: me\n---\n# Alpha\nPersonal branding and creator identity\n\n# Beta\nRobotics and servo motor\n",
)
put("Research/Doc.txt", "personal branding")
put("Research/Stale.md", "servo motor")
put("Research/Unknown.md", "a new idea")
put("05 Knowledge/Engineering/Robotics/Sort.md", "collision")
if len(sys.argv) > 2:
    shutil.copyfile(sys.argv[2], vault / "Research/Diagram.png")
    put(
        "Research/Photo.md",
        "# Sketch\nA personal branding sketch\n\n# Arm\nRobotics and servo motor\n\n![](Diagram.png)\n",
    )
listing = run("library")["listing"]
assert (
    listing["total"] >= 113
    and len(listing["items"]) == 100
    and len(listing["folders"]) > 100
)
assert run("library", offset=100)["listing"]["items"]
assert run("library", filter="research/Sort")["listing"]["total"] == 1
assert run("library", type="Notes")["listing"]["total"] == 7 + (len(sys.argv) > 2)
before = tree()
r = run("deep_scan")
assert tree() == before
assert rows(r)["Research/Linked.md"]["linked"]
assert len(rows(r)["Research/Mixed.md"]["sections"]) == 2
assert rows(r)["Research/Sort.md"]["state"] == "ready"
if len(sys.argv) > 2:
    assert rows(r)["Research/Photo.md"]["images"] == 1
    assert run("inspect_file", path="Research/Diagram.png")["asset"]["jpeg"].startswith(
        "/9j/"
    )
    shot = apply(r, "Research/Photo.md")
    assert (
        next(vault.rglob("Assets/Diagram.png")).read_bytes()
        == Path(sys.argv[2]).read_bytes()
    )
    assert (
        "![[05 Knowledge/Engineering/Robotics/Assets/Diagram.png]]"
        in next(vault.rglob("Arm.md")).read_text()
    )
    arm = next(vault.rglob("Arm.md"))
    assert run("read", path=str(arm.relative_to(vault)))["note"]["inline"][0][
        "src"
    ].startswith("data:image/png;base64,")
    undo(shot)
    assert tree() == before
    assert rows(r)["Research/Diagram.png"]["pages"] == 1
    assert rows(r)["Research/Diagram.png"]["linked"]
    assert len(rows(r)["Research/Diagram.png"]["sections"]) == 2
for name in ("Sort", "Linked", "Mixed"):
    result = apply(r, f"Research/{name}.md")
    if name == "Sort":
        moved = next(vault.rglob("Sort (2).md"))
        assert "#tech/robotics" in moved.read_text()
        assert not (vault / "Research/Sort.md").exists()
    if name == "Linked":
        assert (vault / "Research/Linked.md").exists()
        assert (
            "[[Research/Linked.md]]" in next(vault.rglob("*reference.md")).read_text()
        )
    if name == "Mixed":
        assert (vault / "Research/Mixed.md").exists()
        assert all(
            "[[Research/Mixed.md]]" in next(vault.rglob(x + ".md")).read_text()
            for x in ("Alpha", "Beta")
        )
    undo(result)
    assert tree() == before, name
put("Research/Stale.md", "edited after scan")
fails(lambda: apply(r, "Research/Stale.md"))
fails(lambda: run("deep_scan", ai=True))
d = desktop.Desk()
d.save(
    "connection", dict(name="OpenAI", model="fake", base="https://api.openai.com/v1")
)
d.db.commit()
d.db.close()
long = put(
    "AI/Long.md",
    "contact hello@example.com\n\n"
    + " ".join(f"token{i}" for i in range(8000))
    + "\n\nEndMarker",
)
calls = []


def fake(self, system, text, jpeg=None):
    calls.append((text, jpeg))
    return json.dumps(
        dict(
            category="Design",
            title="A design",
            tags=["topic/design", "bad value"],
            sections=[],
        )
    )


with patch.object(connections.Connection, "send", fake):
    result = run("deep_scan", folder="AI", ai=True, consent=True)
    assert len(calls) > 4 and any("EndMarker" in text for text, _ in calls)
    assert not any("hello@example.com" in text for text, _ in calls)
    assert rows(result)["AI/Long.md"]["cat"] == "Design"
    assert "AI/Long.md" in run("search", query="EndMarker")["matches"]
    if len(sys.argv) > 2:
        run("deep_scan", folder="Research", ai=True, consent=True)
        assert any(jpeg and jpeg.startswith("/9j/") for _, jpeg in calls)
print(
    "PASS recursive files, protected paths, stale approval, links, splits, collisions, undo, full text, provider fixtures"
)

# Exercise the daily switch with one eligible future file, then undo and ensure
# it cannot be re-filed on the next timer.
import time

run("deep_daily", on=True)
threshold = time.time() - 500
run("deep_auto", on=True)
desk = desktop.Desk()
desk.save("deep_since", threshold)
desk.db.commit()
desk.db.close()
new = put("New/Robot.md", "I am learning robotics with a servo motor.")
os.utime(new, (threshold + 100, threshold + 100))
saved = tree()
run("daily", on=True)
daily = run("tick")
assert not new.exists()
assert (vault / "05 Knowledge/Engineering/Robotics/Robot.md").exists()
assert (vault / "Research/Linked.md").exists()
undo(daily)
assert tree() == saved
assert not run("deep_queue")["deep"]["automatic"]
print("PASS opt-in daily filing and undo pause")
