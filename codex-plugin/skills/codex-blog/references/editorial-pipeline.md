# Editorial Pipeline

This workflow turns a raw source into a complete editorial package through
separate newsroom stages. Each stage accepts one or more upstream artifacts,
performs one responsibility, and emits one artifact for the next stage.

## Artifact Flow

```text
source
  -> news-discovery.md
  -> research.md
  -> fact-check-report.md
  -> editorial-analysis.md
  -> seo-plan.md
  -> article.md
  -> editorial-review.md + revised article.md
  -> wordpress-package.md
  -> social-package.md
  -> final-quality-report.md
```

Each story also contains machine-readable companions used by validation and
publishing: `pipeline.json`, `wordpress-payload.json`, `social-payload.json`,
and `hero.json`. These files do not replace the human-readable stage artifacts.

## Operating Rules

Never collapse multiple stages into one prompt when the user requests a full
pipeline. Keep reasoning and deliverables separated by artifact.

Primary sources outrank secondary reporting. If a secondary article frames a
story more strongly than the underlying source supports, preserve the stronger
frame only as a media framing, not as fact.

The pipeline is allowed to stop. If research fails to verify the core claim,
the correct output is a blocked fact-check report, not a polished article.

Use `scripts/editorial_pipeline.py` for state transitions and
`scripts/quality_gate.py` for the final blocking gate. A failed stage may be
corrected at most three times before the story remains `blocked`.

## Stage Handoff

Every artifact must end with a `Next-stage handoff` section containing:

- strongest verified fact;
- key uncertainty;
- editorial risk;
- recommended next step.

This keeps later stages from re-deriving the same context and makes future
Codex agents easier to attach per stage.

## Quality Principle

The pipeline optimizes for editorial judgment, not volume. The final article
should be the visible result of discovery, verification, analysis, planning,
editing, and packaging.
