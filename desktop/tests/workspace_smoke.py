"""Offline integration tests. Use a disposable HOME and an installed bundle."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

bundle = Path(sys.argv[1]).resolve() / "Contents/Resources"
root = Path(tempfile.mkdtemp()).resolve()
os.environ["HOME"] = str(root)
os.environ["ORGANIZER_CONFIG"] = str(root / "test.toml")
sys.path.insert(0, str(bundle))
from organizer import desktop, connections

vault = root / "vault"
shared = vault / "Team"
peer = root / "peer"
for folder in (shared, peer, vault / "09 Private", vault / "Other"):
    folder.mkdir(parents=True)
(root / "test.toml").write_text(
    f'[destinations]\nvault_root="{vault}"\nfiles_root="{vault}/Files"\n[protected_paths]\npaths=["{vault}/Hidden"]\n'
)
(shared / "Home.md").write_text("See [[Intro]] and #robotics")
(shared / "Intro.md").write_text("Robotics design #robotics")
(vault / "Other/Outside.md").write_text("Robotics")
(vault / "09 Private/Hidden.md").write_text("secret")
(shared / "shortcut").symlink_to(vault / "09 Private")


def run(op, **kwargs):
    return desktop.main({"op": op, **kwargs})


def fails(op, **kwargs):
    try:
        run(op, **kwargs)
    except (ValueError, OSError):
        return
    raise AssertionError(op)


def undo(d):
    run("undo", id=d["runs"][0]["id"])


def mcp(name, **kwargs):
    message = {
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": kwargs},
    }
    process = subprocess.run(
        [str(bundle / "runtime/bin/python3"), "-B", "-m", "organizer.agent_server"], cwd=bundle,
        input=json.dumps(message) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(process.stdout)["result"]


print("Scratch", root, flush=True)
run("index")
assert len(run("search", query="robotics")["matches"]) == 3
assert run("read", path="Team/Home.md")["note"]["links"][0]["path"] == "Team/Intro.md"
original = run("read", path="Team/Intro.md")["note"]
assert original["back"] == ["Team/Home.md"]
for path in (
    "../test.md",
    "09 Private/Hidden.md",
    "Team/shortcut/Hidden.md",
    "/etc/hosts",
    "Hidden/Test.md",
    ".obsidian/secret.md",
):
    fails("read", path=path)
    fails("save", path=path, text="no")
d = run("save", path="Team/Intro.md", text="updated", sha=original["sha"])
fails("save", path="Team/Intro.md", text="stale", sha=original["sha"])
undo(d)
assert (shared / "Intro.md").read_text() == original["text"]
assert mcp("search_notes", query="robotics")["isError"]
run("share", folder="Team")
assert mcp("read_note", path="../Other/Outside.md")["isError"]
assert mcp("read_note", path="shortcut/Hidden.md")["isError"]
assert "Outside" not in str(mcp("search_notes", query="robotics"))
assert "Intro" in str(mcp("list_notes", folder=""))
assert "Queued" in str(mcp("propose_note", path="Idea.md", text="new idea"))
assert not (shared / "Idea.md").exists()
undo(run("accept", id=run("status")["drafts"][0]["id"]))
assert not (shared / "Idea.md").exists()
print("Editor / graph / MCP passed", flush=True)
pair = {"folder": "Team", "peer": str(peer)}
(peer / "New.md").write_text("new")
preview = run("preview_sync", **pair)["preview"]
assert preview["total"] == 3 and not (peer / "Home.md").exists()
(peer / "New.md").write_text("new version")
fails("sync", token=preview["token"], **pair)


def sync():
    return run("sync", token=run("preview_sync", **pair)["preview"]["token"], **pair)


d = sync()
assert (shared / "New.md").read_text() == "new version"
assert (peer / "Home.md").is_file()
undo(d)
assert not (shared / "New.md").exists() and not (peer / "Home.md").exists()
sync()
(shared / "Home.md").write_text("left")
(peer / "Home.md").write_text("right")
(peer / "Intro.md").write_text("peer changed")
assert run("preview_sync", **pair)["preview"]["conflicts"] == 1
d = sync()
assert (shared / "Intro.md").read_text() == "peer changed" and (
    shared / "Home.md"
).read_text() == "left"
assert (peer / "Home.md").read_text() == "right"
undo(d)
assert (shared / "Intro.md").read_text() == original["text"]
print("Sync passed", flush=True)
fails("provider", name="Custom", base="http://example.com", model="x")


class Response:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, *args):
        return json.dumps(
            {
                "choices": [{"message": {"content": "OK"}}],
                "content": [{"type": "text", "text": "OK"}],
            }
        ).encode()


class Transport:
    def open(self, request, timeout):
        assert b"example.org" not in request.data
        assert request.full_url.endswith(("/messages", "/chat/completions"))
        return Response()


with (
    patch.object(connections, "keychain", return_value="fake-key"),
    patch("urllib.request.build_opener", return_value=Transport()),
):
    for name in ("NVIDIA", "Claude", "OpenAI", "Ollama", "Custom"):
        d = run(
            "provider",
            name=name,
            model="demo",
            secret="fake-key",
            base="https://example.com/v1",
        )
        assert "fake-key" not in json.dumps(d)
        assert "Connected" in run("test")["message"]
        assert (
            run("ask", question="summary", text="User foo@example.org")["answer"]
            == "OK"
        )
        run("disconnect")
assert b"fake-key" not in (root / "desktop.sqlite").read_bytes()
print("PASS")


# Exercise subscription routing without calling a real model or reading credentials.
def mock_cli(cmd, **opts):
    if cmd[1:] == ["login", "status"]:
        return subprocess.CompletedProcess(cmd, 0, b"Logged in using ChatGPT", b"")
    assert "read-only" in cmd and "--ephemeral" in cmd
    assert b"example.org" not in opts["input"]
    Path(cmd[cmd.index("-o") + 1]).write_text("summary from Codex")
    return subprocess.CompletedProcess(cmd, 0, b"", b"")


with (
    patch.object(connections, "codex_path", return_value="/tmp/fixture-bin/codex"),
    patch.object(subprocess, "run", side_effect=mock_cli),
):
    run("provider", name=connections.CODEX, model="")
    assert (
        run("ask", question="Summarize", text="foo@example.org")["answer"]
        == "summary from Codex"
    )
    run("disconnect")
print("Subscription routing passed")
