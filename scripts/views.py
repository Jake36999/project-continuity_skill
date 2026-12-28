"""Optional continuity views. Local files only, Python 3.9+."""
import argparse
import hashlib
import itertools
import json
import posixpath
import re
import sys
import tempfile
from datetime import datetime, timezone
from graphlib import TopologicalSorter
from pathlib import Path
from urllib.parse import quote

VIEWS = ("now", "active", "history")
REL = ("parents", "follows", "supersedes", "supports", "contradicts",
       "corrects", "implements", "reviews", "resolves", "derived_from")
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]*")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def unique(items):
    obj = dict(items)
    require(len(items) == len(obj), "Duplicate JSON key")
    return obj


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def fields(row, *keys):
    for k in keys:
        require(isinstance(row.get(k), str) and row[k].strip(), f"{row.get('id')}: missing {k}")


def date(value):
    dt = datetime.fromisoformat(value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else ""))
    require(dt.tzinfo is not None, "Timestamp needs a time zone")
    return dt.astimezone(timezone.utc)


def local(root, name):
    p = Path(name)
    require(not p.anchor and ".." not in p.parts and ":" not in name, f"Unsafe path {name}")
    path = (root / p).resolve()
    require(path.is_relative_to(root) and path not in [root / (v + x) for v in ("now",)
            for x in (".json", ".md")], f"Reserved or external path {name}")
    return path


def load(root, folder):
    directory = local(root, folder)
    rows = {}
    hashes = {}
    try:
        paths = sorted(directory.iterdir())
    except FileNotFoundError:
        return rows, hashes
    for path in paths:
        if path.suffix.lower() != ".json":
            continue
        key = path.stem
        require(ID.fullmatch(key) and key not in rows and not path.is_symlink(), str(path))
        raw = path.read_bytes()
        row = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
        require(isinstance(row, dict) and row.get("id") == key, f"ID mismatch {path}")
        rows[key] = row
        hashes[key] = digest(raw)
    return rows, hashes


def probe(path, prior=False):
    try:
        return digest(path.read_bytes())
    except FileNotFoundError:
        return "previously_available" if prior else "absent"
    except OSError:
        return "inaccessible"


def bind(root, row, warnings):
    evidence = row.get("evidence")
    state = "unknown"
    if isinstance(evidence, dict) and evidence.get("files"):
        files = evidence["files"]
        require(isinstance(files, dict), "Expected file digest map")
        states = {}
        for name, expected in files.items():
            require(isinstance(expected, str) and re.fullmatch("[0-9a-f]{64}", expected),
                    f"Invalid SHA-256 for {name}")
            actual = probe(local(root, name), True)
            states[name] = ("current" if actual == expected else
                            "changed" if len(actual) == 64 else actual)
        row["file_states"] = states
        state = next(s for s in ("changed", "inaccessible", "previously_available", "current")
                     if s in states.values())
        if state != "current":
            warnings.append(f"{row['id']} evidence {state}: {encode(states)}")
    row["evidence_state"] = state


def validate(root, events, warnings):
    graph = {}
    for key, r in events.items():
        fields(r, "topic", "scope", "summary", "note")
        require(r.get("format", 1) in (1, 2), f"{key}: unsupported format")
        v2 = r.get("format") == 2
        if v2:
            fields(r, "kind", "status", "actor", "recorded_at")
            if r["recorded_at"] != "unknown":
                date(r["recorded_at"])
            else:
                warnings.append(f"{key}: unknown record time")
            bind(root, r, warnings)
        else:
            r["evidence_state"] = "unknown"
        note = local(root, r["note"])
        require(note.suffix == ".md", f"{key}: expected Markdown")
        fingerprint = probe(note)
        r["note_state"] = "available" if len(fingerprint) == 64 else fingerprint
        if len(fingerprint) != 64:
            warnings.append(f"{key}: note {fingerprint}")
        else:
            r["note_sha256"] = fingerprint
        require("parents" in r, f"{key}: missing parents")
        graph[key] = set()
        for rel in REL if v2 else ("parents",):
            targets = r.get(rel, [])
            require(isinstance(targets, list) and all(isinstance(t, str) for t in targets)
                    and len(set(targets)) == len(targets), f"{key}: invalid {rel}")
            for t in targets:
                require(t != key and t in events, f"{key}: invalid {rel} target {t}")
                if rel in ("parents", "follows", "supersedes", "resolves"):
                    require(events[t].get("topic") == r["topic"], f"{key}: unrelated {rel}")
                if rel in ("parents", "follows", "supersedes", "resolves", "derived_from"):
                    graph[key].add(t)
    tuple(TopologicalSorter(graph).static_order())


