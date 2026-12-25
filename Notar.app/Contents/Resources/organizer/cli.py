"""Organizer CLI — Phase 0 surface: config, tags, skill, doctor.

Phase 1+ will add: scan, organize, apply, review, undo, status, find.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.table import Table

from . import __version__
from . import actions as actionsmod
from . import config as cfg
from . import discover as discover_mod
from . import doctor as doctormod
from . import finder_tags
from . import pipeline as pipelinemod
from . import skill as skillmod
from .ui import FAIL, INFO, OK, WARN, console

DEFAULT_SCAN_ROOTS = ("~/Downloads", "~/Desktop", "~/Documents")

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Content-aware file & note organizer.",
)
config_app = typer.Typer(no_args_is_help=True, help="Manage organizer.toml.")
tags_app = typer.Typer(no_args_is_help=True, help="macOS Finder tag vocabulary.")
skill_app = typer.Typer(no_args_is_help=True, help="Portable agent skill.")
app.add_typer(config_app, name="config")
app.add_typer(tags_app, name="tags")
app.add_typer(skill_app, name="skill")


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"organizer {__version__}")
        raise typer.Exit()


@app.callback()
def _root(
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True
    )
) -> None:
    """Organizer — content-aware file & note organizer."""


# --- config ---------------------------------------------------------------


@config_app.command("init")
def config_init() -> None:
    """Scaffold the config file, seeded from what we can detect."""
    path = cfg.config_path()
    if path.exists():
        console.print(f"[yellow]Config already exists:[/yellow] {path}")
        console.print("Edit it directly; nothing was changed.")
        raise typer.Exit()
    vault = cfg.probe_vault()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(cfg.default_template(vault), encoding="utf-8")
    console.print(f"{OK} Created [bold]{path}[/bold]")
    if vault:
        console.print(f"  Detected vault: [bold]{vault}[/bold]")
    else:
        console.print(
            f"  {WARN} No vault found automatically — set "
            "[bold][destinations].vault_root[/bold] to your brain/Obsidian folder."
        )
    console.print("Next: [bold]organizer tags import[/bold]")


@config_app.command("path")
def config_path_cmd() -> None:
    """Print the config file location."""
    console.print(cfg.config_path())


@config_app.command("show")
def config_show() -> None:
    """Print the current config."""
    from rich.syntax import Syntax

    path = cfg.config_path()
    if not path.exists():
        console.print(f"{FAIL} No config yet — run [bold]organizer config init[/bold].")
        raise typer.Exit(1)
    console.print(Syntax(path.read_text(), "toml", theme="ansi_dark"))


# --- tags -----------------------------------------------------------------


def _scan_roots(extra: Optional[list[Path]]) -> list[Path]:
    roots: list[Path] = []
    try:
        data = cfg.load()
        for spec in (data.get("sources") or {}).values():
            roots.append(Path(str(spec.get("path", ""))).expanduser())
    except FileNotFoundError:
        pass
    roots.extend(Path(d).expanduser() for d in DEFAULT_SCAN_ROOTS)
    if extra:
        roots.extend(p.expanduser() for p in extra)
    unique: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        if root not in seen:
            seen.add(root)
            unique.append(root)
    return unique


@tags_app.command("import")
def tags_import(
    dirs: Optional[list[Path]] = typer.Option(None, "--dir", help="Extra folders to scan."),
    limit: int = typer.Option(1200, help="Max files scanned per folder."),
) -> None:
    """Import existing Finder tags into the vocabulary (idempotent)."""
    roots = _scan_roots(dirs)
    with console.status("Scanning for Finder tags…"):
        counts = finder_tags.collect_tag_counts(roots, max_files_per_root=limit)
    if not counts:
        console.print(
            f"{WARN} No existing Finder tags found — your vocabulary starts empty. "
            "New tags will be created through review decisions."
        )
        return
    existing = cfg.load_vocabulary()
    merged = {tag: max(existing.get(tag, 0), count) for tag, count in counts.items()}
    merged.update(existing)  # keep historical counts that today's scan missed
    path = cfg.save_vocabulary(merged)
    total_marks = sum(counts.values())
    console.print(
        f"{OK} Imported [bold]{len(counts)}[/bold] distinct tags "
        f"({total_marks} file-marks) from {len(roots)} folders."
    )
    table = Table(title="Top tags")
    table.add_column("tag", style="bold")
    table.add_column("files", justify="right")
    for tag, count in counts.most_common(15):
        table.add_row(tag, str(count))
    console.print(table)
    console.print(f"Vocabulary saved to {path}")


@tags_app.command("list")
def tags_list() -> None:
    """Show the tag taxonomy (and Finder-tag usage counts if imported)."""
    from . import taxonomy as taxmod

    tax = taxmod.load()
    if not tax["tags"]:
        console.print(f"{INFO} Taxonomy is empty — run [bold]organizer tags seed[/bold].")
    else:
        table = Table(title=f"Tag taxonomy ({len(tax['tags'])} tags)")
        table.add_column("tag", style="bold")
        table.add_column("parent")
        table.add_column("description", overflow="fold")
        for tag in tax["tags"]:
            table.add_row(tag["name"], tag.get("parent") or "—", tag.get("description", ""))
        console.print(table)
    vocab = cfg.load_vocabulary()
    if vocab:
        usage = Table(title=f"Finder-tag usage ({len(vocab)} existing tags)")
        usage.add_column("tag", style="bold")
        usage.add_column("files", justify="right")
        for tag, count in list(vocab.items())[:15]:
            usage.add_row(tag, str(count))
        console.print(usage)


@tags_app.command("seed")
def tags_seed() -> None:
    """Install the built-in starter taxonomy (existing tags are kept)."""
    from . import taxonomy as taxmod

    added, _skipped = taxmod.seed()
    if added:
        console.print(f"{OK} Seeded {len(added)} tags: {', '.join(added)}")
    else:
        console.print(f"{INFO} Taxonomy already contains the full seed set.")
    console.print(f"Taxonomy file: {taxmod.taxonomy_path()}")


@tags_app.command("suggest")
def tags_suggest(
    source: Optional[list[Path]] = typer.Option(None, "--source", help="Folders to analyze (default: config sources)."),
    min_files: int = typer.Option(3, "--min-files", help="Term must appear in at least N files."),
    top: int = typer.Option(8, "--top", help="Max proposals to show."),
) -> None:
    """Propose new tags from what your files actually talk about."""
    from . import suggest as suggestmod
    from .ui import console as _c

    roots = _scan_roots(source)
    proposals, scanned = suggestmod.suggest(roots, min_files=min_files, top=top)
    if not proposals:
        _c.print(f"{INFO} No new tag candidates found in {scanned} files.")
        return
    table = Table(title=f"Tag proposals ({scanned} files analyzed)")
    table.add_column("term", style="bold")
    table.add_column("in files", justify="right")
    table.add_column("seen in", overflow="fold")
    for s in proposals:
        table.add_row(s.term, str(s.files), ", ".join(s.examples))
    _c.print(table)
    _c.print(
        "Adopt one with: [bold]organizer tags adopt <Term> --parent <Bucket> "
        "--description '...' --keywords a,b,c[/bold]\n"
        "Nothing is created automatically — you decide."
    )


@tags_app.command("adopt")
def tags_adopt(
    name: str = typer.Argument(..., help="Tag name, e.g. Dev/Databases"),
    parent: Optional[str] = typer.Option(None, "--parent", help="Parent bucket, e.g. Dev"),
    description: str = typer.Option("", "--description", help="One-line description (helps AI tagging)."),
    aliases: str = typer.Option("", "--aliases", help="Comma-separated aliases."),
    keywords: str = typer.Option("", "--keywords", help="Comma-separated matching keywords."),
) -> None:
    """Add a human-approved tag to the taxonomy."""
    from . import taxonomy as taxmod

    try:
        entry = taxmod.adopt(
            name,
            parent=parent,
            description=description,
            aliases=[a.strip() for a in aliases.split(",") if a.strip()],
            keywords=[k.strip() for k in keywords.split(",") if k.strip()],
        )
    except ValueError as exc:
        console.print(f"{WARN} {exc}")
        raise typer.Exit(1)
    console.print(f"{OK} Adopted [bold]{entry['name']}[/bold] → {taxmod.taxonomy_path()}")


# --- skill ----------------------------------------------------------------


@skill_app.command("install")
def skill_install(
    target: Optional[str] = typer.Option(
        None, "--target", "-t", help=f"one of: {', '.join(skillmod.TARGETS)}"
    ),
    all_targets: bool = typer.Option(False, "--all", help="Install into every known agent tool."),
) -> None:
    """Symlink the skill into agent tools' skill folders."""
    if all_targets:
        names = list(skillmod.TARGETS)
    elif target:
        if target not in skillmod.TARGETS:
            console.print(
                f"{FAIL} Unknown target '{target}'. Options: {', '.join(skillmod.TARGETS)} (or --all)"
            )
            raise typer.Exit(1)
        names = [target]
    else:
        console.print("Specify [bold]--all[/bold] or [bold]--target <name>[/bold].")
        raise typer.Exit(1)
    marks = {
        "linked": OK,
        "relinked": OK,
        "already linked": OK,
        "skipped": WARN,
        "error": FAIL,
    }
    for name, dest, state, detail in skillmod.install(names):
        console.print(f"{marks.get(state, WARN)} {name:<9} → {dest}  [{state}] {detail}")


