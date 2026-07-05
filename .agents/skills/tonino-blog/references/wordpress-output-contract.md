# WordPress Output Contract

Every completed article must be ready for manual publishing in WordPress on
toninopalmisano.com.

## Output Order

Return the final package in this order:

1. WordPress fields.
2. Article body.
3. Hero image prompt.
4. Social posts.
5. Source list.
6. Editorial notes, if needed.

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
author: "Tonino Palmisano"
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
- `canonical_url`: use `https://www.toninopalmisano.com/` as base unless the
  user gives another permalink structure.

## Article Body

Return the body in Markdown.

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
```

## Social Posts

Provide platform-specific copy:

### LinkedIn

- 900 to 1,500 characters.
- Personal, reflective, professional.
- No external link in the body unless user asks.
- End with a question or discussion prompt.

### X

- One standalone post under 280 characters.
- Optional thread of 4 to 7 posts only when the article has enough substance.
- Sharp but not clickbait.

### Facebook

- 500 to 900 characters.
- More conversational and accessible.
- Can include one clear link placeholder.

### Threads

- 300 to 600 characters.
- Direct, personal, and discussion-oriented.
- Avoid hashtag stuffing.

## Editorial Notes

Include notes only when useful:

- Verification gaps.
- Claims removed or softened.
- Translation choices.
- Suggested internal links.
- Suggested update date for time-sensitive articles.
