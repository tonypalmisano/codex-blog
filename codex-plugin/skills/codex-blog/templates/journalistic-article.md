# Template: Journalistic Long-Form Article

Use this template only at Stage 6: Article Writing. The article must be based
on upstream newsroom artifacts, not directly on the original source.

Target length: 1,500 to 2,500 words unless the user asks otherwise.

## Required Inputs

Load these artifacts before writing:

- `news-discovery.md`
- `research.md`
- `fact-check-report.md`
- `editorial-analysis.md`
- `seo-plan.md`

Do not write from the raw source alone. If any upstream artifact is missing,
create or request it before drafting.

## Pre-Draft Brief

Before writing, define:

- Working title. It must be stronger than the source title and should expose
  tension or reframe the story.
- Language: Italian or English.
- Primary facts from `fact-check-report.md`.
- Verification status from `fact-check-report.md`.
- Critical angle from `editorial-analysis.md`.
- Target reader from `seo-plan.md`.
- Focus keyphrase from `seo-plan.md`.
- Planned H2 hierarchy from `seo-plan.md`.

Keep this brief short. It is scaffolding, not the article.

## Structure

### Opening

Start with a specific scene, tension, question, or claim. Do not open with a
generic statement about the world changing.

Use a reader-stopping hook. It may be a short standalone sentence, a contrast,
or a reframing.

Example:

`For the past two years, everyone has been asking the same question: who has the
most GPUs? I think we are starting to ask the wrong question.`

The first 120 to 180 words should establish:

- What happened.
- Why it matters now.
- What deeper question the article will answer.

### What Happened

Reconstruct the source, paper, announcement, or event with dates, actors, and
specifics. Keep this section factual and cite claims inline.

Check the source's framing against primary sources. If the source makes a
stronger claim than the primary documents support, say so directly and use the
more precise frame in the article.

Do not overload the reader with every detail. Select the facts needed to
understand the analysis.

### Why It Matters

Explain the stakes. Connect the story to one or more of the publication's core themes:

- AI as infrastructure and culture.
- Technology as power distribution.
- Startups and market incentives.
- Blockchain and trust systems.
- Finance, risk, and narratives.
- Research moving from lab to deployment.
- Digital culture and how people adapt to tools.

When the topic involves capital, markets, AI infrastructure, startups, or
platform incentives, identify the financing or incentive chain. This can be a
compact textual visual embedded in the section, for example:

`GPU manufacturers -> hyperscalers -> debt/private credit -> data centers ->
enterprise AI revenue -> repayment.`

### The Critical Angle

State the central interpretation. This section should contain the article's
original value.

Good patterns:

- `The real issue is not [obvious topic], but [deeper mechanism].`
- `The announcement looks technical, but its consequences are strategic.`
- `The data supports part of the narrative, but not the conclusion many people
  are drawing from it.`

For market or technology booms, avoid lazy bubble framing. Separate the question
of whether the technology is real from the question of whether the financing
structure is fragile.

### Evidence and Counterpoint

Bring in corroborating sources, counterarguments, limitations, or alternative
interpretations.

The goal is not false balance. The goal is intellectual honesty.

### What Comes Next

Translate the analysis into likely consequences:

- What readers should watch.
- Which incentives may shape the next move.
- What remains uncertain.
- What could change the interpretation.

### My Take / Beyond the Headlines / What This Means Next

Choose one of these three headings near the end. This section is mandatory.

It must contain the author's original interpretation or reasoned forecast. It should
not summarize previous sections. It should answer: what is the piece's
non-obvious implication, and what would I watch next?

### Conclusion

End with a clear editorial landing. The conclusion should feel earned, not
generic.

Avoid:

- "In conclusion".
- Restating the introduction.
- Empty optimism or doom.

## Style Notes

- Use memorable editorial titles. Avoid generic source-like titles.
- Prefer search-aware H2s that still sound editorial, such as "Why AI
  infrastructure requires so much capital", "Why regulators are watching AI
  financing", "How private credit is funding AI data centers", "Could debt slow
  the AI boom?", and "What investors should watch next".
- Prefer narrative transitions over bullets.
- Use examples when explaining technical concepts.
- Let paragraphs breathe.
- Use quotes sparingly.
- Make source-backed claims easy to verify.
- Keep the author's voice present through judgment, framing, and curiosity.

## WordPress Package

Do not create the WordPress package inside this stage. Emit only `article.md`.
Stage 8 handles WordPress packaging.
