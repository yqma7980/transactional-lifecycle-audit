# v8.0.0: BugsInPy Public-Benchmark Evaluation, Guarded Comparator, and Hardening Evidence

Extends the v7.0.0 repository (`studies_route_a/` unchanged byte-for-byte) with `studies_route_b/` supporting *Auditable lifecycle contracts for silent stateful defects: An equal-information and BugsInPy empirical study* (Frontiers of Computer Science, 2026).

- Adds `studies_route_b/data/`: complete 17-project BugsInPy screening summary (501 defects), 50-candidate and 501-defect screening ledgers, `n=50` non-keyword random-sample regex false-negative audit (`2/50 = 4.0%`, 95% CI `[0.49%, 13.71%]`), 96-run three-arm results, four-arm + `Arm 2+` (handwritten guarded assertions) probe breakdown & G4 timing batches, and per-lineage authoring/capture SLOC measurements (`AUTHORING_SLOC_BY_LINEAGE.csv`).
- Adds `studies_route_b/scripts/`: sanitized screening, Gate 1 reproduction, Stage 2 native capture, G4 timing, Arm 2+ guarded assertion benchmark, and false-negative sampling scripts alongside `PROVENANCE_MANIFEST.json`, `SHA256SUMS.txt`, and read-only `verify_archive.py`.
- Preserves all earlier v6.0.0 and v7.0.0 directories, tags, and DOIs intact.
