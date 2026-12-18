# Working in this repository

- `make check` must pass before a push. It validates every archive in `data/`,
  replays the scores, rebuilds `dist/` and checks every page and link.
- `evaluation/matched/run.py` hashes the files that define an edition
  (`protocol()` lists them, including every module in `catalogue/`). A changed
  byte in any of them makes the published archives fail validation. Change them
  only together with a new edition and a fresh timing of every language.
- `site/` and `tools/` are free to change. `dist/` is built, never committed.
- Numbers on a page come from `evaluation/matched/publish.py`. Never type one in.
- A language's links, licence, logo and colour live in `meta/languages.json`.
  The one-line program descriptions live in `meta/programs.json`.
- Green marks a win only. Values stay neutral.