@skill_app.command("status")
def skill_status() -> None:
    """Show where the skill is (and isn't) linked."""
    marks = {"linked": OK, "exists": WARN, "missing": INFO, "error": FAIL}
    for name, dest, state, detail in skillmod.status():
        console.print(f"{marks.get(state, WARN)} {name:<9} {dest}  [{state}] {detail}")


# --- doctor ---------------------------------------------------------------


@app.command()
def doctor() -> None:
    """Check config, paths, tooling, vocabulary, and skill links."""
    raise typer.Exit(doctormod.run())


@app.command("agent-guide")
def agent_guide() -> None:
    """Print the agent runbook: what organizer is and how to use it safely."""
    from rich.markdown import Markdown

    skill_md = skillmod.source_dir() / "SKILL.md"
    if not skill_md.exists():
        console.print(
            f"{FAIL} Skill source not found at {skill_md} — "
            "set ORGANIZER_SKILL_DIR or reinstall from the repo."
        )
        raise typer.Exit(1)
    text = skill_md.read_text(encoding="utf-8")
    # Strip YAML frontmatter; the body is the runbook.
    if text.startswith("---"):
        _, _, body = text.partition("---\n")
        body = body.split("---", 1)[1].lstrip("\n")
        text = body
    console.print(Markdown(text))


