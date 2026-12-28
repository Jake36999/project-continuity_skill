# Authority and applicability

Use project rules to establish who can approve decisions, what evidence counts and what release or conditions they govern. Check the source directly. Record the accepting party, source, acceptance date if established, scope and rationale. A proposal, implementation, timestamp or model assertion does not grant approval.

Give each record one kind and one exact scope label. Use a separate issue record for each independently closable question. Represent supported releases separately. Use stable labels such as "export/v2/windows". Put the tested commit in evidence. Human review is required for overlapping labels and partial replacements. Keep both when uncertain.

## Relationships in format 2

Use arrays of existing event IDs. The required parents array can be empty. Omit unused optional arrays.

| Link from new record | Effect |
| --- | --- |
| parents, follows | Same-topic predecessors. Both remain visible. |
| derived_from | Origin, including other topics. |
| supports, contradicts | Evidence for or against another record. Preserve competing findings. |
| implements, reviews | Link the specification or object reviewed. Neither implies acceptance. |
| corrects | Explain an error. Preserve the original. |
| supersedes | Explicit accepted successor with matching topic, scope and kind, plus authority. Cannot close an issue. |
| resolves | A resolved issue record with a specific resolution replaces an open issue in the same topic and scope. |

Only the last two change current membership. Do not use supersession to discard a competing observation. Record the basis for reconciliation and cite each displaced ID. Never silently promote a proposal. Create an accepted decision with its own provenance. For example, add these fields after verifying approval:

    "kind": "decision", "status": "accepted",
    "authority": {"by":"release board","source":"minutes.md#vote-4"},
    "supersedes": ["export-rule-1"]

To close an issue use "kind":"issue", "status":"resolved", "resolves":["retry-gap"], "resolution":"Fixture R7 passed on build 18". Record open work with status open and next.

The helper checks structure and reports possible conflicts among accepted decisions sharing topic and scope. It cannot authenticate a person, establish that a source grants authority or interpret prose. Verify authority before relying on replacements. Escalate unresolved conflicts to the applicable decision maker. Keep the affected claim provisional and continue independent work.
