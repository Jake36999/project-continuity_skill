# Evidence binding

Name the reviewed base, target, actual checks, reviewer role, result and limits. Git HEAD alone misses staged, unstaged and untracked changes. Capture the exact relevant bytes at verification time, including inputs and configuration. For non-Git work use artifact IDs or reproducible snapshots. Keep sensitive data out of summaries.

For optional format 2 add an evidence object. Example for a three-byte file containing abc:

    "evidence": {
      "revision":"build-18", "dirty":true,
      "verification":"independent", "result":"partial",
      "files":{"inputs/sample.txt":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"}
    }

Use lowercase SHA-256 hashes. In PowerShell use (Get-FileHash -Algorithm SHA256 -LiteralPath inputs/sample.txt).Hash.ToLowerInvariant(). Paths are relative to the selected root. For external artifacts record a stable reference and check directly without broadening access.

The helper compares listed file bytes only. current means matching bytes. changed calls for reviewing affected claims. inaccessible means a read failed. previously_available means a fingerprint was recorded but the path is now missing. unknown means no binding was checked. Inspect individual file_states for mixed outcomes. A missing note without proof of prior existence is absent.

Distinguish never reviewed (established), unknown review history, previously verified, verified on the current inputs, changed since verification and unverifiable. Byte agreement alone cannot establish test success. Retain old evidence and append a new review after rerunning affected checks.