review_app = typer.Typer(invoke_without_command=True, help="Unknown-item review queue.")
app.add_typer(review_app, name="review")


# --- status / find ------------------------------------------------------------


@app.command()
def status() -> None:
    """One-line health per source: pending, queue, last run."""
    from . import review as reviewmod

    table = Table(title="organizer status")
    table.add_column("source", style="bold")
    table.add_column("path", overflow="fold")
    table.add_column("queue", justify="right")
    try:
        data = cfg.load()
        sources = data.get("sources") or {}
    except FileNotFoundError:
        console.print(f"{FAIL} No config — run [bold]organizer config init[/bold].")
        raise typer.Exit(1)
    pending_count = len(reviewmod.pending())
    for name, spec in sources.items():
        path = Path(str(spec.get("path", ""))).expanduser()
        n_items = len(discover_mod.discover(path, recursive=bool(spec.get("recursive", True)))) if path.exists() else -1
        table.add_row(
            name, str(path) + ("  (missing)" if not path.exists() else ""),
            str(pending_count) if str(spec.get("mode", "")) == "notes" else "—",
        )
    console.print(table)
    runs = sorted((p for p in actionsmod.HOME_RUNS.glob("*/manifest.jsonl")), reverse=True)
    last = runs[0].parent.name if runs and not (runs[0].parent / ".undone").exists() else "none"
    plans = len(list(actionsmod.HOME_PLANS.glob("*.json")))
    from . import taxonomy as taxmod

    tax_n = len(taxmod.load()["tags"])
    console.print(
        f"  Last run: {last} · Saved plans: {plans} · Pending review: {pending_count} · "
        f"Taxonomy: {tax_n} tags"
    )


