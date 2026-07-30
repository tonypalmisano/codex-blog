# WordPress Publishing Runtime

Use `scripts/wordpress_publish.py` only after the final quality gate passes.
The runtime supports `doctor`, `publish`, `verify`, and `rollback`.

## Credentials

Read credentials only from:

- `TONINO_WP_BASE_URL`
- `TONINO_WP_USERNAME`
- `TONINO_WP_APP_PASSWORD`

Use a dedicated WordPress account with the minimum permissions required to
create posts, terms, and media. Never place secrets in profile files, story
artifacts, logs, command arguments, or Git.

## Publishing Transaction

For a new story, check the slug, resolve taxonomy terms, upload and annotate the
hero, create a complete draft, verify the remote fields, then publish. For an
update, require the local WordPress post ID and save `wordpress-before.json`
before changing the remote post.

If verification fails, attempt rollback and leave the story blocked. A remote
slug collision without a local post ID is always blocking.

The first authenticated production smoke test must use `--force-draft`. Never
run live publishing from automated tests.

## AIOSEO

Send SEO title and meta description through `aioseo_meta_data`. Synchronize the
focus keyphrase only when the remote metadata advertises a writable keyphrases
field; otherwise retain it in `wordpress-payload.json` and report a warning.
