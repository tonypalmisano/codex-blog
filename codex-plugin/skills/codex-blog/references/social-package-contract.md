# Social Package Contract

Social Package adapts the final article to each platform. It must not copy and
paste the same text across channels.

Emit both `social-package.md` and `social-payload.json`. The JSON object must
contain non-empty, distinct `linkedin`, `x`, `threads`, and `facebook` values.

## Inputs

- revised `article.md`
- `seo-plan.md`
- `wordpress-package.md`

## Platform Rules

### LinkedIn

Use a professional, reflective, personal tone. Lead with the implication or a
behind-the-scenes editorial judgment. Avoid link-first writing. End with a
discussion question.

### X

Use one sharp standalone post under 280 characters. Add a short thread only
when the story has a clear sequence of ideas. Keep it direct, not clickbait.

### Threads

Use a conversational, opinionated, compact post. It should feel like a thought
from the article, not an announcement of the article.

### Facebook

Use a more accessible, conversational post. It can include a link placeholder
and a wider explanation for readers outside the technology niche.

## Output: `social-package.md`

Use this structure:

```markdown
# Social Package

## LinkedIn
[Platform-native post.]

## X
[Standalone post.]

## X Thread
[Optional. Omit if unnecessary.]

## Threads
[Platform-native post.]

## Facebook
[Platform-native post.]

## Platform Differentiation Check
[Explain how each post differs.]

## Next-stage handoff
- Strongest verified fact:
- Key uncertainty:
- Editorial risk:
- Recommended next step:
```