@app.command()
def find(
    name: Optional[str] = typer.Option(None, "--name", help="Filename substring."),
    category: Optional[str] = typer.Option(None, "--category", help="Category it was filed under."),
    tag: Optional[str] = typer.Option(None, "--tag", help="Finder tag on the file."),
) -> None:
    """Retrieve anything organizer filed (searches run manifests)."""
    import json as _json

    from . import finder_tags as ftmod

    if not (name or category or tag):
        console.print("Give [bold]--name[/bold], [bold]--category[/bold], or [bold]--tag[/bold].")
        raise typer.Exit(1)
    results: dict[str, dict] = {}
    for manifest in sorted(actionsmod.HOME_RUNS.glob("*/manifest.jsonl")):
        try:
            records = [_json.loads(l) for l in manifest.read_text().splitlines() if l.strip()]
        except (OSError, _json.JSONDecodeError):
            continue
        for record in records:
            if record.get("status") != "applied":
                continue
            if record.get("kind") == "move":
                results[record["dest"]] = {
                    "path": record["dest"],
                    "category": record.get("category", ""),
                    "tags": record.get("tags_added", []),
                    "run": manifest.parent.name,
                }
            elif record.get("kind") == "split":
                for created in record.get("created", []):
                    results[created["path"]] = {
                        "path": created["path"],
                        "category": "(split note)",
                        "tags": [],
                        "run": manifest.parent.name,
                    }
    matches = []
    for entry in results.values():
        path = Path(entry["path"])
        if name and name.lower() not in path.name.lower():
            continue
        if category and category.lower() not in str(entry["category"]).lower():
            continue
        if tag:
            file_tags = ftmod.read_tags(path) if path.exists() else []
            if tag.lower() not in [t.lower() for t in file_tags + entry["tags"]]:
                continue
        matches.append(entry)
    if not matches:
        console.print(f"{INFO} Nothing found.")
        return
    table = Table(title=f"Found {len(matches)}")
    table.add_column("file", style="bold", overflow="fold")
    table.add_column("category")
    table.add_column("run")
    for entry in matches[:30]:
        table.add_row(entry["path"], str(entry["category"]), entry["run"])
    console.print(table)


