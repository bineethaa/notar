"""Pipeline: discover -> classify (rules -> brain) -> plan. Dry-run by construction."""

from __future__ import annotations

from pathlib import Path

from . import classify, config as cfg, discover, review
from .actions import Plan, PlanAction
from .brain import DecisionCache, from_config, redact, taxonomy_signature
from .brain.base import Brain, ClassItem
from .extract import get_text

# mode: "quick" = rules only; default = rules + brain for uncertain; "deep" = brain also re-checks weak rule matches
DEEP_RECHECK_BELOW = 0.85


def _expand(p: str) -> Path:
    return Path(str(p)).expanduser()


def _resolve_source(source: str, data: dict) -> tuple[Path, bool]:
    """Return (path, recursive) for a source key or arbitrary path."""
    sources = data.get("sources") or {}
    if source in sources:
        spec = sources[source]
        return _expand(spec["path"]), bool(spec.get("recursive", True))
    path = Path(source).expanduser()
    return path, True


def _notes_dest(category: str, spec: dict, vault_root: Path) -> Path | None:
    """Filing destination for a note: an explicitly decided/configured
    folder wins; otherwise match an existing vault folder by name.
    Never invents a folder."""
    folder = spec.get("folder")
    if folder:
        explicit = Path(str(folder)).expanduser()
        if explicit.is_dir():
            return explicit
    from . import segment as segmod

    return segmod.notes_dest_for(category, vault_root)


def _structural_dest(path: Path, source_root: Path, vault_root: Path,
                     rehome_under: set[str]) -> Path | None:
    """Old-vault-copy detection (explicit, never assumed): a note under
    <source>/<declared-folder>/… belongs at vault_root/<rest>."""
    try:
        rel = path.relative_to(source_root)
    except ValueError:
        return None
    parts = rel.parts
    for i, part in enumerate(parts[:-1]):
        if part.lower() in rehome_under and i + 1 < len(parts):
            return vault_root.joinpath(*parts[i + 1:])
    return None


def _plan_note(
    plan: Plan,
    path: Path,
    categories: dict,
    ask_threshold: float,
    vault_root: Path,
    protected: list[Path],
    delete_original: bool,
    source_root: Path | None = None,
    rehome_under: set[str] | None = None,
    enqueue_unknowns: bool = True,
) -> None:
    """Junkyard note handling: split multi-topic notes, file single-topic ones."""
    from . import segment as segmod

    # Very large notes (converted textbooks, dumps) must not be auto-shredded
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    if size > 512 * 1024:
        review.enqueue(path, [], detail=f"very large note ({size // 1024} KB) — manual split recommended")
        plan.actions.append(PlanAction(
            kind="move", src=str(path), dest="", status="review",
            detail=f"very large note ({size // 1024} KB) — manual attention", category="",
        ))
        return

    if source_root is not None and rehome_under:
        structural = _structural_dest(path, source_root, vault_root, rehome_under)
        if structural is not None:
            if not structural.exists():
                plan.actions.append(PlanAction(
                    kind="move", src=str(path), dest=str(structural),
                    category="structural", status="planned",
                    why=[f"old vault copy → re-homed to {structural.parent.name}/"],
                    confidence=0.95,
                ))
                return
            try:
                identical = structural.read_bytes() == path.read_bytes()
            except OSError:
                identical = False
            if identical:
                plan.actions.append(PlanAction(
                    kind="move", src=str(path), dest="", status="no-rule",
                    detail=f"identical copy of vault note — left in junkyard",
                    category="",
                ))
            else:
                review.enqueue(path, [], detail=f"differs from existing {structural.name}")
                plan.actions.append(PlanAction(
                    kind="move", src=str(path), dest="", status="review",
                    detail=f"conflicts with existing vault note '{structural.name}' — queued",
                    category="",
                ))
            return

    if discover.is_protected(path, protected):
        plan.actions.append(PlanAction(
            kind="move", src=str(path), dest="", status="blocked-protected",
            detail="inside a protected path", category="",
        ))
        return
    try:
        text = path.read_text(errors="ignore")
    except OSError as exc:
        plan.actions.append(PlanAction(
            kind="move", src=str(path), dest="", status="review",
            detail=f"unreadable: {exc}", category="",
        ))
        return

    body, _fm = segmod.split_frontmatter(text)
    segments = segmod.segment(body, categories, ask_threshold=ask_threshold)

    if len(segments) <= 1:
        category = segments[0].category if segments else None
        if category is None:
            if enqueue_unknowns:
                review.enqueue(path, [])
            plan.actions.append(PlanAction(
                kind="move", src=str(path), dest="", status="no-rule",
                detail="single-topic note, no category — queued", category="",
            ))
            return
        dest_dir = _notes_dest(category, categories[category], vault_root)
        if dest_dir is None:
            if enqueue_unknowns:
                review.enqueue(path, [])
            plan.actions.append(PlanAction(
                kind="move", src=str(path), dest="", status="review",
                detail=f"no existing vault folder for '{category}'", category=category,
            ))
            return
        spec = categories[category]
        plan.actions.append(PlanAction(
            kind="move", src=str(path), dest=str(dest_dir / path.name),
            category=category,
            tags=[str(t) for t in spec.get("tags", [])],
            why=segments[0].why or [f"single topic: {category}"],
            confidence=segments[0].confidence,
        ))
        return

    missing = [s for s in segments if s.category is None]
    if missing:
        if enqueue_unknowns:
            review.enqueue(
                path, [],
                detail=f"multi-topic ({len(segments)} segments); {len(missing)} need a category",
            )
        plan.actions.append(PlanAction(
            kind="split", src=str(path), dest="", status="review",
            category="", delete_src=False,
            detail=f"multi-topic note: {len(segments)} segments, "
                   f"{len(missing)} without a category — queued",
            why=[f"{s.title}: {s.category or 'needs category'}" for s in segments[:6]],
        ))
        return

    taken: set[str] = set()
    segment_rows: list[dict] = []
    for seg in segments:
        dest_dir = _notes_dest(seg.category, categories[seg.category], vault_root)
        if dest_dir is None:
            if enqueue_unknowns:
                review.enqueue(path, [], detail=f"no vault folder for '{seg.category}'")
            plan.actions.append(PlanAction(
                kind="split", src=str(path), dest="", status="review", category="",
                detail=f"no existing vault folder for '{seg.category}'",
                why=[f"{s.title}: {s.category}" for s in segments[:6]],
            ))
            return
        filename = segmod.slugify(seg.title, taken) + ".md"
        segment_rows.append({
            "title": seg.title,
            "filename": filename,
            "dest": str(dest_dir / filename),
            "category": seg.category,
            "tags": [str(t) for t in categories[seg.category].get("tags", [])],
            "text": seg.text,
        })

    if len(segment_rows) > 200:
        review.enqueue(path, [], detail=f"would split into {len(segment_rows)} notes — manual split recommended")
        plan.actions.append(PlanAction(
            kind="split", src=str(path), dest="", status="review", category="",
            detail=f"{len(segment_rows)} fragments — too many; needs manual attention",
        ))
        return

    plan.actions.append(PlanAction(
        kind="split", src=str(path), dest="", status="planned", category="multi",
        delete_src=delete_original,
        detail=f"split into {len(segment_rows)} notes"
               + (" + delete original" if delete_original else ""),
        why=[f"{r['filename']} → {r['category']}" for r in segment_rows[:6]],
        segments=segment_rows,
    ))


