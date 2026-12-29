# Contributing to Anything Blood

Thanks for helping keep this list useful. The goal is quality, not maximum link count.

## What belongs here

A project can be added when it meets **all** of these rules:

1. **Written in Blood** — the repo contains real `.blood` source and a `package.blood` or Blood workspace. Platform glue in another language is fine when it is small and clearly not the main product.
2. **Usable** — there is a README explaining what the project is and how to run it, plus source or a public demo.
3. **Active** — it has been pushed to recently (within roughly the last month at submission time) and is not archived.
4. **Honest metadata** — give the correct repo URL, a one-line description, and the licence (or explicitly say the licence is unclear/missing).

### Separate sections

- **Ecosystem tooling** — tools *for* Blood users that are mostly or entirely written in another language (for example JS/Python packages with a small Blood driver, or Rust tooling). Put these in the ecosystem section, not the main list.
- **New & experimental** — real Blood source but very new/low adoption. These go in the watchlist, not among established picks.
- **Community lists** — awesome lists and directories. Link them in the community section.
- **Excluded** — repos with no Blood code, name-only collisions, one-file landing pages, or aspirational "we're rewriting in Blood" READMEs. They are listed with a reason so future visitors do not have to re-check.

## How to submit

Open an issue using the **Add or correct a project** template. Include:

- Repository URL
- One-line description
- Category (official, app, library, tool, ecosystem, community list)
- Licence (or "unclear")
- If it is a rewrite: what it replaces and the benchmark/metric
- Any caveats (partial port, platform glue, unstable, missing licence, etc.)

Or open a PR that edits `data/projects.json` and runs:

```sh
python3 scripts/render_readme.py
```

Do not hand-edit `README.md` without updating `data/projects.json`; the README is generated from the JSON.

## Corrections and removals

Maintainers can ask for a description correction, category change, or removal at any time. Open an issue with the repo URL and what should change. Removal requests are honoured promptly.

## Tone

- No hype. Say what the project is and what is known.
- Do not hide caveats: partial ports, missing licences, unaudited crypto/TLS, platform limitations, and self-reported benchmarks should be stated.
- Do not add paid placements or affiliate links.
