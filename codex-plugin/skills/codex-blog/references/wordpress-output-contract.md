# WordPress Output Contract

WordPress Package is Stage 8. It converts the reviewed article into a manual
publishing package for the configured WordPress site.

## Inputs

- revised `article.md`
- `seo-plan.md`
- `editorial-review.md`
- `research.md`
- `fact-check-report.md`

## Output Order

Produce `wordpress-package.md` in this order:

1. WordPress fields.
2. Article file reference.
3. Hero image prompt.
4. Featured image metadata.
5. FAQ.
6. Schema suggestions.
7. Source list.
8. Editorial notes, if needed.

Also emit `wordpress-payload.json` with the same metadata as structured data.
The publisher consumes the JSON payload; the Markdown package remains the
editorial record.

## WordPress Fields

Provide:

```yaml
title: ""
seo_title: ""
slug: ""
excerpt: ""
meta_description: ""
focus_keyphrase: ""
secondary_keyphrases: []
categories: []
tags: []
canonical_url: ""
language: "it|en"
author: "[Configured author]"
featured_image_alt: ""
og_title: ""
og_description: ""
```

Rules:

- `title`: human title for WordPress. It must be memorable and editorial, not a
  generic rewrite of the source title.
- `seo_title`: strong search title, ideally under 60 characters. It may be more
  direct than the editorial title, but it should still expose the article's
  tension.
- `slug`: lowercase, hyphenated, no dates unless needed for news clarity.
- `excerpt`: editorial preview, 35 to 60 words.
- `meta_description`: 140 to 160 characters when possible.
- `focus_keyphrase`: one primary query or concept.
- `categories`: broad WordPress categories.
- `tags`: specific entities, technologies, people, companies, concepts.
- `canonical_url`: use the configured site URL as base unless the
  user gives another permalink structure.

## Article Body

Reference the reviewed `article.md`. Do not rewrite the article unless the
editorial review requires a packaging correction.

Requirements:

- One H1 only if the user wants Markdown with title included. Otherwise start
  at the introduction and let WordPress use the `title` field.
- Use H2 sections for narrative structure.
- Use H3 only when a section genuinely needs substructure.
- Keep bullets minimal.
- Include inline citations in the body.
- Use short paragraphs.
- Avoid generic conclusion headings when a more specific heading fits.

## Hero Image Prompt

Provide one prompt for a 1200x630 hero image.

The prompt must include:

- Subject.
- Context.
- Visual metaphor or scene.
- Composition.
- Mood.
- Style.
- Negative constraints.

Avoid:

- Generic glowing circuit boards.
- Overused robot hands.
- Fake dashboards with unreadable UI.
- Generic financial district cliches when a more symbolic image is stronger.
- Text inside the image unless explicitly requested.

For AI finance, credit, or infrastructure topics, prefer symbolic visual
metaphors. Example: a data center resting on a foundation of bonds, power
contracts, lease agreements, and credit documents.

Format:

```markdown
**Hero image prompt:** [prompt]
**Alt text:** [one concise descriptive sentence]
**Caption:** [publication-ready caption]
**Description:** [WordPress media-library description]
```

## FAQ

Include 3 to 5 FAQ entries only when they genuinely help readers or search
visibility. Answers must be factual, concise, and source-grounded. Do not invent
questions only to add schema.

## Schema Suggestions

Suggest appropriate schema types, for example:

- `Article`
- `NewsArticle`
- `TechArticle`
- `FAQPage`
- `Person`
- `Organization`

Explain why each suggested schema type fits.

Social posts are not part of Stage 8. Stage 9 produces `social-package.md`.

## Editorial Notes

Include notes only when useful:

- Verification gaps.
- Claims removed or softened.
- Translation choices.
- Suggested internal links.
- Suggested update date for time-sensitive articles.

## Output: `wordpress-package.md`

Use this structure:

```markdown
# WordPress Package

## WordPress Fields
[YAML block.]

## Article File
`article.md`

## Hero Image
**Hero image prompt:**
**Alt text:**
**Caption:**
**Description:**

## FAQ
[3 to 5 entries, or "Not recommended" with reason.]

## Schema Suggestions
| Schema | Why it fits |
|---|---|

## Source List
| Source | Link | Used for |
|---|---|---|

## Editorial Notes
[Only if needed.]

## Next-stage handoff
- Strongest verified fact:
- Key uncertainty:
- Editorial risk:
- Recommended next step:
```