def build_plan(
    source: str,
    single_file: Path | None = None,
    limit: int | None = None,
    mode: str = "default",
    enqueue_unknowns: bool = True,
    force_notes: bool = False,
) -> Plan:
    data = cfg.load()
    # learned categories (from review decisions) merge under config categories
    categories = {**review.learned_categories(), **(data.get("categories") or {})}
    ask_threshold = float((data.get("general") or {}).get("ask_threshold", 0.6))
    max_tags = int((data.get("tags") or {}).get("max_tags_per_file", 3))
    protected = discover.resolve_protected(
        (data.get("protected_paths") or {}).get("paths", [])
    )

    brain: Brain | None = None
    cache: DecisionCache | None = None
    signature = ""
    if mode != "quick":
        brain = from_config(data)
        if brain is not None:
            cache = DecisionCache()
            from . import taxonomy as taxmod

            signature = taxonomy_signature(taxmod.load()["tags"], categories)

    if single_file is not None:
        items = [discover.Item(single_file)]
        src_path, recursive = single_file.parent, True
        source_name = "file"
        note_mode = single_file.suffix.lower() == ".md"
    else:
        src_path, recursive = _resolve_source(source, data)
        max_items = int((data.get("general") or {}).get("max_items", 5000))
        items = discover.discover(src_path, recursive=recursive, max_items=max_items)
        if limit:
            items = items[:limit]
        source_name = source
        sources = data.get("sources") or {}
        note_mode = force_notes or str(sources.get(source, {}).get("mode", "")) == "notes"

    plan = Plan(created=__import__("time").strftime("%Y-%m-%dT%H:%M:%S"), source=source_name)
    delete_original = bool((data.get("general") or {}).get("delete_original_after_split", True))
    vault_root = _expand((data.get("destinations") or {}).get("vault_root", "~"))
    queued = review.queued_ids()

    rehome_under: set[str] = set()
    if single_file is None:
        spec = (data.get("sources") or {}).get(source, {})
        rehome_under = {str(x).lower() for x in spec.get("rehome_under", [])}

    for item in items:
        try:
            _plan_item(plan, item, note_mode, categories, ask_threshold, vault_root,
                       protected, delete_original, single_file, mode, brain, cache,
                       signature, max_tags, src_path, rehome_under, enqueue_unknowns,
                       queued)
        except Exception as exc:  # one bad file must never kill a run
            plan.actions.append(PlanAction(
                kind="move", src=str(item.path), dest="", status="review",
                detail=f"planning error: {exc}", category="",
            ))
    return plan


