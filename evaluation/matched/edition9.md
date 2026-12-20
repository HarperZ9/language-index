# Matched CLI study, edition 9

Add seven entries to all 84 [edition 8](edition8.md) entries before timing, for
a field of 91 entries, and take Omega's newest compiler and the dispatch its
author proposed. Keep the [original design](design.md), 96 programs, 24
families, 160 answers per launch, both sessions, the exact memory reading and
the existing scoring rule. Run a fresh permutation of all 91 entries for every
warmup and measured block pair. Reverse each pair. Reuse no timings. Run the
separate startup probe and the extra correctness inputs across this same
field.

Apply Holm and simultaneous intervals to 90 planned elapsed-time
comparisons with C. The 4,095 possible pairs and alternate metrics remain
exploratory. This extension follows earlier results and a user request. The
[submission rules](https://github.com/ParkerrDev/language-index/blob/master/CONTRIBUTING.md)
apply to both community ports. The other five follow the
[catalogue rules](edition6.md#how-the-field-was-chosen).
Neither inclusion nor a rank establishes a general language effect.

## New entries

Each entry has a [module](catalogue/) that pins its toolchain, build and
launch, and a report that records how the toolchain was obtained and checked.

- **Sweat** 1.1.2, [community port](https://github.com/ParkerrDev/language-index/pull/1),
  checked signed integers and a static executable built with release and strip.
  [Report](catalogue/reports/Sweat.md).
- **BuildLang** 2.11.0, [community port](https://github.com/ParkerrDev/language-index/pull/2),
  checked signed integers and a freestanding executable at optimization level 3.
  [Report](catalogue/reports/BuildLang.md).
- **Goose**, Wouter van Oortmerssen's systems language
  ([aardappel/goose](https://github.com/aardappel/goose) at
  be0d98b28070d8b6538fd9ea295ee9ea14f0747d), compiled to C by `goose build`
  at `-O2`, its release route. Signed overflow wraps and a bad index aborts.
  [Report](catalogue/reports/Goose.md).
- **Ultraviolet** 0.4.0-alpha
  ([release](https://github.com/blacklight-foundation/ultraviolet), tag commit
  2880fdd5255b38ad42462103aa8a7573ee9391ca), built at O3 by `uvc` through
  LLVM. Overflow, a zero divisor and a bad index panic at run time.
  [Report](catalogue/reports/Ultraviolet.md).
- **VibeLang**, the development compiler
  ([smithersai/vibelang](https://github.com/smithersai/vibelang) at
  805dc4f74acd2c1b5457ab63716ac1e16490a93b). With no syntax plugins selected
  it compiles TypeScript, so the port is the TypeScript entry's source run by
  the same Node 26.14.0. Only the compiler differs, and the row shows what
  VibeLang adds on top of TypeScript.
  [Report](catalogue/reports/VibeLang.md).
- **Idris** 0.8.0
  ([release](https://github.com/idris-lang/Idris2/releases/tag/v0.8.0), tag
  commit 15a3e4e70843f7a34100f6470c04b791330788df), Idris 2 on Chez Scheme
  10.3.0, bootstrapped from the release source because no binary is
  published. Loops are tail-recursive local functions over `Int64`, which
  wraps on overflow, and the table is a `Data.Buffer`. Chez runs at
  optimize level 3, so a bad index is not caught; no program indexes out of
  range on the study's inputs. [Report](catalogue/reports/Idris.md).
- **F\*** v2026.12.06
  ([release](https://github.com/FStarLang/FStar/releases/tag/v2026.12.06),
  commit 0d8280a1334fbb451565ec9936b718e430631d51), the official binary
  release. The suite is checked with `--lax`, extracted to OCaml and built by
  `ocamlopt -O3` with flambda (OCaml 5.3.0, the version F\* was built with).
  `--lax` is needed because F\*'s `Int64` operations ask for a proof that
  nothing overflows, which needs loop invariants the shared trees do not
  carry, so overflow is not proved and arithmetic wraps. The table, string
  bytes and argv bind OCaml's own through `custard_extern`, the mechanism
  F\*'s own library uses. [Report](catalogue/reports/FStar.md).

## Omega

Editions 5 to 8 measured Omega's released compiler at dbc6fed8c with a
dispatch that tests the program number against each of the 96 in turn.
Edition 9 takes two changes from Omega's author, merged as
[pull request 2](https://github.com/ParkerrDev/metal-lang/pull/2):

1. The compiler is the x86-64 build Omega's repository commits at
   `seed/out/omc-x86_64`, from commit
   4c2401362d56e58aaadd6ec9e7e11595bb326adb, 5,118,359 bytes with SHA-256
   8c1be04509e56faf54863b5a6c2f2663c5ad8dfce3b0b91f9682349a877a30f8. Omega
   publishes no newer release archive. The newest commit at the time of
   collection, 90aedc30745404bfc03480c547235915b47cfa78, commits the same
   file byte for byte. A build of the same commit from source gave a
   different binary, so the committed one is the reference.
2. The driver finds the program number by halving, the same dispatch Metal's
   driver gained in [edition 8](edition8.md#metal). The 96 kernels are
   unchanged.

Earlier editions keep the compiler and the dispatch they measured and still
validate.

### Rebuild Omega

Clone [omega-mv](https://github.com/drakestapleton/omega-mv), check out the
commit above, and point `OMEGA_ROOT` at the checkout (the module reads
`seed/out/omc-x86_64`) or at a folder holding that file as `omc`. The
[module](omega.py) checks the SHA-256 above and refuses any other compiler.

## Rattle

Rattle's newest commit is still 3237c1496bb7566637d2bacf51c67d8c984d4e56, the
one editions 7 and 8 measured, so its build is unchanged and timed again.

## Not included

- **Bend** ([HigherOrderCO/Bend](https://github.com/HigherOrderCO/Bend) at
  6dda2093ab084e21529e1906b3d0e55b8b5ebe50). Its only integer type is the
  unsigned 32-bit `U32` (`Nat` is a unary Zero and Succ type), and 20 of the
  96 programs need negative values or values past 2^32, so it cannot run the
  study. It is listed with the other [exclusions](catalogue/excluded.json).
