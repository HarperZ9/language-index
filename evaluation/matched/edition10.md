# Matched CLI study, edition 10

Add [V](https://vlang.io/) to the 91 entries from [edition 9](edition9.md).
Use the [official weekly release](https://github.com/vlang/v/releases/tag/weekly.2026.50)
and compile the [port](catalogue/vlang.py) with `v -prod -cc gcc`.
The V driver reads command line arguments and prints one answer per line.
Its kernels use signed 64-bit operations, byte indexing and fixed arrays.
The [toolchain report](catalogue/reports/V.md) records the download and digest.

Keep the same 96 programs, 24 families, scoring and memory method.
Recheck every executable and collect fresh trials for all 92 entries.
Each session uses a warmup and four measured launches per program and entry.
That gives 17,664 warmups and 70,656 measured launches across two sessions.
Run startup and extra answer checks separately. The 91 elapsed comparisons
against C form the planned family. All 4,186 pairwise comparisons are exploratory.
