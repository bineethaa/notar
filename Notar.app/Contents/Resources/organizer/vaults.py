"""Bind each desktop worker to one registered local folder."""

import hashlib
import json
import os
import re
import sys
import tempfile
import tomllib
from pathlib import Path

from . import actions, config, discover
from .journal import check


def _volume_uuid(root):
    """macOS st_dev is a mount number and can change after each boot."""
    if sys.platform != "darwin":
        return None
    import ctypes
    import struct
    import uuid

    # sys/attr.h: attrlist with ATTR_VOL_INFO | ATTR_VOL_UUID. The response
    # consists of a uint32 length followed by the volume's 16 UUID bytes.
    attr = struct.pack("=HH5I", 5, 0, 0, 0x80040000, 0, 0, 0)
    result = ctypes.create_string_buffer(20)
    read = ctypes.CDLL(None).getattrlist
    read.argtypes = [
        ctypes.c_char_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.c_ulong,
    ]
    if read(os.fsencode(root), attr, result, len(result), 0) != 0:
        return None
    size, raw = struct.unpack("=I16s", result.raw)
    return str(uuid.UUID(bytes=raw)) if size == 20 and any(raw) else None


def _bind_identity(root, record, *, opening):
    stat = root.stat()
    identity = {"path": str(root), "inode": stat.st_ino, "device": stat.st_dev}
    previous = json.loads(record.read_text()) if record.exists() else None
    if previous is None and not opening:
        raise ValueError("Open the vault from the vault picker first.")
    volume = _volume_uuid(root)
    if previous is not None:
        if previous.get("path") != str(root) or previous.get("inode") != stat.st_ino:
            raise ValueError(
                "The original vault folder was moved or replaced. Check its location."
            )
        if previous.get("volume_uuid"):
            if not volume or previous["volume_uuid"] != volume:
                raise ValueError(
                    "The vault's original volume is unavailable. Check the drive."
                )
            return
        if previous.get("device") != stat.st_dev:
            # A legacy record carries no permanent volume ID. Only allow a
            # first-time upgrade on the home volume, never a swapped drive.
            home = Path.home()
            if not (
                root.is_relative_to(home) and volume and volume == _volume_uuid(home)
            ):
                raise ValueError(
                    "Cannot confirm the original vault volume. Check the drive."
                )
        if not volume:
            return
    if volume:
        identity["volume_uuid"] = volume
    # Workers and MCP clients can open the same registration concurrently.
    # Publish only complete records. Never rewrite a human configuration file.
    with tempfile.NamedTemporaryFile(dir=record.parent, mode="w", delete=False) as out:
        temporary = Path(out.name)
        json.dump(identity, out)
    try:
        os.replace(temporary, record)
    finally:
        temporary.unlink(missing_ok=True)


def bind(req):
    base = config.config_dir() / "vaults"
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    legacy = config.load() if config.config_path().exists() else {}
    suggested = Path(
        legacy.get("destinations", {}).get("vault_root", "~/brain")
    ).expanduser()
    if req["op"] == "vaults":
        paths = [json.loads(f.read_text())["path"] for f in base.glob("*/root.json")]
        if suggested.is_dir() and str(suggested) not in paths:
            paths.insert(0, str(suggested))
        project = Path(__file__).resolve().parents[4] / "Vesper Vault"
        if project.is_dir() and not project.is_symlink() and not os.environ.get("ORGANIZER_CONFIG"):
            if str(project) not in paths:
                paths.append(str(project))
            return {"vaults":paths,"projectVault":str(project)}
        return {"vaults": paths}
    key = req.get("vaultID", "")
    opening = req["op"] in ("open_vault", "create_vault")
    if opening:
        root = Path(req["path"])
        key = hashlib.sha256(os.fsencode(root)).hexdigest()[:24]
    else:
        if not re.fullmatch("[0-9a-f]{24}", key):
            raise ValueError("Open a vault first")
        root = Path(json.loads((base / key / "root.json").read_text())["path"])
    home = Path.home()
    zones = list(legacy.get("protected_paths", {}).get("paths", []))
    zones += [str(home / "Library"), "/System", "/Library", "/Applications"]
    check(root, discover.resolve_protected(zones))
    if home.is_relative_to(root) or any(
        x.startswith(".") or x in {"09 Private", "99 Archive"} for x in root.parts
    ):
        raise ValueError("Choose a dedicated, visible vault folder")
    folder = base / key
    if opening:
        for f in base.glob("*/root.json"):
            other = Path(json.loads(f.read_text())["path"])
            if root != other and (
                root.is_relative_to(other) or other.is_relative_to(root)
            ):
                raise ValueError("Choose a folder outside other vaults")
    if req["op"] == "create_vault":
        root.mkdir(mode=0o700)
    if not root.is_dir():
        raise ValueError("Vault unavailable. Check the folder or connect its drive.")
    if opening:
        folder.mkdir(mode=0o700, exist_ok=True)
    _bind_identity(root, folder / "root.json", opening=opening)
    if opening:
        return {"opened": key}
    settings = tomllib.loads(config.default_template(Path("/VAULT")))
    settings["generic_vault"] = root != suggested
    settings["sources"] = {}
    settings["destinations"] = {
        "vault_root": str(root),
        "files_root": str(root / "Files"),
    }
    for cat in settings["categories"].values():
        cat["folder"] = cat["folder"].replace("/VAULT", str(root))
    settings["protected_paths"] = {"paths": zones}
    os.environ["ORGANIZER_VAULT_KEY"] = key
    config.desktop_settings = settings
    os.environ["ORGANIZER_CONFIG"] = str(folder / "organizer.toml")
    actions.HOME_RUNS = folder / "runs"
    actions.HOME_PLANS = folder / "plans"
    actions.LOCK_PATH = actions.HOME_RUNS / "lock"
