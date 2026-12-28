# Optional paired views

Prefer existing formats. For a handoff a human note and a pointer such as {"topic":"exports","scope":"v2","source":"exports.md#retry"} in an existing index can suffice. Lead with the consequence and next check. Link raw evidence. Verify anchors after moves.

## Standalone helper

Use Python 3.9+ and a dedicated ROOT. No Git dependency. Keep human commentary in authored notes outside generated files. Use one immutable events/ID.json per outcome. Example events/retry-1.json with a corresponding notes/retry.md under ROOT:

    {
      "format":2, "id":"retry-1", "topic":"exports", "scope":"v2",
      "kind":"issue", "status":"open", "actor":"tester/session-7",
      "recorded_at":"2026-12-28T17:00:00Z", "parents":[],
      "summary":"A retry created duplicate files in build 18.",
      "next":"Reproduce with the same request ID.", "note":"notes/retry.md"
    }

Use unique ASCII IDs starting with a letter or digit, then letters, digits, dots, underscores or hyphens. Supply all example fields except next when unnecessary. Use ISO timestamps with time zone. For missing historical provenance mark unknown. See [authority](authority.md) for links, [coordination](coordination.md) for activities and [evidence](evidence.md) for file checks.

    python <skill>/scripts/views.py ROOT inspect
    python <skill>/scripts/views.py ROOT build --views now active history
    python <skill>/scripts/views.py ROOT check --views now active history

Select any subset. Default now. Each selection reserves NAME.json and NAME.md. Inspect computes all records in memory and checks freshness for selected names. Check exits nonzero for invalid structure, changed historical events or stale selected files. Read warnings even on success. Build alone writes. Review any manual edits before regenerating. Use only locations where this helper owns the outputs.

- now shows current records, possible conflicts, open work and retained unclassified legacy history.
- active shows unfinished declarations and possible overlaps.
- history lists events by recording time. Undated legacy events follow, sorted by ID.

Use matching generation IDs across selected views. A local exclusive build file serializes cooperating publishers. Each output is replaced separately. Check after interruption or concurrent edits and rebuild stale sets. Compare event hashes to a trusted prior index or version history. The helper checks selected local baselines only. It neither discovers other branches nor authenticates archives.

## First generation

Unmarked or format 1 events retain their original string scope and parents. Typed records remain visible. Earlier untyped parents appear under retained, since their purpose cannot be inferred. Optional legacy links are informational. New format 2 events may link old IDs. No rewriting is required.

Existing format 1 outputs can be inspected in place. Build refuses to overwrite them. Keep the old workflow if needed. For opt-in regeneration first preserve the old pair outside reserved paths and check consumer compatibility. Format 2 output is a new contract. Never point the old generator at a mixed history.
