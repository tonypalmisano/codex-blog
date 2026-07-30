---
name: tonino-blog
description: Use when producing or publishing a newsroom-grade article specifically for ToninoPalmisano.com with Tonino's private editorial profile.
argument-hint: "run <source> | stage <stage> <story-dir> | resume <story-dir> | status <story-dir>"
license: Proprietary
metadata:
  version: "1.0.0"
---

# Tonino Blog Profile

This is the private ToninoPalmisano.com profile for the repo-local `codex-blog`
engine. Do not duplicate or replace the generic pipeline here.

Before execution, load:

1. `../../../BRAND.md`
2. `../../../VOICE.md`
3. `profile.toml`
4. `references/tonino-editorial-overrides.md`
5. The discovered `codex-blog` skill and its stage contracts

Forward `run`, `stage`, `resume`, and `status` to `codex-blog` with
`profile=tonino-blog`. Persist stories below `editorial/`.

For `run`, complete all ten stages, generate and validate an original hero, and
publish only after the final quality gate passes. The first authenticated
production smoke test must remain a WordPress draft. Never expose credentials
or include third-party promotional footers in generated artifacts.