def authority(row):
    a = row.get("authority")
    return (isinstance(a, dict) and all(isinstance(a.get(k), str) and
            a[k].strip().lower() not in ("", "unknown", "absent", "inaccessible", "previously_available")
            for k in ("by", "source")))


def current(events, warnings):
    visible = set(events)
    retained = set()
    for key, r in events.items():
        if r.get("format") != 2:
            for t in r["parents"]:
                old = events[t]
                if old.get("format") != 2 and not old.get("kind") and not old.get("status"):
                    visible.discard(t)
                    retained.add(t)
            continue
        for rel in ("supersedes", "resolves"):
            for t in r.get(rel, []):
                old = events[t]
                require(r["scope"] == old["scope"] and r["scope"].strip().lower() not in
                        ("unknown", "absent", "inaccessible", "previously_available"),
                        f"{key}: ambiguous or different scope for {t}")
                require(r["kind"] == old.get("kind"), f"{key}: kind mismatch for {t}")
                if rel == "resolves":
                    require(r["kind"] == "issue" and r["status"] == "resolved"
                            and old.get("status") == "open"
                            and r.get("resolution", "").strip().lower() not in
                            ("", "unknown", "absent", "inaccessible", "previously_available"), f"{key}: resolution required")
                else:
                    require(r["kind"] != "issue" and r["status"] == "accepted" and authority(r),
                            f"{key}: accepted successor with authority required")
                visible.discard(t)
                warnings.append(f"{key} {rel} {t} in {r['scope']} (verify source)")
    groups = {}
    for key in sorted(visible):
        r = events[key]
        kind = r.get("kind")
        if kind == "decision" and r.get("status") == "accepted":
            if not authority(r):
                warnings.append(f"{key}: accepted decision lacks authority provenance")
            groups.setdefault((r["topic"], r["scope"]), []).append(key)
        if r.get("contradicts"):
            warnings.append(f"{key}: competing evidence against {r['contradicts']}")
    for ids in groups.values():
        if len(ids) > 1:
            warnings.append("Possible decision conflict: " + ", ".join(ids))
    return [events[k] for k in sorted(visible)], [events[k] for k in sorted(retained)]


def activities(rows, now, warnings):
    for r in rows.values():
        fields(r, "actor", "topic", "goal", "base", "state", "updated_at", "expires_at",
               "handover", "owner")
        for k in ("components", "dependencies"):
            require(isinstance(r.get(k), list) and all(isinstance(x, str) and x.strip()
                    for x in r[k]), f"Invalid {k}")
        require(r["components"], "List affected components or unknown")
        require(r["state"] in ("active", "blocked", "paused", "done", "retired"), "Invalid state")
        require(date(r["updated_at"]) < date(r["expires_at"]), "Invalid expiry")
        r["stale"] = date(r["expires_at"]) <= now
    active = [r for r in rows.values() if r["state"] not in ("done", "retired")]
    overlaps = []
    for r in active:
        if r["stale"]:
            warnings.append(f"{r['id']}: stale activity, inspect handover before resuming")
    for a, b in itertools.combinations(active, 2):
        for left, right in itertools.product(a["components"], b["components"]):
            x, y = (posixpath.normpath(s.replace("\\", "/")).strip("/").casefold() + "/" for s in (left, right))
            if x.startswith(y) or y.startswith(x) or set((x, y)) & {"unknown/", "./", "/"}:
                overlaps.append([a["id"], b["id"], left, right])
                warnings.append(f"Advisory overlap: {a['id']} {left} / {b['id']} {right}")
    return active, overlaps


def collect(root):
    require(root.is_dir(), "Missing folder")
    events, hashes = load(root, "events")
    work, _ = load(root, "activities")
    warnings = []
    validate(root, events, warnings)
    heads, retained = current(events, warnings)
    active, overlaps = activities(work, datetime.now(timezone.utc), warnings)
    history = sorted(events.values(), key=lambda r: (
        date(r["recorded_at"]) if r.get("format") == 2 and r["recorded_at"] != "unknown"
        else datetime.max.replace(tzinfo=timezone.utc), r["id"]))
    coverage = dict(mode="local-folder", completeness="partial", branches_checked=[],
                    worktrees_checked=[], uncommitted_changes_present="unknown")
    result = dict(format=2, coverage=coverage, warnings=warnings, event_hashes=hashes,
                  heads=heads, retained=retained, activities=active, overlaps=overlaps,
                  history=history)
    result["generation"] = digest(encode(result).encode())
    return result


def literal(value):
    return re.sub(r"([\\\x60*_{}\[\]()#+!|<>~])", r"\\\1", " ".join(str(value).split()))


