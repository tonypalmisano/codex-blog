# Editorial Review Contract

Editorial Review evaluates and improves `article.md`. It must rewrite weak
sections before the package moves forward.

## Inputs

- `article.md`
- `seo-plan.md`
- `fact-check-report.md`
- `editorial-analysis.md`
- `citation-rules.md`
- `editorial-contract.md`

## Review Criteria

Score each category from 0 to 5:

- clarity;
- SEO alignment;
- E-E-A-T;
- logical consistency;
- originality of angle;
- citation quality;
- unsupported-claim risk;
- AI writing cliches;
- overuse of lists;
- sensationalism control;
- strength of opening;
- strength of ending.

## Automatic Rewrite Rules

If any category scores below 4, rewrite the weak section before continuing.

Mandatory rewrites:

- unsupported factual claim;
- source framing stronger than primary-source evidence;
- generic AI tone;
- article reads like summary rather than analysis;
- missing author perspective;
- weak opening;
- generic ending;
- excessive bullets or listicle structure.

## Output: `editorial-review.md`

Use this structure:

```markdown
# Editorial Review

## Scorecard
| Category | Score / 5 | Issue | Action |
|---|---:|---|---|

## Section Scores
| Section | Score / 5 | Diagnosis | Rewrite needed |
|---|---:|---|---|

## Required Rewrites
[Specific sections rewritten.]

## Unsupported Claims Removed or Fixed
[Claim and fix.]

## Sensationalism Check
[Pass/fail and edits.]

## AI-Cliche Check
[Pass/fail and edits.]

## Final Editorial Verdict
[Pass / revise again / blocked]

## Next-stage handoff
- Strongest verified fact:
- Key uncertainty:
- Editorial risk:
- Recommended next step:
```