@app.command()
def enrich(
    limit: Optional[int] = typer.Option(None, "--limit", help="Enrich at most N notes (trial runs)."),
) -> None:
    """Tag every vault note inside (frontmatter) and outside (Finder tags).

    Reads contents, derives tags from the taxonomy, writes them into the
    note (Obsidian graph) and onto the file (Finder). Idempotent; every
    change is undoable. Triaged zones (junkyard, inbox, archive) excluded.
    """
    import time as _time

    from . import actions as am
    from . import enrich as enrichmod

    data = cfg.load()
    vault = Path(str((data.get("destinations") or {}).get("vault_root", ""))).expanduser()
    if not vault.is_dir():
        console.print(f"{FAIL} No vault at {vault} — set [destinations].vault_root.")
        raise typer.Exit(1)
    from . import taxonomy as taxmod

    if not taxmod.load()["tags"]:
        console.print(f"{FAIL} Taxonomy is empty — run [bold]organizer tags seed[/bold] first.")
        raise typer.Exit(1)
    am.acquire_lock()
    run_id = _time.strftime("%Y%m%d-%H%M%S") + "-" + __import__("os").urandom(2).hex()
    run_dir = am.HOME_RUNS / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        with open(run_dir / "manifest.jsonl", "a", encoding="utf-8") as mf:
            stats = enrichmod.run_enrich(vault, limit, mf)
    finally:
        am.release_lock()
    console.print(f"{OK} Enriched vault — {stats}")
    console.print(f"Manifest: {run_dir / 'manifest.jsonl'} · undo: [bold]organizer undo {run_id}[/bold]")


def main() -> None:  # pragma: no cover
    app()


# --- review: ask-me flow (interactive + agent protocol) -----------------------


@review_app.callback(invoke_without_command=True)
def review_callback(ctx: typer.Context) -> None:
    """Bare `organizer review` = interactive ask-me flow."""
    if ctx.invoked_subcommand is not None:
        return
    from rich.prompt import Confirm, Prompt

    from . import review as reviewmod
    from . import taxonomy as taxmod

    items = reviewmod.pending()
    if not items:
        console.print(f"{OK} Review queue is empty.")
        return
    known = {t["name"] for t in taxmod.load()["tags"]}
    for entry in items:
        console.print(f"\n[bold]{Path(entry['path']).name}[/bold]  ({entry['id']})")
        if entry.get("excerpt"):
            console.print(f"  [dim]{entry['excerpt'][:200]}[/dim]")
        if entry.get("rule_matches"):
            console.print(
                "  Rules guessed: "
                + "; ".join(f"{m['category']} ({m['confidence']})" for m in entry["rule_matches"])
            )
        name = Prompt.ask("  Category name (blank = skip)")
        if not name.strip():
            continue
        is_new = name.strip() not in known and Confirm.ask(
            f"  '{name}' is new — create it?", default=True
        )
        folder = None
        if is_new:
            folder = Prompt.ask("  Destination folder", default=f"~/brain/Files/{name.strip()}")
        keywords = Prompt.ask("  Keywords (comma, optional)", default="")
        tags = Prompt.ask("  Finder tags (comma, optional)", default="")
        result = reviewmod.decide(
            entry["id"],
            name.strip(),
            new_category=is_new,
            folder=folder,
            tags=[t.strip() for t in tags.split(",") if t.strip()],
            keywords=[k.strip() for k in keywords.split(",") if k.strip()],
        )
        known.add(name.strip())
        verb = "Created" if result["created"] else "Updated"
        console.print(f"  {OK} {verb} category [bold]{result['category']}[/bold]")
    console.print(f"\n{INFO} Re-run [bold]organizer organize <source>[/bold] to file the decided items.")


@review_app.command("list")
def review_list(
    json_out: bool = typer.Option(False, "--json", help="Machine-readable output."),
) -> None:
    """Show pending unknown items (agent-friendly)."""
    import json as _json

    from . import review as reviewmod

    items = reviewmod.pending()
    if json_out:
        print(_json.dumps(items, indent=2, ensure_ascii=False))  # raw, no Rich wrapping
        return
    if not items:
        console.print(f"{OK} Review queue is empty.")
        return
    table = Table(title=f"Review queue ({len(items)} items)")
    table.add_column("id", style="bold")
    table.add_column("file", overflow="fold")
    table.add_column("excerpt", overflow="fold", max_width=40)
    for entry in items:
        table.add_row(entry["id"], Path(entry["path"]).name, entry["excerpt"][:80])
    console.print(table)
    console.print(
        "Decide with: [bold]organizer review decide <id> --category <Name> "
        "[--new-category --folder <path> --tags a,b --keywords x,y][/bold]"
    )