def outputs(data, views):
    files = {}
    for v in views:
        parts = {"now": ["heads", "retained"], "active": ["activities", "overlaps"],
                 "history": ["history"]}[v]
        payload = {k: data[k] for k in ["format", "coverage", "warnings", "generation",
                                        "event_hashes"] + parts}
        files[v + ".json"] = encode(payload) + "\n"
        lines = ["<!-- project-continuity v2 -->", "# " + v.title(), "",
                 "Partial coverage. Local folder only. Other branches and worktrees unchecked.",
                 "", "Generation " + data["generation"], ""]
        for w in data["warnings"]:
            lines.append("- " + literal(w))
        for part in parts:
            if part == "overlaps":
                continue
            lines.extend(["", "## " + ("Earlier unclassified records" if part == "retained"
                                       else part.title()), ""])
            for r in data[part]:
                folder = "activities" if part == "activities" else "events"
                lines.extend([f"### {literal(r['topic'])} · [{r['id']}]({folder}/{r['id']}.json)", ""])
                if part == "activities":
                    lines.extend([literal(r["goal"]), ""])
                    keys = ("actor", "state", "components", "owner", "handover", "expires_at")
                else:
                    lines.extend([" · ".join(literal(r.get(k, "unknown")) for k in
                                  ("scope", "kind", "status", "recorded_at")), "",
                                  literal(r["summary"]), "",
                                  "[Note](" + quote(r["note"].replace("\\", "/")) +
                                  ") · Evidence " + r["evidence_state"], ""])
                    keys = ("next", "authority", "resolution") + REL
                for k in keys:
                    if r.get(k):
                        lines.extend([k.title() + " " + literal(r[k]), ""])
        files[v + ".md"] = "\n".join(lines) + "\n"
    return files


def render(root):
    return outputs(collect(root.resolve()), ["now"])


def compare(root, files):
    stale = []
    for name, value in files.items():
        path = root / name
        require(not path.is_symlink(), f"Refusing symlink {name}")
        try:
            if path.read_bytes() != value.encode():
                stale.append(name)
        except FileNotFoundError:
            stale.append(name)
    return stale


def integrity(root, data, views):
    changes = set()
    for v in views:
        path = root / (v + ".json")
        if path.is_file():
            old = read(path)
            require(isinstance(old, dict), f"Unexpected contents {path}")
            for key, sha in old.get("event_hashes", {}).items():
                if data["event_hashes"].get(key) != sha:
                    changes.add(key)
    return sorted(changes)


def publish(root, files, stale, data):
    for row in data["history"]:
        for name in [row["note"]] + list(row.get("file_states", {})):
            require(local(root, name) not in [root / f for f in files],
                    f"Reserved output overlaps input {name}")
    for name in stale:
        p = root / name
        if p.exists():
            if name.endswith(".md"):
                known = p.read_bytes().startswith(b"<!-- project-continuity v2 -->")
            else:
                obj = read(p)
                known = isinstance(obj, dict) and obj.get("format") == 2 and "generation" in obj
            require(known, f"Unrecognized or v1 output {name}. Preserve and move it before build.")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for name in stale:
            (Path(tmp) / name).write_bytes(files[name].encode())
        require(collect(root) == data, "Inputs changed during build")
        for name in stale:
            (Path(tmp) / name).replace(root / name)
    require(collect(root) == data and not compare(root, files), "Concurrent change, check outputs")


def run(args):
    root = args.root.resolve()
    data = collect(root)
    files = outputs(data, args.views)
    stale = compare(root, files)
    changed = integrity(root, data, args.views)
    if args.mode == "inspect":
        if changed:
            data["warnings"].append(f"Event integrity discrepancy: {changed}")
        data["stale"] = stale
        print(encode(data))
    elif args.mode == "check":
        require(not changed, f"Event integrity discrepancy: {changed}")
        require(not stale, f"Missing or stale: {stale}")
        for w in data["warnings"]:
            print(w, file=sys.stderr)
    else:
        require(not changed, f"Event integrity discrepancy: {changed}. Investigate before rebuilding.")
        publish(root, files, stale, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("mode", choices=["inspect", "check", "build"], default="inspect", nargs="?")
    parser.add_argument("--views", choices=VIEWS, nargs="+", default=["now"])
    args = parser.parse_args()
    if args.mode != "build":
        return run(args)
    lock = args.root.resolve() / ".continuity-build.lock"
    lock.open("x").close()
    try:
        run(args)
    finally:
        lock.unlink()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError, AttributeError) as error:
        sys.exit(str(error))

