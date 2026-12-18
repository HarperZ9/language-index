# Language Index

83 programming languages, ranked on the same 96 programs.

**[language-index.parkerrhunt.workers.dev](https://language-index.parkerrhunt.workers.dev/)**

Every language runs the same small programs on one reserved core. Each gets a
score for speed, memory and code size, measured against C, which sits at 50.
Every answer is checked, and every program, input and timing is published.

On the site you can:

- see the leaders for speed, memory and code size, and every language in one chart
- sort and filter the full table, for all programs, one family or one program
- open a language to see its version, links, all 96 results and its code
- put two languages side by side, down to the same program in both

## Run it

```sh
git clone https://github.com/ParkerrDev/language-index
cd language-index
make site    # rebuild the site into dist/ from the published trials
make check   # validate every archive, replay the scores, check the site
make serve   # open it at http://127.0.0.1:8000
```

It needs Python 3.11 or later and nothing else.

## Layout

| Path | What it holds |
|---|---|
| `data/` | The timing archives of every edition, and the startup and answer checks |
| `evaluation/` | The harness: program definitions, one port per language, scoring |
| `meta/` | Links, licences and logos for each language, and a line about each program |
| `site/` | The pages, styles and scripts |
| `tools/` | `build.py` writes the site, `check.py` checks it |

## Fairness

The index is run by the author of [Metal](https://metal-lang.org/), which is
ranked here. Everything that produces a number is in this repository so it can
be checked. The method page lists what the index does not tell you and the
catalogue entries that could not be measured, each with its reason.