@review_app.command("decide")
def review_decide(
    item_id: str = typer.Argument(..., help="Item id from `review list`."),
    category: str = typer.Argument(..., help="Existing or new category name."),
    new_category: bool = typer.Option(False, "--new-category", help="Create this category."),
    folder: Optional[str] = typer.Option(None, "--folder", help="Destination folder for a new category."),
    tags: str = typer.Option("", "--tags", help="Comma-separated Finder tags."),
    keywords: str = typer.Option("", "--keywords", help="Comma-separated matching keywords."),
) -> None:
    """Record a decision; creates the category when --new-category."""
    from . import review as reviewmod

    try:
        result = reviewmod.decide(
            item_id,
            category,
            new_category=new_category,
            folder=folder,
            tags=[t.strip() for t in tags.split(",") if t.strip()],
            keywords=[k.strip() for k in keywords.split(",") if k.strip()],
        )
    except ValueError as exc:
        console.print(f"{FAIL} {exc}")
        raise typer.Exit(1)
    verb = "Created category" if result["created"] else "Updated category"
    console.print(f"{OK} {verb} [bold]{result['category']}[/bold]")
    console.print(f"{INFO} Re-run [bold]organizer organize <source>[/bold] to file it.")


# --- scan / organize / apply / undo ------------------------------------------


def _print_plan(plan: "actionsmod.Plan") -> None:
    from rich.table import Table

    table = Table(title=f"Plan for '{plan.source}' — {plan.created}")
    table.add_column("status")
    table.add_column("file", overflow="fold")
    table.add_column("→ destination", overflow="fold")
    table.add_column("why", overflow="fold")
    status_marks = {
        "planned": OK,
        "review": WARN,
        "no-rule": INFO,
        "blocked-protected": FAIL,
        "skipped-identical": INFO,
        "applied": OK,
    }
    for action in plan.actions:
        table.add_row(
            f"{status_marks.get(action.status, WARN)} {action.status}",
            Path(action.src).name,
            action.dest if action.dest else action.detail or "—",
            f"{action.confidence:.2f} " + "; ".join(action.why) if action.why else "",
        )
    console.print(table)
    counts = {}
    for action in plan.actions:
        counts[action.status] = counts.get(action.status, 0) + 1
    console.print("  " + " · ".join(f"{v} {k}" for k, v in counts.items()))


def _source_arg(source: str) -> str:
    return source


@app.command()
def scan(
    source: str = typer.Argument(..., help="Source key from config, or a folder path."),
    deep: bool = typer.Option(False, "--deep", help="Also re-check weak rule matches with AI."),
) -> None:
    """Read-only inventory: what would happen, nothing is saved or changed."""
    plan = pipelinemod.build_plan(_source_arg(source), mode="deep" if deep else "default",
                                  enqueue_unknowns=False)
    _print_plan(plan)


@app.command()
def organize(
    source: Optional[str] = typer.Argument(None, help="Source key from config, or a folder path."),
    file: Optional[Path] = typer.Option(None, "--file", help="Classify a single file."),
    limit: Optional[int] = typer.Option(None, "--limit", help="Only plan the first N items (trial runs)."),
    quick: bool = typer.Option(False, "--quick", help="Rules only — skip the AI brain."),
    deep: bool = typer.Option(False, "--deep", help="Also re-check weak rule matches with AI."),
    notes: bool = typer.Option(False, "--notes", help="Treat the folder as notes: split multi-topic notes, file into vault folders."),
) -> None:
    """Classify and save a plan. Dry-run — nothing moves until `apply`."""
    if not source and not file:
        console.print(f"{FAIL} Give a source (key or path) or --file.")
        raise typer.Exit(1)
    mode = "quick" if quick else ("deep" if deep else "default")
    plan = pipelinemod.build_plan(source or "", single_file=file, limit=limit, mode=mode,
                                  force_notes=notes)
    _print_plan(plan)
    planned = sum(1 for a in plan.actions if a.status == "planned")
    if planned:
        path = actionsmod.save_plan(plan)
        console.print(
            f"\n{OK} Plan saved: {path}\n"
            f"Apply with: [bold]organizer apply --plan {path.name}[/bold]"
        )
    else:
        console.print(f"\n{INFO} Nothing ready to apply (review/no-rule items need your input).")


