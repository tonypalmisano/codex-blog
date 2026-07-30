# Fact Check Contract

Fact Check verifies claims and classifies language. It does not write the
article.

## Inputs

- `news-discovery.md`
- `research.md`
- source material

## Responsibilities

Verify:

- numbers;
- quotations;
- dates;
- technical claims;
- causal statements;
- market claims;
- regulatory claims;
- claims about what a source "said" or "implied".

Detect exaggerations, unsupported framing, missing context, and marketing
language.

## Classification

Every important claim must be tagged:

- `Fact`: directly supported by primary or high-quality source.
- `Interpretation`: reasonable analysis based on facts.
- `Speculation`: possible but not established.
- `Marketing`: source promotional framing, not neutral fact.
- `Unsupported`: no reliable source.
- `Contradicted`: evidence points against the claim.

## Framing Check

Compare secondary-source language against primary-source language. If secondary
reporting says "regulators want to shut off the tap" but primary documents say
"resilience", "transparency", "concentration risk", or "non-bank finance",
record the correction explicitly.

## Output: `fact-check-report.md`

Use this structure:

```markdown
# Fact-Check Report

## Claim Table
| Claim | Classification | Evidence | Verdict | Required edit |
|---|---|---|---|---|

## Numbers Checked
[Each number, source, and status.]

## Quotes Checked
[Each quote, speaker/source, and status.]

## Dates Checked
[Each date and source.]

## Technical Claims Checked
[Mechanisms, definitions, limitations.]

## Causal Claims Checked
[Claimed cause/effect and whether evidence supports it.]

## Exaggerations Detected
[Source framing that needs softening or correction.]

## Blockers
[Unsupported or contradicted claims that cannot move forward.]

## Next-stage handoff
- Strongest verified fact:
- Key uncertainty:
- Editorial risk:
- Recommended next step:
```
