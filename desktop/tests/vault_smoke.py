"""Exercise the signed desktop worker with a disposable home."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

res = Path(sys.argv[1]).resolve() / "Contents/Resources"
home = Path(tempfile.mkdtemp()).resolve()
env = dict(
    os.environ,
    HOME=str(home),
    ORGANIZER_CONFIG=str(home / "config" / "organizer.toml"),
    PYTHONPATH=str(res),
)


def request(op, key="", **kwargs):
    result = json.loads(
        subprocess.check_output(
            [res / "runtime/bin/python3", "-B", "-m", "organizer.desktop"],
            input=json.dumps(dict(op=op, vaultID=key, **kwargs)).encode(),
            env=env,
            cwd=res,
        ).splitlines()[-1]
    )
    return result


def run(op, key="", **kwargs):
    result = request(op, key, **kwargs)
    assert "error" not in result, result.get("error")
    return result


assert run("vaults")["vaults"] == []
a, b = [
    run("create_vault", path=str(home / name))["opened"]
    for name in ("Library A", "Library B")
]
assert run("browse", a)["listing"]["total"] == 0
run("save", a, path="Design/Palette.md", text="# Palette\n\n#color", sha="")
run("save", a, path="Index.md", text="[[Palette]]", sha="")
# Simulate a legacy registration made before a reboot changed the mount number.
record = home / "config" / "vaults" / a / "root.json"
registered = json.loads(record.read_text())
assert registered.get("volume_uuid")
legacy = {k: registered[k] for k in ("path", "inode", "device")}
legacy["device"] += 1
record.write_text(json.dumps(legacy))
assert run("open_vault", path=str(home / "Library A"))["opened"] == a
upgraded = json.loads(record.read_text())
assert upgraded["volume_uuid"] == registered["volume_uuid"]
assert run("read", a, path="Index.md")["note"]["text"] == "[[Palette]]"
# A stable UUID survives another remount, but a replacement directory
# or another drive with the same inode must still be rejected.
record.write_text(json.dumps(dict(upgraded, device=legacy["device"] + 1)))
assert run("status", a)["runs"]
for changed in (
    dict(upgraded, volume_uuid="different"),
    dict(upgraded, inode=upgraded["inode"] + 1),
):
    record.write_text(json.dumps(changed))
    assert "error" in request("open_vault", path=str(home / "Library A"))
    assert "error" in request("status", a)
    assert json.loads(record.read_text()) == changed
record.write_text(json.dumps(upgraded))
print("Legacy mount migration, index preservation and replacement checks passed")
assert run("tags", a)["tags"] == [{"name": "color", "count": 1}]
assert run("search", a, query="#color")["matches"] == ["Design/Palette.md"]
assert len(run("network", a)["network"]["edges"]) >= 2
assert not run("network", b)["network"]["nodes"]
assert not run("status", b)["runs"]
run("share", a, folder="Design")
packet = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {"name": "read_note", "arguments": {"path": "Palette.md"}},
}
assert b"#color" in subprocess.check_output(
    [res / "organizer-mcp", "--vault", a], input=json.dumps(packet).encode(), env=env
)
r = run("capture", b, text="A fresh idea")
run("undo", b, id=r["runs"][0]["id"])
assert not (home / "Library B" / r["note"]["path"]).exists()
print("Scoped vaults, graph, MCP, capture and undo passed", home)

# The picker must show indexed descendants before an expensive full walk.
first = run("library", a, background=True)["listing"]
assert first["partial"] and first["refresh"]
assert "Design/Palette.md" in {item["name"] for item in first["items"]}
root = home / "Library A"
(root / "09 Private").mkdir()
(root / "09 Private" / "hidden.md").write_text("skip")
(root / "shortcut").symlink_to(home / "Library B")
for number in range(115):
    (root / "Design" / f"Sketch {number}.png").write_bytes(b"test")
subprocess.run(
    [res / "runtime/bin/python3", "-B", "-m", "organizer.catalog", a],
    env=env,
    cwd=res,
    check=True,
)
after = run("library", a, background=True)["listing"]
assert not after["partial"] and after["counts"] == {"Images": 115, "Notes": 2}
assert after["folders"] == [{"name": "Design", "dir": True, "count": 116}]
images = run("library", a, background=True, folder="Design", type="Images", offset=100)[
    "listing"
]
assert images["total"] == 115 and len(images["items"]) == 15
assert run("library", a, background=True, filter="pALEtte")["listing"]["total"] == 1
assert not run("library", b, background=True)["listing"]["items"]
print("Indexed opening, background enumeration, exclusions and cached paging passed")
