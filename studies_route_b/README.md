# Route B: BugsInPy 501-Bug Census, Guarded Comparator, and Hardening Evidence (v8.0.0)

This directory extends the public repository (`studies_route_a/` at v7.0.0) with complete source code, screening ledgers, false-negative random audit records, per-lineage empirical tables, guarded rich-assertion (`Arm 2+`) benchmarks, and authoring SLOC measurements for **Study 2** in *Auditable lifecycle contracts for silent stateful defects: An equal-information and BugsInPy empirical study* (Frontiers of Computer Science, 2026).

## Headline Evidence Summary

- **Preregistered BugsInPy Census**: Scanned all **17 non-Django/Celery repositories (501 real defects)** at pinned BugsInPy commit `11c5f1eea954a42132cfd06bf257766a7963e0fd` -> `451` unmatched (out of regex scope), `50` keyword candidates across 14 projects, `38` Gate 2 `CONTRACT_BINDING_HOLD`, `4` Gate 1 legacy `ENV_HOLD` (`keras#21`, `keras#29`, `keras#41`, `tornado#3`), and **8 admitted lineages across 5 unseen projects** spanning obligations `O1--O5` (`96` fresh native subprocesses).
- **451-Bug Regex False-Negative Audit (`n = 50`, `seed = 20261212`)**: `48/50` (`96.0%`) outside lifecycle scope; `2/50` (`4.0%`, two-sided Clopper--Pearson 95% CI `[0.49%, 13.71%]`) flagged as lifecycle-adjacent (`tornado#14` O1 ownership guard; `scrapy#28` `'a+'` persistence reload).
- **Three-Arm + Arm 2+ Comparison (`96` runs, `8` lineages)**:
  - **Arm 1 (Output-only)**: `2/8` lineages (`6/24` buggy runs = `25.0%`), **`0/6` silent lineages (`0/18` silent runs = `0.0%`)**.
  - **Arm 2 (Flat rich assertions)** & **Arm 2+ (Handwritten guarded assertions)** & **Arm 3 (LCMA v6.0.0)**: **`8/8` lineages (`24/24` buggy runs = `100.0%`)**, **`6/6` silent lineages (`18/18` runs = `100.0%`)**, `0.0%` false positives (`0/72`).
  - **Four-Tier Probes (`n = 8` missing-field, `n = 8` invalid-premise)**: Arm 2 scores **`0/8` (`16/16` misclassified as `DETECTED` on buggy bases; `16/16` silent fail-open on clean bases; `8/8` silent fail-open `.get()` vs `8/8` `KeyError` crashes under strict indexing)**, whereas **Arm 2+ and Arm 3 both achieve `8/8` and `8/8`**.
- **Authoring SLOC & Isolated G4 Timing**: Shared capture hooks total `381` SLOC; `Arm 2+` requires `124` SLOC across 8 lineages including **`72` duplicated guard lines (`58.1%`; `9 x 8`)**, whereas `Arm 3` uses **`8` declarative binding lines + `18`-SLOC shared engine (`0` duplicated guards)**. Pure G4 decision latency (`3.605 us` same-machine 4-arm / `5.098 us` initial 3-arm; `1.622x` vs Arm 2+ `2.223 us`) adds `<0.002%` over `283.27 ms` median native capture.

## Read-Only Archival Verification

```text
python -B studies_route_b/verify_archive.py
```

This checks all SHA-256 checksums and cross-file numerical consistency without installing virtual environments or rerunning upstream test suites.
