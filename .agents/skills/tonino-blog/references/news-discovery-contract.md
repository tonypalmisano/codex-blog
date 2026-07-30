# News Discovery Contract

News Discovery decides what the actual news is. It does not write the article.

## Inputs

Accepted inputs include:

- URL
- paper
- press release
- tweet or thread
- PDF
- arXiv paper
- Nature article
- Bloomberg article
- regulatory document
- company announcement
- technical documentation
- pasted text

## Responsibilities

Identify:

- what happened;
- who is involved;
- when it happened;
- what changed compared with the prior state;
- why a reader of ToninoPalmisano.com should care;
- whether the source appears primary, secondary, opinion, marketing, or rumor;
- confidence level.

## Confidence Levels

- `High`: primary source available, clear factual claim, corroborated context.
- `Medium`: credible secondary source, primary source not yet found, claim is
  plausible but needs verification.
- `Low`: social post, rumor, anonymous claim, unclear provenance, or marketing
  language with no supporting evidence.

## Output: `news-discovery.md`

Use this structure:

```markdown
# News Discovery

## Input
[source type, URL/title, date accessed]

## Actual News
[One paragraph explaining what happened.]

## Why It Matters
[One paragraph explaining stakes for technology, markets, research, culture, or policy.]

## What Changed
[Before/after framing.]

## Source Classification
[primary / secondary / opinion / marketing / rumor]

## Confidence Level
[High / Medium / Low] - [reason]

## Initial Editorial Hypothesis
[Possible angle, not final.]

## Verification Needs
[Claims that must be checked in Research and Fact Check.]

## Next-stage handoff
- Strongest verified fact:
- Key uncertainty:
- Editorial risk:
- Recommended next step:
```
