# Final Quality Gate

The pipeline is not complete until this gate passes.

Run `scripts/quality_gate.py <story-dir>`. Its `final-quality-report.md` is the
blocking record. Publishing is forbidden unless every machine check passes.

## Inputs

- `news-discovery.md`
- `research.md`
- `fact-check-report.md`
- `editorial-analysis.md`
- `seo-plan.md`
- revised `article.md`
- `editorial-review.md`
- `wordpress-package.md`
- `social-package.md`

## Blocking Checks

All checks must pass:

- primary sources are cited;
- no unsupported claims remain;
- source framing matches primary-source language;
- article has a clear original angle;
- article is not a summary;
- article answers "why this matters";
- article contains author's perspective;
- article distinguishes facts, interpretation, and speculation;
- SEO package is complete;
- WordPress package is complete;
- social package is complete and platform-specific;
- opening is strong;
- ending is specific, not generic;
- lists are not overused;
- no generic AI cliches remain.

If any requirement fails, fix the relevant upstream artifact before producing
the final output.

## Output: `final-quality-report.md`

Use this structure:

```markdown
# Final Quality Report

## Gate Results
| Check | Pass/Fail | Fix applied |
|---|---|---|

## Remaining Risks
[Only legitimate caveats, not unfixed defects.]

## Final Output Manifest
| Artifact | Status |
|---|---|

## Completion Verdict
[Complete / blocked]
```
