# Resume across sessions

A track is a persistent topic within a project. An activity is one assignment. A record captures an outcome, with evidence for its claims. Keep the topic stable across branches, actors, sessions and project renames.

For Level 3 record an ID, topic, kind, status, applicable scope, author or session, time with zone, actual predecessors, outcome and source. Preserve unknown provenance explicitly. Use the real recording time for new work. Distinguish it from an earlier experiment date. Record the baseline, method, observations, negative results, limitations, consequences and unresolved next checks where relevant.

## Inspect relevant history

Start with the topic's decisions, open issues and competing results. Check the current version and working state. Useful local Git commands include

    git status --short --branch
    git worktree list --porcelain
    git log --all --oneline -- docs/topic
    git show ref:docs/topic/note.md
    git diff reviewed_revision HEAD -- relevant/path
    git diff HEAD -- relevant/path

Check untracked inputs separately and repeat in relevant accessible worktrees. Record detached revisions. For other projects use a release, run or dated snapshot. No checkout or network access is needed for local comparison.

Describe coverage in the handoff. For example, "Checked main and release/2 at the named revisions plus the dirty export worktree. Remote research inaccessible. Unlisted worktrees unknown. Partial reconstruction." Do not extrapolate a local view to the entire project.

## Reconcile

- Use a unique event ID per contribution. Same ID and same bytes across branches count once. Investigate different bytes under one ID. Preserve both originals outside the input set pending review.
- Compare competing outcomes by scope and evidence. Record a reconciliation linking all consulted parents. Neither a merge nor a later date settles authority. Keep outstanding issues visible. See [authority](authority.md).
- A v1 fix and v2 redesign may descend from the same decision. Keep both release records. If v2 adopts the fix, link the fix as evidence and record the new v2 test. Check support status before retiring v1.
- Use chronological order for when things happened and predecessor links for why. Missing ancestors mean partial history. Retrieve them within scope or document the gap outside the generator. Never synthesize an ancestor to satisfy validation.
