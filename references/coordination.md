# Coordinating work

Use the existing assignment board, leases or project locks when available. A declaration signals intent. Only an actual enforcement mechanism can exclude other writers.

1. Check the shared location and accessible worktrees before touching overlapping files, APIs, datasets or outputs. Note unseen scopes. A local declaration is invisible to other worktrees unless shared.
2. For shared work, record the activity in the agreed location, then reread others' declarations and actual changes. With integrated work, identify the integration owner, order of dependencies and verification target. Agree on file boundaries, serialize conflicting edits or isolate changes for reconciliation. Continue unrelated work.
3. Refresh activity on meaningful progress. Recheck before integration. Preserve other writers' changes. Hand off the starting state, changed artifacts and checks still needed. Mark completion after recording durable outcomes.
4. For expired work inspect the patch, evidence and handoff. Confirm actual ownership where relevant. Expiry alone neither grants access nor blocks recovery. Record the successor activity and retain the old reference.

## Optional declaration

One mutable activities/ID.json per assignment in the selected folder. Use a unique ID and an actor including session identity where available.

    {
      "id":"export-a", "actor":"worker-2/session-5", "topic":"exports",
      "goal":"Check retry behavior", "components":["src/export", "retry-api"],
      "base":"build-18", "dependencies":[], "state":"active",
      "updated_at":"2026-12-28T14:00:00Z", "expires_at":"2026-12-28T18:00:00Z",
      "handover":"notes/retry.md", "owner":"integration lead"
    }

Use project-relative component paths or agreed labels. States are active, blocked, paused, done and retired. The last two leave the active view. Set expiry by agreement. Expired entries remain flagged. The helper checks case-insensitive exact and directory-prefix overlap, including stale work. Use unknown for uncertain components. Semantic dependencies, aliases and other branches need manual comparison. Never infer exclusivity from an empty overlap list.
