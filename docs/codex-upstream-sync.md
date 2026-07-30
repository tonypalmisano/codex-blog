# Codex Overlay Upstream Sync

The Claude Blog tree remains the upstream-compatible base. Codex-specific
runtime code lives under `codex-plugin/`; the private Tonino profile lives under
`.agents/skills/tonino-blog` and is never part of a future public package.

## Check For A Release

Run:

```bash
python3 codex-plugin/tools/check_upstream_release.py
```

The JSON report compares the latest GitHub release with the tag recorded in
`codex-plugin/upstream.json`. Overlap means the same path changed both upstream
and locally; it is a review signal, never an automatic merge decision.

## Controlled Merge

1. Fetch the upstream release tags.
2. Create `codex/sync-<tag>` from the current integration branch.
3. Merge the exact release tag, not an unpinned branch head.
4. Resolve overlaps without moving Codex runtime logic into the Claude tree.
5. Run the complete upstream test suite.
6. Run the Codex overlay tests.
7. Update `codex-plugin/upstream.json` only after both suites pass.
8. Commit the merge report and integrate the sync branch through review.

Example:

```bash
git fetch upstream --tags
git switch -c codex/sync-vX.Y.Z
git merge --no-ff vX.Y.Z
python -m pytest tests/
python codex-plugin/tools/check_upstream_release.py --latest-tag vX.Y.Z
```

The scheduled GitHub workflow reports new releases and files at risk. It never
merges, updates the integrated tag, publishes content, or accesses WordPress.

## Future Public Plugin

The future plugin manifest belongs at
`codex-plugin/.codex-plugin/plugin.json`. Do not package root `BRAND.md`,
`VOICE.md`, `.agents/skills/tonino-blog`, `editorial/`, credentials, or any
Claude-only skills and agents.