@app.command()
def apply(
    plan_file: Optional[str] = typer.Option(None, "--plan", help="Plan file name (in ~/.organizer/plans) or full path."),
    latest: bool = typer.Option(False, "--latest", help="Apply the most recently saved plan."),
    yes: bool = typer.Option(False, "--yes", help="Skip confirmation (only for pre-approved commands)."),
) -> None:
    """Execute a saved plan. Asks for confirmation unless --yes."""
    from rich.prompt import Confirm

    if latest:
        latest_path = actionsmod.latest_plan()
        if not latest_path:
            console.print(f"{INFO} No saved plans.")
            return
        plan_file = str(latest_path)
    if not plan_file:
        console.print(f"{FAIL} --plan <file> (or --latest) is required (see `organizer organize`).")
        raise typer.Exit(1)
    path = Path(plan_file).expanduser()
    if not path.exists():
        path = actionsmod.HOME_PLANS / plan_file
    if not path.exists():
        console.print(f"{FAIL} Plan not found: {plan_file}")
        raise typer.Exit(1)
    plan = actionsmod.Plan.from_json(path.read_text())
    planned = [a for a in plan.actions if a.status == "planned"]
    if not planned:
        console.print(f"{INFO} Nothing planned to apply in this plan.")
        return
    _print_plan(plan)
    if not yes and not Confirm.ask(f"Apply {len(planned)} actions?", default=False):
        console.print("Aborted — nothing changed.")
        return
    max_tags = int((cfg.load().get("tags") or {}).get("max_tags_per_file", 3))
    manifest = actionsmod.apply(plan, max_tags=max_tags)
    applied = sum(1 for a in plan.actions if a.status == "applied")
    skipped = sum(1 for a in plan.actions if a.status == "skipped-identical")
    console.print(
        f"{OK} Applied {applied} moves"
        + (f", {skipped} identical copies skipped" if skipped else "")
        + f".\nManifest: {manifest}\nUndo with: [bold]organizer undo last[/bold]"
    )
    # Obsidian deep links for filed notes
    from urllib.parse import quote

    vault = Path(
        str((cfg.load().get("destinations") or {}).get("vault_root", ""))
    ).expanduser()
    if vault.is_dir():
        note_paths = []
        for action in plan.actions:
            if action.status != "applied":
                continue
            if action.kind == "move" and action.dest.endswith(".md") and action.dest.startswith(str(vault)):
                note_paths.append(Path(action.dest))
            note_paths.extend(
                Path(seg["dest"]) for seg in action.segments
                if seg["dest"].startswith(str(vault))
            )
        for note_path in note_paths[:8]:
            rel = note_path.relative_to(vault).with_suffix("")
            console.print(
                f"  ↗ obsidian://open?vault={quote(vault.name)}&file={quote(str(rel))}"
            )


@app.command()
def undo(
    run: str = typer.Argument("last", help="`last` or a run id (see ~/.organizer/runs)."),
) -> None:
    """Reverse a run: moves back, tags restored."""
    if run == "last":
        manifest = actionsmod.last_manifest()
    else:
        manifest = actionsmod.find_manifest(run)
    if not manifest:
        console.print(f"{INFO} Nothing to undo.")
        return
    report = actionsmod.undo(manifest)
    console.print(f"{OK} Undid {len(report)} actions from {manifest.parent.name}:")
    for line in report:
        console.print(f"  · {line}")