def _plan_item(plan, item, note_mode, categories, ask_threshold, vault_root,
               protected, delete_original, single_file, mode, brain, cache,
               signature, max_tags, src_path=None, rehome_under=None,
               enqueue_unknowns=True, queued=None):
    # already queued as unknown -> waiting for a decision, don't re-plan
    if queued is not None:
        try:
            from . import review as reviewmod

            if reviewmod.item_id(item.path) in queued:
                plan.actions.append(PlanAction(
                    kind="move", src=str(item.path), dest="", status="no-rule",
                    detail="already queued — waiting for decision", category="",
                ))
                return
        except OSError:
            pass
    if note_mode and item.path.suffix.lower() in {".md", ".markdown", ".txt"}:
        _plan_note(plan, item.path, categories, ask_threshold, vault_root,
                   protected, delete_original, source_root=src_path,
                   rehome_under=rehome_under, enqueue_unknowns=enqueue_unknowns)
        return
    path = item.path
    result = classify.classify(path, categories, ask_threshold=ask_threshold)

    if discover.is_protected(path, protected):
        plan.actions.append(PlanAction(
            kind="move", src=str(path), dest="", category="",
            status="blocked-protected",
            detail="inside a protected path — never touched",
        ))
        return

    if result.best is None or result.needs_review or (
        mode == "deep" and result.best.confidence < DEEP_RECHECK_BELOW
    ):
        # try the brain (unless quick mode or offline)
        if brain is not None and cache is not None:
            suggestion = cache.get(path, signature)
            if suggestion is None and (
                mode != "deep" or result.best is None or result.needs_review
                or result.best.confidence < DEEP_RECHECK_BELOW
            ):
                brain_item = ClassItem(
                    name=path.name,
                    suffix=path.suffix,
                    excerpt=redact(get_text(path)[:1200]),
                    categories={
                        name: {"description": spec.get("match_keywords", [""])[0] if spec.get("match_keywords") else name}
                        for name, spec in categories.items()
                    },
                )
                got = brain.classify(brain_item)
                suggestion = (
                    {"category": got.category, "confidence": got.confidence,
                     "tags": got.tags, "rationale": got.rationale}
                    if got else None
                )
                if suggestion and suggestion.get("confidence", 0) > 0:
                    cache.put(path, signature, suggestion)
            if suggestion and suggestion.get("category") and float(
                suggestion.get("confidence", 0)
            ) >= ask_threshold:
                category = suggestion["category"]
                folder = _expand(categories[category].get("folder", "")) if category in categories else None
                if folder:
                    plan.actions.append(PlanAction(
                        kind="move", src=str(path), dest=str(folder / path.name),
                        category=category,
                        tags=[str(t) for t in (categories[category].get("tags") or suggestion.get("tags") or [])][:max_tags],
                        why=[f"AI: {suggestion.get('rationale', 'semantic match')}"],
                        confidence=float(suggestion["confidence"]),
                    ))
                    return
        if enqueue_unknowns:
            review.enqueue(path, result.matches)
        status = "review" if result.matches else "no-rule"
        detail = ""
        if result.matches:
            detail = f"low confidence ({result.best.confidence}) — queued for review"
        plan.actions.append(PlanAction(
            kind="move", src=str(path), dest="", category="",
            status=status, detail=detail,
            confidence=result.best.confidence if result.best else 0.0,
            why=[f"{m.category}: {', '.join(m.why)}" for m in result.matches[:2]],
        ))
        return

    best = result.best
    folder = _expand(categories[best.category].get("folder", ""))
    if not folder:
        plan.actions.append(PlanAction(
            kind="move", src=str(path), dest="", category=best.category,
            status="review",
            detail=f"category '{best.category}' has no folder in config",
            confidence=best.confidence, why=best.why,
        ))
        return
    dest = folder / path.name
    if categories[best.category].get("date_folders"):
        from .extract.image import image_meta, parse_year_month

        meta = image_meta(str(path))
        ym = parse_year_month(meta.get("date"))
        if ym is None:
            import time as _t

            ym = (_t.strftime("%Y", _t.localtime(path.stat().st_mtime)),
                  _t.strftime("%m", _t.localtime(path.stat().st_mtime)))
        dest = folder / ym[0] / f"{ym[0]}-{ym[1]}" / path.name
    blocked = discover.is_protected(dest, protected)
    plan.actions.append(PlanAction(
        kind="move", src=str(path), dest=str(dest), category=best.category,
        tags=[str(t) for t in categories[best.category].get("tags", [])][:max_tags],
        why=best.why, confidence=best.confidence,
        status="blocked-protected" if blocked else "planned",
        detail="destination is a protected path" if blocked else "",
    ))
